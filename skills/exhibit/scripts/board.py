"""Serves a board to a person and is the agent's hands on it. DIR is a folder made by build.py.

  board.py serve DIR [--port N]      open the board at http://127.0.0.1:N/ and keep every change; runs until stopped
  board.py wait DIR                  return when the person asks something or hands the board over, then print `read`
  board.py read DIR [--all]          what the person did since the last read, one line each with the id of the thing
  board.py show DIR                  the board as an indented outline, with the id of each thing
  board.py reply DIR ID TEXT         answer in an idea's thread
  board.py add DIR PARENT --from SOURCE WORDS [--title K] [--text T]
                                     add an idea that restates the person's own words; it stands at once
  board.py propose DIR PARENT --why W --against A [--title K] [--text T] [--from SOURCE [WORDS]]...
                                     add an idea of your own; the person keeps it or drops it
  board.py revise DIR ID --why W [--title K] [--text T] [--from SOURCE [WORDS]]...
                                     offer another form of an idea; the person takes it or keeps theirs.
                                     --from replaces all it rests on
  board.py page DIR PATH --title T --about A [--shows ID]... [--misses ID]...
                                     put a finished page or picture on the board, tied to the ideas it carries out or misses
  board.py source DIR FILE           add one source, a JSON object as in the exhibit document (- reads it from stdin)
  board.py seen DIR                  the hand-over is dealt with and needs no answer on the board
  board.py export DIR OUT.html       the board as one file that opens without a server
  board.py stop DIR                  stop the server

PARENT is the id of a group or an idea, or `loose`. --own reading|inference|recommendation marks a step
of your own, --joins and|but|so|because says how an idea follows the one before it.

While the server runs, each change shows on the open board at once. Without it the commands edit
DIR/board.json. Quoted words are looked for in the source, and a change that quotes words the
source does not hold is refused.
"""
import argparse
import base64
import json
import os
import queue
import re
import secrets
import signal
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build import card, place  # noqa: E402
from check import JOINS, OWN, PAGES, TITLE, Check, load, report, span  # noqa: E402

HOST, PORT = "127.0.0.1", 8766
FIELDS = {"parent", "order", "rel", "key", "text", "by", "state", "off", "verdict", "quotes", "why", "against", "talk", "edited", "home", "unread", "next", "own",
          "kind", "of", "about", "url", "find", "checked", "account", "prose", "file", "date", "pins", "said", "group", "result"}
KINDS = ("idea", "source", "page")
NODE_ID = re.compile(r"[A-Za-z0-9_.-]{1,80}\Z")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json", ".webp": "image/webp",
         ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".svg": "image/svg+xml", ".woff2": "font/woff2"}
MARK = "/*__BOARD__*/null"
FILES = "/*__FILES__*/null"
LEAVE = '<script>addEventListener("keydown",function(e){if(e.key==="Escape")parent.postMessage("leave-page","*");});</script>'  # Esc inside a page closes it
BODY = 1_000_000
LOG = 1000
PANE = 450_000  # the Claude desktop app's file pane stops showing a local page near 480 KB
SAYS = {
    "en": {"add": "wrote down what you said under “%s”", "reply": "replied on “%s”", "propose": "proposed something under “%s”", "revise": "offers other wording for “%s”", "page": "put up a page: %s", "source": "added a source: %s"},
    "zh": {"add": "把你说的记到「%s」下面", "reply": "回了「%s」", "propose": "在「%s」下面提了一条", "revise": "想把「%s」换个说法", "page": "放上来一版：%s", "source": "加了一处来源：%s"},
}


def script(value):
    """JSON that can stand inside a script element whatever text it holds."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def work(folder, path):
    """The file of a page, or None when the path leads out of the board's works folder or to a kind that is not shown."""
    works, f = (folder / "works").resolve(), (folder / path).resolve()
    return f if works in f.parents and f.is_file() and f.suffix.lower() in TYPES else None


class Board:
    """The board's file, and everyone who follows it."""

    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        self.file = self.folder / "board.json"
        self.lock = threading.Lock()
        self.listeners, self.agents = [], []

    def load(self):
        return json.loads(self.file.read_text(encoding="utf-8"))

    def save(self, b):
        fd, tmp = tempfile.mkstemp(dir=str(self.folder), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(b, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.file)

    def state(self):
        """The board as a page opens it: with whether an agent is there and what it has not been given."""
        b = self.load()
        given = b.get("given", 0)
        b.update(agent=bool(self.agents), unsent=len([e for e in b["log"] if e["by"] == "you" and e["rev"] > given]))
        return b

    def tell(self, message):
        for q in list(self.listeners):
            q.put(message)

    def commit(self, change):
        """Applies one change, a list of operations made together. Returns (revision, problem); a problem leaves the board as it was."""
        with self.lock:
            b = self.load()
            problem = apply(b, change)
            if problem:
                return None, problem
            b["rev"] += 1
            if "waiting" in change:
                b["waiting"], b["picked"] = bool(change["waiting"]), False
                if change["waiting"]:
                    b["given"] = b["rev"]
            if change.get("picked"):
                b["picked"] = True
            if isinstance(change.get("read"), int):
                b["read"] = b["given"] = change["read"]
            told = {k: change[k] for k in ("ops", "by", "say", "waiting", "picked", "read", "from") if k in change}
            told["rev"] = b["rev"]
            if change.get("say"):
                b["log"] = (b["log"] + [{"rev": b["rev"], "at": time.strftime("%m-%d %H:%M"), "by": "agent" if change.get("by") == "agent" else "you", "say": " / ".join(filter(None, map(str.strip, str(change["say"]).splitlines())))[:5000], "on": next((op["id"] for op in change.get("ops", [])), "")}])[-LOG:]
            self.save(b)
            self.tell(told)
            return b["rev"], None


def under(nodes, nid, top):
    """True when `nid` is `top` or hangs somewhere below it."""
    seen = set()
    while nid and nid not in seen:
        if nid == top:
            return True
        seen.add(nid)
        nid = nodes.get(nid, {}).get("parent", "")
    return False


def quoted(nodes, quotes, strict):
    """The problem with an idea's quotations, or None. `strict` holds them to whole words, as the build does."""
    if not isinstance(quotes, list):
        return "quotes is a list"
    for q in quotes:
        src = nodes.get(q.get("src")) if isinstance(q, dict) else None
        if not src or src["kind"] != "source":
            return "names no source on the board: %r" % (q.get("src") if isinstance(q, dict) else q,)
        words = q.get("words")
        if words is None:
            continue
        at = span(words, src["text"]) if strict else None
        if at is None and not strict and words in src["text"]:
            at = [src["text"].index(words), src["text"].index(words) + len(words)]
        if at is None:
            return "「%s」 is not in %s: those characters, as whole words, are not there" % (words[:60], q["src"])
        if q.get("at") is None or src["text"][q["at"][0]:q["at"][1]] != words:
            q["at"], q["words"] = at, src["text"][at[0]:at[1]]
    return None


def apply(b, change):
    """Carries out the operations of a change on `b` and returns the problem, or None."""
    nodes = b["nodes"]
    for op in change.get("ops", []):
        kind, nid = op.get("op"), op.get("id")
        if not isinstance(nid, str) or not NODE_ID.match(nid):
            return "bad id %r" % (nid,)
        if kind == "set":
            f = op.get("fields")
            if not isinstance(f, dict) or set(f) - FIELDS:
                return "bad fields"
            n = dict(nodes.get(nid) or {"id": nid, "kind": "idea", "parent": "", "order": 1, "key": "", "text": "", "by": "you", "state": "set", "quotes": [], "why": "", "talk": []})
            if nid not in nodes and f.get("kind", "idea") not in KINDS:
                return "bad kind"
            n.update(f)
            for k in [k for k, v in f.items() if v is None]:
                n.pop(k, None)
            if n["parent"] and (n["parent"] not in nodes or under(nodes, n["parent"], nid)):
                return "%s cannot hang under %s" % (nid, n["parent"])
            if "quotes" in f:
                problem = quoted(nodes, n.get("quotes", []), change.get("by") == "agent")
                if problem:
                    return problem
            nodes[nid] = n
        elif kind == "del":
            if nid in nodes and nodes[nid]["kind"] in ("column", "group"):
                return "%s is a part of the board's frame" % nid
            for k in [k for k in nodes if under(nodes, k, nid)]:
                nodes.pop(k)
            b["links"] = [x for x in b["links"] if x["a"] in nodes and x["b"] in nodes]
        elif kind == "link":
            x = op.get("link") or {}
            if x.get("a") not in nodes or x.get("b") not in nodes or x["a"] == x["b"]:
                return "a link joins two things on the board"
            b["links"] = [y for y in b["links"] if y["id"] != nid] + [{"id": nid, "a": x["a"], "b": x["b"], "rel": str(x.get("rel", "so"))[:12], "by": "agent" if x.get("by") == "agent" else "you"}]
        elif kind == "unlink":
            b["links"] = [y for y in b["links"] if y["id"] != nid]
        else:
            return "unknown operation %r" % (kind,)
    return None


# ---- the server ----

class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body=b"", kind="application/json; charset=utf-8", **headers):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in headers.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        self.wfile.write(body)

    def json(self, code, value):
        self.reply(code, json.dumps(value, ensure_ascii=False).encode("utf-8"))

    def allowed(self):
        """Only the board itself, opened at this address, and commands that name this board may talk to the server."""
        port = self.server.server_address[1]
        hosts = {"%s:%d" % (h, port) for h in (HOST, "localhost")}
        origin, token = self.headers.get("Origin"), self.headers.get("X-Board")
        return self.headers.get("Host") in hosts and (origin is None or origin in {"http://" + h for h in hosts}) and (token is None or token == self.server.token)

    def do_GET(self):
        path, board = self.path.split("?")[0], self.server.board
        if not self.allowed():
            return self.reply(403)
        if path == "/":
            html = (HERE / "board.html").read_text(encoding="utf-8").replace(MARK, script(board.state()))
            return self.reply(200, html.encode("utf-8"), "text/html; charset=utf-8")
        if path == "/board":
            return self.json(200, board.state())
        if path == "/events":
            return self.events(board, self.path.endswith("?agent"))
        if path.startswith("/works/"):
            f = work(board.folder, urllib.parse.unquote(path[1:]))
            if not f:
                return self.reply(404)
            kind = TYPES[f.suffix.lower()]
            body = f.read_bytes() + (LEAVE.encode() if f.suffix.lower() == ".html" else b"")
            return self.reply(200, body, kind, Content_Security_Policy="sandbox allow-scripts")
        self.reply(404)

    def events(self, board, agent):
        q = queue.Queue()
        board.listeners.append(q)
        if agent:
            board.agents.append(q)
            board.tell({"agent": True})
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            while True:
                try:
                    data = "data: %s\n\n" % json.dumps(q.get(timeout=3), ensure_ascii=False)
                except queue.Empty:
                    data = ": still here\n\n"
                self.wfile.write(data.encode("utf-8"))
                self.wfile.flush()
        except OSError:
            pass
        finally:
            board.listeners.remove(q)
            if agent:
                board.agents.remove(q)
                board.tell({"agent": bool(board.agents)})

    def do_POST(self):
        if not self.allowed():
            return self.reply(403)
        if self.path == "/stop" and self.headers.get("X-Board"):
            self.json(200, {})
            threading.Thread(target=self.server.shutdown).start()
            return
        if self.path != "/change":
            return self.reply(404)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= BODY:
                return self.reply(413)
            change = json.loads(self.rfile.read(n).decode("utf-8"))
        except ValueError:
            return self.reply(400)
        if not isinstance(change, dict):
            return self.reply(400)
        rev, problem = self.server.board.commit(change)
        self.json(409 if problem else 200, {"rev": rev, "problem": problem})

    def log_message(self, *args):
        pass


def ask(folder, path, value=None):
    """Asks the server of this board. Returns its answer, or None when it is not running."""
    try:
        at = json.loads((folder / ".server").read_text())
        body = None if value is None else json.dumps(value).encode("utf-8")
        r = urllib.request.Request("http://%s:%d%s" % (HOST, at["port"], path), body, {"Content-Type": "application/json", "X-Board": at["token"]})
        with urllib.request.urlopen(r, timeout=10) as a:
            return json.loads(a.read() or b"{}")
    except urllib.error.HTTPError as e:
        if e.code == 409:
            return json.loads(e.read())
        return None  # another board's server has this port now
    except (OSError, ValueError, KeyError):
        return None


def serve(folder, port):
    running = ask(folder, "/board")
    if running:
        print("already open at http://%s:%d/" % (HOST, json.loads((folder / ".server").read_text())["port"]), flush=True)
        return 0
    try:
        server = ThreadingHTTPServer((HOST, port), Handler)
    except OSError:
        server = ThreadingHTTPServer((HOST, 0), Handler)  # the port is taken: any free one will do
    server.daemon_threads = True
    server.board, server.token = Board(folder), secrets.token_hex(8)
    (folder / ".server").write_text(json.dumps({"port": server.server_address[1], "token": server.token}))
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
    print("http://%s:%d/" % (HOST, server.server_address[1]), flush=True)
    if port and server.server_address[1] != port:
        print("port %d is taken, so the board is at the address above" % port, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        (folder / ".server").unlink(missing_ok=True)
    return 0


# ---- the agent's commands ----

def send(folder, change):
    change["by"] = "agent"
    answer = ask(folder, "/change", change)
    if answer is None:
        rev, problem = Board(folder).commit(change)
        answer = {"rev": rev, "problem": problem}
    if answer["problem"]:
        sys.exit("refused: %s" % answer["problem"])


def wait(folder):
    """Returns once the person has handed over. Outlives a restart of the server."""
    def handed():
        b = Board(folder).load()
        return b.get("waiting") and not b.get("picked")
    while not handed():
        try:
            at = json.loads((folder / ".server").read_text())
            r = urllib.request.Request("http://%s:%d/events?agent" % (HOST, at["port"]), headers={"X-Board": at["token"]})
            with urllib.request.urlopen(r, timeout=30) as events:
                if handed():
                    break
                for line in events:
                    if line.startswith(b"data:") and json.loads(line[5:]).get("waiting"):
                        break
        except (OSError, ValueError, KeyError):
            time.sleep(1)
    send(folder, {"ops": [], "picked": True})


def read(folder, everything):
    b = Board(folder).load()
    lines = []
    for e in b["log"]:
        if e["by"] != "you" or (not everything and e["rev"] <= b.get("read", 0)):
            continue
        if lines and e["say"].endswith(lines[-1]["say"]) and e["say"] != lines[-1]["say"] and e["say"].startswith(("Undo: ", "撤销：")):
            lines.pop()  # done and undone: nothing happened
        else:
            lines.append(e)
    print("\n".join("%s  %s%s" % (e["at"], e["say"], "  [%s]" % e["on"] if e.get("on") else "") for e in lines) or "nothing new")
    if b.get("waiting"):
        print("The person is waiting for an answer.")
    send(folder, {"ops": [], "read": b["rev"]})


def label(n):
    return n.get("key") or " ".join(n.get("text", "").split())[:30]


def show(b):
    nodes, kids = b["nodes"], {}
    for n in nodes.values():
        kids.setdefault(n["parent"], []).append(n)

    def line(n, depth):
        text = " ".join(n["text"].split())
        marks = [n.get("own"), "the person's" if n["kind"] == "idea" and n["by"] == "you" else None, "waits for the person" if n["state"] == "proposed" or n.get("next") else None, n.get("verdict"), "not settled" if n.get("off") else None]
        about = ", ".join(m for m in marks if m)
        print("%s%s  %s%s%s" % ("  " * depth, n["id"], n["key"], (": " if n["key"] and text else "") + (text if n["kind"] == "idea" else text[:70]), "  (%s)" % about if about else ""))
        for t in n.get("talk", []):
            print("%s  %s: %s" % ("  " * depth, "the person" if t["by"] == "you" else "agent", t["text"]))
        if n.get("result"):
            print("%s  the person settled: %s" % ("  " * depth, " / ".join(n["result"]["text"].splitlines())))
        for q in n.get("pins", []):
            print("%s  note at %d%%, %d%%: %s" % ("  " * depth, round(q["x"] * 100), round(q["y"] * 100), q["text"]))
        for k in sorted(kids.get(n["id"], []), key=lambda k: k["order"]):
            line(k, depth + 1)
    for c in ("G", "S", "W", "V"):
        for n in sorted(kids.get(c, []), key=lambda n: n["order"]):
            line(n, 0)
    for n in kids.get("", []):
        if n["kind"] == "idea":
            line(n, 0)
    for x in b["links"]:
        print("%s -%s-> %s" % (x["a"], x["rel"], x["b"]))


def last(b, parent):
    return max([n["order"] for n in b["nodes"].values() if n["parent"] == parent] or [0]) + 1


def fresh(prefix):
    return prefix + "%x" % time.time_ns()


def one(b, nid, kinds):
    n = b["nodes"].get(nid)
    if not n or n["kind"] not in kinds:
        sys.exit("no %s with the id %s; `show` lists the ids" % (" or ".join(kinds), nid))
    return n


def edit(folder, a):
    """The commands that change the board."""
    b = Board(folder).load()
    says = SAYS[b["lang"]]
    if a.cmd == "seen":
        return send(folder, {"ops": [], "waiting": False})
    if a.cmd == "reply":
        n = one(b, a.id, ("idea",))
        ops = [{"op": "set", "id": a.id, "fields": {"talk": n["talk"] + [{"by": "agent", "text": a.text}], "unread": True}}]
        return send(folder, {"ops": ops, "say": says["reply"] % label(n), "waiting": False})
    if a.title and len(a.title) > TITLE:
        sys.exit("the title has %d characters; at most %d. Put the rest in --text" % (len(a.title), TITLE))
    quotes = [dict({"src": q[0] if q[0] in b["nodes"] else "src-" + q[0]}, **({"words": q[1]} if len(q) > 1 else {})) for q in a.quote]
    for q, given in zip(quotes, a.quote):
        if len(given) > 2:
            sys.exit("--from takes a source and one stretch of its words, in quotes")
        src = one(b, q["src"], ("source",))
        if "words" not in q and src["of"] not in ("passage", "file") and not src.get("account"):
            sys.exit("--from %s needs the exact words it rests on" % given[0])
    if a.cmd in ("add", "propose"):
        if not a.title and not a.text:
            sys.exit("give --title, --text or both")
        aside = a.parent == "loose"
        name = b["nodes"]["D"]["key"] or a.parent if aside else label(one(b, a.parent, ("group", "idea")))
        f = {"kind": "idea", "parent": "" if aside else a.parent, "order": 1 if aside else last(b, a.parent), "key": a.title or "", "text": a.text or "", "by": "agent", "quotes": quotes}
        if aside:
            f["off"] = {"x": 0, "y": 62, "from": "D"}
        if a.joins:
            f["rel"] = a.joins
        if a.cmd == "propose":
            f.update(state="proposed", why=a.why, against=a.against, **({"own": a.own} if a.own else {}))
        elif not any(b["nodes"][q["src"]]["of"] == "said" for q in quotes):
            sys.exit("`add` is for what the person said: name their words in --from. An idea of your own goes through `propose`")
        return send(folder, {"ops": [{"op": "set", "id": fresh("a"), "fields": f}], "say": says[a.cmd] % name, "waiting": False})
    n = one(b, a.id, ("idea",))
    if not (a.title or a.text or quotes):
        sys.exit("give --title, --text, --from or several of them")
    after = {"key": a.title or n["key"], "text": a.text or n["text"], "why": a.why}
    if quotes:
        problem = quoted(b["nodes"], quotes, True)
        if problem:
            sys.exit("refused: %s" % problem)
        after.update(quotes=quotes, own=a.own)
    ops = [{"op": "set", "id": a.id, "fields": {"next": after, "unread": True}}]
    send(folder, {"ops": ops, "say": says["revise"] % label(n), "waiting": False})


def put_page(folder, a):
    b, src = Board(folder).load(), Path(a.path).resolve()
    main = src / "index.html" if src.is_dir() else src
    if not main.is_file() or main.suffix.lower() not in PAGES:
        sys.exit("%s: a page is a folder with index.html, or a file ending in %s" % (src, ", ".join(sorted(PAGES))))
    for k in a.shows + a.misses:
        one(b, k, ("idea",))
    if a.group:
        one(b, a.group, ("group",))
    nid, parent = fresh("p"), "V" if "V" in b["nodes"] else "W"
    ops = [{"op": "set", "id": nid, "fields": {"kind": "page", "parent": parent, "order": last(b, parent), "key": a.title, "text": a.about, "file": place(src, folder / "works", nid), "date": time.strftime("%m-%d"), "by": "agent", "group": a.group}}]
    ops += [{"op": "link", "id": k + "-" + nid, "link": {"a": k, "b": nid, "rel": rel, "by": "agent"}} for rel, ids in (("has", a.shows), ("lacks", a.misses)) for k in ids]
    send(folder, {"ops": ops, "say": SAYS[b["lang"]]["page"] % a.title, "waiting": False})


def put_source(folder, a):
    b = Board(folder).load()
    try:
        s = json.loads(sys.stdin.read() if a.file == "-" else Path(a.file).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        sys.exit("%s: %s" % (a.file, e))
    c = Check({}, b["base"])
    c.root = Path(b["root"])
    c.source(s, "source")
    if not c.errors and "src-" + s["id"] in b["nodes"]:
        c.fail("source " + s["id"], "is already on the board")
    if c.errors:
        report(c.errors, ", nothing added")
        sys.exit(1)
    n = card(s["id"], c.sources[s["id"]])
    nid, parent = n.pop("id"), "S" if s["kind"] == "said" else "W"
    n.update(parent=parent, order=last(b, parent), by="you" if s["kind"] == "said" else "source")
    send(folder, {"ops": [{"op": "set", "id": nid, "fields": n}], "say": SAYS[b["lang"]]["source"] % n["key"]})


def export(folder, out):
    """One file with every page inside it. It keeps no changes: the person copies them out."""
    b, files = Board(folder).load(), {}
    for n in b["nodes"].values():
        if n["kind"] == "page":
            f = work(folder, n["file"])
            if not f:
                sys.exit("nothing written: the page %s names a file that is not in the board's works folder: %s" % (n["id"], n["file"]))
            if f.suffix.lower() == ".html":
                files[n["file"]] = f.read_text(encoding="utf-8", errors="replace") + LEAVE
            else:
                files[n["file"]] = "data:%s;base64,%s" % (TYPES[f.suffix.lower()], base64.b64encode(f.read_bytes()).decode("ascii"))
    for k in ("base", "root", "log"):
        b.pop(k, None)
    html = (HERE / "board.html").read_text(encoding="utf-8").replace(MARK, script(dict(b, log=[]))).replace(FILES, script(files))
    Path(out).write_text(html, encoding="utf-8", newline="\n")
    size = len(html.encode("utf-8"))
    print("%d bytes written to %s" % (size, out))
    if size > PANE:
        print("over %d bytes: a browser opens it, the Claude desktop app's file pane may not" % PANE)


def main(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True, metavar="COMMAND")

    def command(name, *args):
        c = s.add_parser(name)
        c.add_argument("dir")
        for a in args:
            c.add_argument(a)
        return c
    command("serve").add_argument("--port", type=int, default=PORT)
    command("wait")
    command("read").add_argument("--all", action="store_true")
    command("show")
    command("seen")
    command("stop")
    command("export", "out")
    command("source", "file")
    command("reply", "id", "text")
    for name, at in (("add", "parent"), ("propose", "parent"), ("revise", "id")):
        c = command(name, at)
        c.add_argument("--title")
        c.add_argument("--text")
        c.add_argument("--from", dest="quote", nargs="+", action="append", default=[], metavar=("SOURCE", "WORDS"))
        if name != "add":
            c.add_argument("--why", required=True)
            c.add_argument("--own", choices=OWN)
        if name == "propose":
            c.add_argument("--against", required=True, help="the strongest case against it")
        if name != "revise":
            c.add_argument("--joins", choices=JOINS)
    c = command("page", "path")
    c.add_argument("--title", required=True)
    c.add_argument("--about", required=True)
    c.add_argument("--shows", action="append", default=[], metavar="ID")
    c.add_argument("--misses", action="append", default=[], metavar="ID")
    c.add_argument("--group", metavar="ID", help="the group this page lays out; its heading opens the page")
    a = p.parse_args(argv)
    folder = Path(a.dir).resolve()
    _, problem = load(folder / "board.json")
    if problem:
        sys.exit("no board in %s; build.py makes one" % folder)
    if a.cmd == "serve":
        return serve(folder, a.port)
    if a.cmd in ("wait", "read"):
        if a.cmd == "wait":
            wait(folder)
        read(folder, getattr(a, "all", False))
    elif a.cmd == "show":
        show(Board(folder).load())
    elif a.cmd == "stop":
        print("stopped" if ask(folder, "/stop", {}) is not None else "not running")
    elif a.cmd == "export":
        export(folder, a.out)
    elif a.cmd == "page":
        put_page(folder, a)
    elif a.cmd == "source":
        put_source(folder, a)
    else:
        edit(folder, a)
    return 0


if __name__ == "__main__":
    # A board holds text a console in a legacy encoding cannot always print.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)
