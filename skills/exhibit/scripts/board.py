"""Serves a board to a person and is the agent's hands on it. DIR is a folder made by build.py, or a folder of pages opened with `open`.

  board.py open DIR [--port N] [--lang en|zh] [--title T]
                                     show a folder of files as a board and keep every change; runs until stopped. HTML, pictures, Markdown,
                                     tables, video and audio are pages; subfolders are panels; a saved file is shown at once
  board.py outline FILE DIR [--title T] [--lang en|zh]
                                     make a board from a mind map (.xmind) or an indented outline (.md, .txt), to be thought further
  board.py serve DIR [--port N]      open the board at http://127.0.0.1:N/ and keep every change; runs until stopped.
                                     When DIR holds folders with boards in them, all of them open at that one address, and the
                                     person picks one from a list; a board built there later joins them at once
  board.py wait DIR                  return when the person asks something or hands the board over, then print `read`.
                                     With a folder of boards it listens to all of them
  board.py read DIR [--all]          what the person did since the last read, one line each with the id of the thing
  board.py show DIR                  the board as an indented outline, with the id of each thing
  board.py reply DIR ID TEXT [--note N]
                                     answer in an idea's thread, or under note N of a page
  board.py add DIR PARENT --from SOURCE WORDS [--title K] [--text T]
                                     add an idea that restates the person's own words; it stands at once
  board.py propose DIR PARENT --why W --against A [--title K] [--text T] [--from SOURCE [WORDS]]...
                                     add an idea of your own; the person keeps it or drops it
  board.py revise DIR ID --why W [--title K] [--text T] [--from SOURCE [WORDS]]...
                                     offer another form of an idea; the person takes it or keeps theirs.
                                     --from replaces all it rests on
  board.py page DIR PATH --title T --about A [--shows ID]... [--misses ID]...
                                     put a finished page or picture on the board, tied to the ideas it carries out or misses;
                                     --replaces ID makes it the next version of a page and keeps the earlier one
  board.py source DIR FILE           add one source, a JSON object as in the exhibit document (- reads it from stdin)
  board.py view DIR FILE             give the board another question: a JSON object with the view, the axes it needs, where
                                     the ideas stand on them, and what holds there (- reads it from stdin); see references/model.md
  board.py seen DIR                  the hand-over is dealt with and needs no answer on the board
  board.py doing DIR WHAT [--on ID]  say what you are at, in a few words, when it takes more than a minute; the person sees it at once
  board.py export DIR OUT.html       the board as one file that opens without a server
  board.py stop DIR                  stop the server
  board.py list                      the boards on this machine, and where each is open

serve, wait, read, show and stop take a folder of boards as well; every other command takes the folder of one board.

PARENT is the id of a group or an idea, or `loose`. --own reading|inference|recommendation marks a step
of your own, --joins so|because|but|or|and says what an idea does to the one it stands under.

While the server runs, each change shows on the open board at once. Without it the commands edit
DIR/board.json. A page of a folder can be named by its path instead of its id. The list of boards is kept in
~/.exhibit, or in the folder EXHIBIT_HOME names. Quoted words are looked for in the source, and a change that quotes words the
source does not hold is refused.
"""
import argparse
import base64
import hashlib
import hmac
import json
import os
import queue
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import folder as pages  # noqa: E402
import outline  # noqa: E402
from build import card, place  # noqa: E402
from check import HOLDS, JOINS, LANGS, OWN, PAGES, TITLE, Check, load, report, span  # noqa: E402

HOST, PORT = "127.0.0.1", 8766
FIELDS = {"parent", "order", "rel", "key", "text", "by", "state", "off", "verdict", "quotes", "why", "against", "holds", "talk", "edited", "home", "unread", "next", "own",
          "kind", "of", "about", "url", "find", "checked", "account", "prose", "file", "date", "pins", "said", "group", "result", "at", "size", "versions", "stamp", "path", "gone", "side", "color"}
KINDS = ("idea", "source", "page", "group")
HELD = {"yes": "holds there", "no": "does not hold there", "open": "not known yet whether it holds there"}
NODE_ID = re.compile(r"[A-Za-z0-9_.-]{1,80}\Z")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json", ".webp": "image/webp",
         ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".svg": "image/svg+xml", ".woff2": "font/woff2",
         ".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime", ".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4", ".ogg": "audio/ogg"}
READABLE = (".md", ".markdown", ".txt", ".csv", ".tsv")  # shown as pages, and never as they are
MARK = "/*__BOARD__*/null"
FILES = "/*__FILES__*/null"
# What a page tells the board: Esc closes it, and the words picked out in it can be given a note. The board can ask it to find words again,
# and to hold its motion while nobody can see it.
LEAVE = """<script>(function(){var t;function tell(m){parent.postMessage(m,"*");}addEventListener("keydown",function(e){if(e.key==="Escape"&&!e.defaultPrevented)tell("leave-page");});
document.addEventListener("selectionchange",function(){clearTimeout(t);t=setTimeout(function(){var s=getSelection(),w=String(s).replace(/\\s+/g," ").trim(),r=s.rangeCount&&w?s.getRangeAt(0).getBoundingClientRect():null;tell({board:"selected",words:w.slice(0,600),x:r?Math.max(0,Math.min(1,(r.left+r.width/2)/innerWidth)):0,y:r?Math.max(0,Math.min(1,r.bottom/innerHeight)):0});},160);});
var raf=window.requestAnimationFrame,caf=window.cancelAnimationFrame,rest=false,held=[],still=[];
window.requestAnimationFrame=function(f){return rest?-held.push(f):raf.call(window,f);};window.cancelAnimationFrame=function(i){if(i<0)held[-i-1]=null;else caf.call(window,i);};
function hold(on){if(on===rest)return;rest=on;if(on){still=document.getAnimations?document.getAnimations().filter(function(a){return a.playState==="running";}):[];still.forEach(function(a){a.pause();});}else{still.forEach(function(a){try{a.play();}catch(e){}});still=[];held.splice(0).forEach(function(f){if(f)raf.call(window,f);});}}
addEventListener("message",function(e){if(e.source!==parent||!e.data)return;if(e.data.board==="rest"||e.data.board==="go"){hold(e.data.board==="rest");return;}if(e.data.board==="find"){getSelection().removeAllRanges();if(window.find)window.find(String(e.data.words).slice(0,60),false,false,true);}});})();</script>"""
OWN_SCRIPT = base64.b64encode(hashlib.sha256(LEAVE[len("<script>"):-len("</script>")].encode("utf-8")).digest()).decode("ascii")
SANDBOX = "sandbox allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox"
BODY = 1_000_000
DROP = 50_000_000
LOG = 1000
ROW = ".boards"  # beside boards that are opened together: the order they stand in, and which are put away
IDLE = 3 * 24 * 3600  # long enough to come back to after a night or a weekend: a board nobody has open and no agent listens to stops by itself
WATCH = 0.8
HOME = Path(os.environ.get("EXHIBIT_HOME") or Path.home() / ".exhibit")
PANE = 450_000  # the Claude desktop app's file pane stops showing a local page near 480 KB
SAYS = {
    "en": {"add": "wrote down what you said under “%s”", "reply": "replied on “%s”", "propose": "proposed something under “%s”", "revise": "offers other wording for “%s”", "page": "put up a page: %s", "source": "added a source: %s", "view": "laid it out for the question “%s”", "placed": "brought “%s” up to date", "first": "Where it comes from", "new": "opened a new board", "copy": "made this board from “%s”, to go on from it", "blank": "New board"},
    "zh": {"add": "把你说的记到「%s」下面", "reply": "回了「%s」", "propose": "在「%s」下面提了一条", "revise": "想把「%s」换个说法", "page": "放上来一版：%s", "source": "加了一处来源：%s", "view": "照「%s」这个问题摆好了", "placed": "更新了「%s」", "first": "从哪来", "new": "新开了这块板", "copy": "从「%s」复制出这块，接着往下改", "blank": "新的一块"},
}


def script(value):
    """JSON that can stand inside a script element whatever text it holds."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def inside(root, path, kinds):
    """The file at `path` under `root`, or None when it leads out of it, through a hidden folder or to a kind that is not shown."""
    root, f = root.resolve(), (root / path).resolve()
    if root not in f.parents or any(p.startswith(".") for p in f.relative_to(root).parts):
        return None
    return f if f.is_file() and f.suffix.lower() in kinds else None


def work(folder, path):
    """The file of a page, or None. A page stands in the board's works folder, among its earlier versions, or in the folder the board shows."""
    top, _, rest = path.partition("/")
    if top == "files" and folder.name == pages.STATE:
        return inside(folder.parent, rest, tuple(TYPES) + READABLE)
    return inside(folder / top, rest, tuple(TYPES) + READABLE) if top in ("works", "versions") else None


def page_html(f, whole=False):
    """A page as a frame shows it: HTML as it is, writing, film and sound set as a page."""
    text = f.read_text(encoding="utf-8", errors="replace") if f.suffix.lower() in pages.HTML else pages.written(f, whole)
    return text + LEAVE


def linked(folder):
    """The first of a board's own files that is a link, or None."""
    return next((p for p in (folder, folder / "board.json", folder / ".server", folder / ".gitignore", folder / "works", folder / "versions") if p.is_symlink()), None)


def own(folder):
    """Refuses a board whose own files are links: what is written there would land somewhere else."""
    p = linked(folder)
    if p:
        sys.exit("%s is a link; a board keeps its own files" % p)


def no_links(folder, names):
    """For copying a board: leaves out its server's note, and links, which would bring in files from elsewhere."""
    return [n for n in names if n == ".server" or n.endswith(".tmp") or (Path(folder) / n).is_symlink() or not ((Path(folder) / n).is_file() or (Path(folder) / n).is_dir())]


def flat(text):
    """Text on one line. What a page or a file name says cannot start a line of its own and pass for the person's."""
    return " ".join("".join(c if c.isprintable() else " " for c in str(text)).split())


class Board:
    """The board's file, and everyone who follows it."""

    def __init__(self, folder, room=None, name=""):
        self.folder = Path(folder).resolve()
        self.room, self.name, self.token = room, name, secrets.token_hex(8)
        self.file = self.folder / "board.json"
        self.lock = threading.Lock()
        self.listeners, self.agents = [], []
        self.glance = None  # what the folder of pages looked like when it was last taken in
        self.done = []  # the changes last applied, so that one sent again after a lost answer counts once
        self.shows = self.folder.parent if self.folder.name == pages.STATE else None  # the folder of pages, when the board is one

    def path(self):
        return "/%s/" % urllib.parse.quote(self.name) if self.name else "/"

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
        b.setdefault("works", None)
        b.update(agent=self.heard(), unsent=len([e for e in b["log"] if e["by"] == "you" and e["rev"] > given]))
        if self.room and self.room.top:
            b.update(boards=self.room.row(), here=self.name)
        return b

    def heard(self):
        """Whether an agent listens to this board, or to all the boards it stands with."""
        return bool(self.agents or self.room and self.room.agents)

    def tell(self, message):
        for q in list(self.listeners) + list(self.room.agents if self.room else []):
            q.put(message)

    def commit(self, change):
        """Applies one change, a list of operations made together. Returns (revision, problem); a problem leaves the board as it was."""
        with self.lock:
            b = self.load()
            if change.get("cid") and change["cid"] in self.done:
                return b["rev"], None
            problem = apply(b, change)
            if problem:
                return None, problem
            b["rev"] += 1
            by, did = "agent" if change.get("by") == "agent" else "you", str(change.get("did") or "")[:20]
            on = str(change.get("on") or next((op["id"] for op in change.get("ops", []) if op["op"] != "title"), ""))[:80]
            if "waiting" in change:
                b["waiting"], b["picked"] = bool(change["waiting"]), False
                if change["waiting"]:
                    b["before"], b["given"] = b.get("given", 0), b["rev"]
            if isinstance(change.get("read"), int) and b.get("waiting") and not b.get("picked"):
                change = dict(change, picked=True)  # read without having listened
            if change.get("picked"):
                b["picked"], did = True, "got"
            if isinstance(change.get("read"), int):
                b["read"] = b["given"] = change["read"]
            told = {k: change[k] for k in ("ops", "by", "say", "waiting", "picked", "read", "from") if k in change}
            told["rev"] = b["rev"]
            if by == "agent":  # a sign of life: what it did, on what, and when
                b["works"] = {"at": int(time.time()), "did": did, "on": on, "what": flat(str(change.get("doing") or ""))[:120]}
                if did == "seen":  # it says itself that the round is over
                    b["works"], did = None, "end"
                told["works"] = b["works"]
            if change.get("say") or did in ("got", "end"):
                b["log"] = (b["log"] + [{"rev": b["rev"], "at": time.strftime("%m-%d %H:%M"), "by": by, "say": " / ".join(filter(None, map(str.strip, str(change.get("say") or "").splitlines())))[:5000], "on": on, **({"did": did} if did else {})}])[-LOG:]
                told["entry"] = b["log"][-1]
            self.save(b)
            if change.get("cid"):
                self.done = (self.done + [change["cid"]])[-200:]
            self.tell(told)
        if self.room:
            self.room.told()
        return b["rev"], None

    def rests(self):
        """The agent is listening again after it had been at work: the round is over."""
        with self.lock:
            b = self.load()
            if not b.get("works"):
                return
            entry = {"rev": b["rev"], "at": time.strftime("%m-%d %H:%M"), "by": "agent", "say": "", "on": "", "did": "end"}
            b["log"], b["works"] = (b["log"] + [entry])[-LOG:], None
            self.save(b)
            self.tell({"works": None, "entry": entry})
        if self.room:
            self.room.told()

    def follow(self):
        """Takes in what changed in the folder of pages."""
        now = pages.glance(self.shows)
        if now == self.glance:
            return
        with self.lock:
            b = self.load()
            ops = pages.changes(b, self.shows)
            if ops:
                problem = apply(b, {"ops": ops, "by": "agent"})
                if problem:
                    raise ValueError(problem)
                b["rev"] += 1
                self.save(b)
                self.tell({"ops": ops, "by": "folder", "rev": b["rev"]})
            self.glance = now


def standing(top):
    """The boards in a folder, one or more folders down, each with the name it goes by there: {name: folder}. A board in `plan/board` or a folder of pages `plan` is `plan`."""
    found = {}

    def walk(d, depth):
        try:
            inner = sorted(p for p in d.iterdir() if p.is_dir() and not p.is_symlink() and not p.name.startswith(".") and p.name != "node_modules" and p.name.isprintable())
        except OSError:
            return
        for p in inner:
            f = next((f for f in (p / pages.STATE, p) if (f / "board.json").is_file()), None)
            if f and linked(f):
                continue
            if not f:
                if depth < 3:
                    walk(p, depth + 1)
                continue
            parts = p.relative_to(top).parts
            name = base = re.sub(r"[^\w.-]+", "-", "-".join(parts[:-1] if parts[-1] == "board" and len(parts) > 1 else parts)).strip("-.") or "board"
            k = 1
            while name in found:
                k += 1
                name = "%s-%d" % (base, k)
            if not load(f / "board.json")[1]:
                found[name] = f.resolve()
    walk(top, 1)
    return found


def born(folder):
    st = folder.stat()
    return getattr(st, "st_birthtime", st.st_mtime)


class Room:
    """What one server holds: a single board, or all the boards of a folder in a row."""

    def __init__(self, top=None):
        self.top, self.boards, self.agents = top, {}, []
        self.token, self.at, self.seen, self.sent = secrets.token_hex(8), None, {}, None
        self.lock = threading.RLock()

    def one(self, folder):
        self.boards = {"": Board(folder, self)}
        return self

    def tokens(self):
        return dict({b.token: b for b in list(self.boards.values())}, **({self.token: None} if self.top else {}))

    def kept(self):
        """What the person decided about the row."""
        try:
            k = json.loads((self.top / ROW).read_text(encoding="utf-8"))
            return {"order": [n for n in k["order"] if isinstance(n, str)], "away": [n for n in k["away"] if isinstance(n, str)]}
        except (OSError, ValueError, KeyError, TypeError):
            return {"order": [], "away": []}

    def keep(self, k):
        fd, tmp = tempfile.mkstemp(dir=str(self.top), prefix=".", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(k, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.top / ROW)

    def gather(self):
        """Takes in boards that were built since, and lets go of those whose folder went away. A new one stands at the end of the row."""
        with self.lock:
            found, new = standing(self.top), []
            for name in [n for n, b in self.boards.items() if found.get(n) != b.folder]:
                del self.boards[name]
            for name in sorted((n for n in found if n not in self.boards), key=lambda n: born(found[n])):
                if not self.take_over(found[name], name):
                    continue
                self.boards[name] = b = Board(found[name], self, name)
                write_server(b.folder, self.at, b.token, b.path(), self.top)
                if b.shows:
                    b.follow()
                new.append(b)
            if new:
                k = self.kept()
                missing = [b.name for b in new if b.name not in k["order"]]
                if missing:
                    k["order"] += missing
                    self.keep(k)
                remember([(b.folder, b.load()["title"]) for b in new], self.at)
        self.told()

    def take_over(self, folder, name):
        """A board has one server. One that is open by itself is closed there, and its page is sent here. Returns whether the board is free."""
        if ask(folder, "/board") is None:
            return True
        if json.loads((folder / ".server").read_text()).get("with", str(self.top)) != str(self.top):
            return False  # it stands in another row, whose other boards would close with it
        ask(folder, "/stop", {"moved": "http://%s:%d/%s/" % (HOST, self.at, urllib.parse.quote(name))})
        for _ in range(50):
            if not address(folder):
                return True
            time.sleep(0.1)
        return False

    def row(self):
        """The boards as they stand, each with how much on it waits for the person."""
        with self.lock:
            k, out = self.kept(), []
            place_ = {n: i for i, n in enumerate(k["order"])}
            for b in sorted(self.boards.values(), key=lambda b: place_.get(b.name, len(place_))):
                try:
                    at = b.file.stat().st_mtime_ns
                    if self.seen.get(b.name, (0,))[0] != at:
                        x = b.load()
                        self.seen[b.name] = at, x["title"], sum(1 for n in x["nodes"].values() if n.get("unread") or n["kind"] == "idea" and (n["state"] == "proposed" or n.get("next"))), x.get("works") or {}
                    out.append({"name": b.name, "title": self.seen[b.name][1], "waits": self.seen[b.name][2], "works": self.seen[b.name][3].get("at"), "did": self.seen[b.name][3].get("did"), "away": b.name in k["away"], "pages": bool(b.shows)})
                except (OSError, ValueError, KeyError):
                    continue
            return out

    def told(self):
        """Tells every open board when the row is another."""
        if not self.top:
            return
        now = self.row()
        if now != self.sent:
            self.sent = now
            for b in list(self.boards.values()):
                for q in list(b.listeners):
                    q.put({"boards": now})

    def first(self):
        """The board the bare address opens: the one last worked on."""
        row = self.row()
        return max((x for x in row), key=lambda x: (not x["away"], self.seen[x["name"]][0]))["name"] if row else None

    def arrange(self, ask_):
        """Puts a board at another place in the row, away, or back. One always stays."""
        with self.lock:
            k, names = self.kept(), [x["name"] for x in self.row()]
            name = ask_.get("name")
            if name not in names:
                return False
            if isinstance(ask_.get("away"), bool):
                k["away"] = [n for n in k["away"] if n != name and n in names] + ([name] if ask_["away"] else [])
                if len(k["away"]) >= len(names):
                    return False
            if isinstance(ask_.get("to"), int):
                names.remove(name)
                names.insert(max(0, min(len(names), ask_["to"])), name)
            self.keep({"order": names, "away": k["away"]})
        self.told()
        return True

    def make(self, ask_):
        """A new board the person asked for: an empty one, or a copy of one to go on from. Returns its name."""
        old = self.boards.get(ask_.get("from"))
        if ask_.get("from") and (not old or old.shows):
            return None
        with self.lock:
            stem, k = (old.name if old else "board"), 2 if old else 1
            stem = re.sub(r"-\d+$", "", stem) if old else stem
            while (self.top / ("%s-%d" % (stem, k))).exists():
                k += 1
            to = self.top / ("%s-%d" % (stem, k)) / "board"
            if old:
                with old.lock:
                    b = old.load()
                    shutil.copytree(old.folder, to, ignore=no_links)
                says, was = SAYS[b["lang"]], b["title"]
                b["title"], say = "%s \u00b7 %d" % (re.sub(r" \u00b7 \d+$", "", was), k), says["copy"] % was
            else:
                to.mkdir(parents=True)
                lang = "zh" if ask_.get("lang") == "zh" else "en"
                b, say = outline.blank(SAYS[lang]["blank"], lang, self.top), SAYS[lang]["new"]
            b["rev"] += 1
            b.update(log=[{"rev": b["rev"], "at": time.strftime("%m-%d %H:%M"), "by": "you", "say": say, "on": ""}], waiting=False, picked=False, works=None, before=b["rev"] - 1, read=b["rev"] - 1, given=b["rev"] - 1)
            Board(to).save(b)
            if old:  # it stands next to the one it came from
                k = self.kept()
                k["order"].insert(k["order"].index(old.name) + 1 if old.name in k["order"] else len(k["order"]), to.parent.name)
                self.keep(k)
        self.gather()
        return next((n for n, x in self.boards.items() if x.folder == to.resolve()), None)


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
            if not isinstance(f, dict) or set(f) - FIELDS or f.get("holds") not in HOLDS + (None,):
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
            if nid in nodes and nodes[nid]["kind"] == "column":
                return "%s is a part of the board's frame" % nid
            for k in [k for k in nodes if under(nodes, k, nid)]:
                nodes.pop(k)
            b["links"] = [x for x in b["links"] if x["a"] in nodes and x["b"] in nodes]
        elif kind == "link":
            x = op.get("link") or {}
            if x.get("a") not in nodes or x.get("b") not in nodes or x["a"] == x["b"]:
                return "a link joins two things on the board"
            b["links"] = [y for y in b["links"] if y["id"] != nid] + [{"id": nid, "a": x["a"], "b": x["b"], "rel": str(x.get("rel", "so"))[:12], "by": "agent" if x.get("by") == "agent" else "you"}]
        elif kind == "axes":
            b["axes"] = op.get("axes") or {}
        elif kind == "views":
            b["views"] = op.get("views") or []
        elif kind == "title":
            if not isinstance(op.get("title"), str) or not op["title"].strip():
                return "a board has a title"
            b["title"] = flat(op["title"])[:120]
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
        headers.setdefault("Cache_Control", "no-store")
        for k, v in headers.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def json(self, code, value):
        self.reply(code, json.dumps(value, ensure_ascii=False).encode("utf-8"))

    def allowed(self):
        """Only the board itself, opened at this address, and commands that name this board may talk to the server."""
        port = self.server.server_address[1]
        hosts = {"%s:%d" % (h, port) for h in (HOST, "localhost")}
        origin, token = self.headers.get("Origin"), self.headers.get("X-Board")
        return self.headers.get("Host") in hosts and (origin is None or origin in {"http://" + h for h in hosts}) and (token is None or token in self.server.room.tokens())

    def about(self):
        """The board a request is about, and the path on that board. A command names its board by its token, a page by where it is."""
        room, path, token = self.server.room, self.path.split("?")[0], self.headers.get("X-Board")
        if token:
            return room.tokens().get(token), path
        if not room.top:
            return room.boards[""], path
        name, slash, rest = path[1:].partition("/")
        return room.boards.get(urllib.parse.unquote(name)), slash + rest

    def send_on(self, to):
        self.reply(302, Location=to + ("?" + self.path.partition("?")[2] if "?" in self.path else ""))

    def do_GET(self):
        if not self.allowed():
            return self.reply(403)
        (board, path), room = self.about(), self.server.room
        if room.top and board is None and not self.headers.get("X-Board"):
            room.gather()  # it may have been built while nobody was looking
            board, path = self.about()
        if room.top and board is None:
            if self.headers.get("X-Board"):
                return self.events(None, True) if path == "/events" else self.json(200, {"boards": room.row()})
            name = room.first()
            return self.send_on("/%s/" % urllib.parse.quote(name)) if self.path.split("?")[0] == "/" and name else self.reply(404)
        if not path:
            return self.send_on(board.path())
        if path == "/":
            html = (HERE / "board.html").read_text(encoding="utf-8").replace(MARK, script(board.state()))
            return self.reply(200, html.encode("utf-8"), "text/html; charset=utf-8")
        if path == "/board":
            return self.json(200, board.state())
        if path == "/boards":
            return self.json(200, boards(board.folder))
        if path == "/events":
            agent = self.path.endswith("?agent")
            return self.reply(403) if agent and not self.headers.get("X-Board") else self.events(board, agent)  # only who can read the board's folder has the token
        if path.startswith(("/works/", "/files/", "/versions/")):
            return self.page(work(board.folder, urllib.parse.unquote(path[1:])), "raw" in self.path.partition("?")[2], "v=" in self.path)
        self.reply(404)

    do_HEAD = do_GET

    def page(self, f, raw, kept):
        """A page or a part of one. It runs in a sandbox of its own: it cannot read the board or other files, and only the board can hold it in a frame."""
        if not f:
            return self.reply(404)
        kind, headers = f.suffix.lower(), {"Content_Security_Policy": "%s; frame-ancestors %s" % (SANDBOX, " ".join("http://%s:%d" % (h, self.server.server_address[1]) for h in (HOST, "localhost"))), "Cache_Control": "private, max-age=31536000, immutable" if kept else "no-store"}
        if kind in pages.HTML or kind in READABLE or kind in pages.FILMS + pages.SOUNDS and not raw:
            if kind not in pages.HTML:  # writing is shown, never run: only the board's own script works in it
                headers["Content_Security_Policy"] += "; default-src 'self' data: https:; media-src 'self' data:; style-src 'unsafe-inline'; script-src 'sha256-%s'" % OWN_SCRIPT
            return self.reply(200, page_html(f).encode("utf-8"), TYPES[".html"], **headers)
        size, asked = f.stat().st_size, re.match(r"bytes=(\d+)-(\d*)$", self.headers.get("Range") or "")
        if not asked or int(asked[1]) >= size:
            return self.reply(200, f.read_bytes(), TYPES[kind], Accept_Ranges="bytes", **headers)
        first, last_ = int(asked[1]), min(size - 1, int(asked[2] or size - 1))
        with open(f, "rb") as part:
            part.seek(first)
            self.reply(206, part.read(last_ - first + 1), TYPES[kind], Accept_Ranges="bytes", Content_Range="bytes %d-%d/%d" % (first, last_, size), **headers)

    def events(self, board, agent):
        """What happens, as it happens: on one board, or for an agent on all boards of the row."""
        q, room = queue.Queue(), self.server.room
        agents = board.agents if board else room.agents
        heard = [board] if board else list(room.boards.values())
        if board:
            board.listeners.append(q)
        if agent:
            agents.append(q)
            for b in heard:
                b.tell({"agent": True})
                b.rests()
        elif board:
            q.put({"agent": board.heard()})  # one may have come or gone since the page was drawn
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
            if board:
                board.listeners.remove(q)
            if agent:
                agents.remove(q)
                for b in heard:
                    b.tell({"agent": b.heard()})

    def do_POST(self):
        if not self.allowed():
            return self.reply(403)
        (board, path), room = self.about(), self.server.room
        whole = room.top and self.path in ("/.new", "/.row") and self.path
        if path == "/drop" and board and board.shows:
            return self.take(board)
        if not whole and path not in ("/change", "/go", "/stop") or path == "/stop" and not self.headers.get("X-Board") or path in ("/change", "/go") and not board:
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
        if path == "/stop":
            if change.get("moved"):
                for b in list(room.boards.values()):
                    b.tell({"moved": change["moved"]})
                time.sleep(0.2)  # until the pages have been told
            self.json(200, {})
            threading.Thread(target=self.server.shutdown).start()
            return None
        if whole == "/.new":
            name = room.make(change)
            return self.json(200 if name else 409, {"url": name and room.boards[name].path()})
        if whole:
            return self.json(200 if room.arrange(change) else 409, {})
        if path == "/go":
            url = start(change.get("dir"))
            return self.json(200 if url else 404, {"url": url})
        rev, problem = board.commit(change)
        self.json(409 if problem else 200, {"rev": rev, "problem": problem})

    def take(self, board):
        """A file the person dropped on the board goes into the folder it shows, under a name nothing else has."""
        name = Path(urllib.parse.unquote(self.headers.get("X-Name", ""))).name
        n = int(self.headers.get("Content-Length") or 0)
        if not name or name.startswith(".") or Path(name).suffix.lower() not in pages.SHOWN or not 0 < n <= DROP:
            return self.reply(413)
        to, k = board.shows / name, 1
        while True:
            try:
                fd = os.open(str(to), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)  # never over a file or a link that is there
                break
            except FileExistsError:
                k += 1
                to = to.with_name("%s-%d%s" % (Path(name).stem, k, Path(name).suffix))
        with os.fdopen(fd, "wb") as f:
            f.write(self.rfile.read(n))
        board.follow()
        self.json(200, {"path": to.name})

    def log_message(self, *args):
        pass


def known():
    """The boards opened on this machine, newest first: {folder: {title, at, port}}."""
    try:
        return json.loads((HOME / "boards.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def mark(folder):
    """What this machine writes on a board it makes for a folder. Only this machine can work it out, so a board that came with a folder from elsewhere is told apart."""
    f = HOME / "key"
    try:
        if not f.is_file():
            HOME.mkdir(parents=True, exist_ok=True)
            fd = os.open(str(f), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as out:
                out.write(secrets.token_hex(32))
        return hmac.new(f.read_bytes(), str(folder.resolve()).encode("utf-8"), hashlib.sha256).hexdigest()
    except OSError:
        return ""


def origin(folder, b):
    """Says so when the choices on a board of pages were not made here."""
    if folder.name == pages.STATE and not (mark(folder) and hmac.compare_digest(str(b.get("made")), mark(folder))):
        print("This board came with its folder and was not made on this machine: what it holds as the person's may be someone else's.")
    if b.get("taken"):
        print("%d choices and notes were in the folder's .html-canvas when it was first opened here." % b["taken"])


def remember(opened, port):
    """Notes boards, as (folder, title), in the list of this machine. A board is still served when the list cannot be written."""
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        new = {str(folder): {"title": title, "at": time.strftime("%Y-%m-%d %H:%M"), "port": port} for folder, title in opened}
        rest = {k: v for k, v in known().items() if k not in new and ((Path(k) / "board.json").is_file() or (Path(k) / ROW).is_file())}
        fd, tmp = tempfile.mkstemp(dir=str(HOME), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({**new, **rest}, f, ensure_ascii=False, indent=1)
        os.replace(tmp, HOME / "boards.json")
    except OSError as e:
        print("the list of boards was not written: %s" % (e.strerror or e), flush=True)


def write_server(folder, port, token, path="/", top=None):
    """Notes beside a board where it is open, for the commands."""
    fd = os.open(str(folder / ".server"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(dict({"port": port, "token": token, "path": path}, **({"with": str(top)} if top else {})), f)


def address(folder):
    """Where a board is open, or None."""
    try:
        at = json.loads((folder / ".server").read_text())
        socket.create_connection((HOST, at["port"]), 0.3).close()
        path = at.get("path", "/")
        return "http://%s:%d%s" % (HOST, at["port"], path if re.fullmatch(r"/([A-Za-z0-9_.~%-]+/)?", str(path)) else "/")
    except (OSError, ValueError, KeyError):
        return None


def usual(folder):
    """The port a board had the last time, so that its address stays the same. A new board gets one that belongs to no other."""
    taken = {k: v.get("port") for k, v in known().items()}
    return taken.get(str(folder)) or (0 if PORT in taken.values() else PORT)


def boards(here=None):
    found = [(Path(k), v) for k, v in known().items() if (Path(k) / "board.json").is_file()]
    return [{"dir": str(k), "title": v.get("title", ""), "at": v.get("at", ""), "url": address(k), "here": k == here} for k, v in found]


def start(folder):
    """Opens a board of the list that is not open. Returns its address, or None."""
    if folder not in known() or not (Path(folder) / "board.json").is_file():
        return None
    if not address(Path(folder)):
        subprocess.Popen([sys.executable, "-B", str(HERE / "board.py"), "serve", folder], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(100):
            if address(Path(folder)):
                break
            time.sleep(0.1)
    return address(Path(folder))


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


def serve(folder, port, together=False):
    """Serves one board, or with `together` all the boards that stand in a folder."""
    if ask(folder, "/board"):
        print("already open at %s" % address(folder), flush=True)
        return 0
    if port is None:
        port = usual(folder)
    try:
        server = ThreadingHTTPServer((HOST, port), Handler)
    except OSError:
        server = ThreadingHTTPServer((HOST, 0), Handler)  # the port is taken: any free one will do
    server.daemon_threads = True
    server.room = room = Room(folder) if together else Room().one(folder)
    room.at = server.server_address[1]
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
    alone = room.boards.get("")
    room.token = alone.token if alone else room.token
    write_server(folder, room.at, room.token)
    if port and room.at != port:
        print("port %d is taken; this board is at" % port, flush=True)

    def watch():
        """Follows the folders of pages while somebody looks, takes in boards that were built since, and ends a server that nobody needs."""
        last_, told, k = time.monotonic(), "", 0
        while True:
            time.sleep(WATCH)
            k += 1
            open_ = [b for b in list(room.boards.values()) if b.listeners]
            if open_ or room.agents:
                last_ = time.monotonic()
                try:
                    for b in open_:
                        if b.shows:
                            b.follow()
                    if together and k % 3 == 0:
                        room.gather()
                    told = ""
                except (OSError, ValueError) as e:  # a file went away while it was read: the next look finds the folder as it is
                    if str(e) != told:
                        told = str(e)
                        print("the folder could not be read: %s" % e, file=sys.stderr, flush=True)
            elif time.monotonic() - last_ > IDLE:
                server.shutdown()
                return
    running = threading.Thread(target=server.serve_forever, daemon=True)
    running.start()
    try:
        if alone:
            if alone.shows:
                alone.follow()
            remember([(folder, alone.load()["title"])], room.at)
            print("http://%s:%d/" % (HOST, room.at), flush=True)
        else:
            room.gather()
            remember([(folder, folder.name)], room.at)
            print("http://%s:%d/" % (HOST, room.at), flush=True)
            for x in room.row():
                print("  %s  %s  %s" % (room.boards[x["name"]].path(), flat(x["title"]), room.boards[x["name"]].folder), flush=True)
        threading.Thread(target=watch, daemon=True).start()
        while running.is_alive():
            running.join(1)
    except KeyboardInterrupt:
        server.shutdown()
    finally:
        server.server_close()
        for f, token in [(folder, room.token)] + [(b.folder, b.token) for b in room.boards.values()]:
            try:
                if json.loads((f / ".server").read_text())["token"] == token:  # another server may have the board by now
                    (f / ".server").unlink()
            except (OSError, ValueError, KeyError):
                pass
    return 0


def from_outline(file, folder, a):
    """Makes a board from a mind map or an outline. A board that is there is left as it is."""
    own(folder)
    if (folder / "board.json").exists():
        sys.exit("nothing written: there is a board in %s" % folder)
    try:
        b = outline.board(file, a.title, a.lang or "en")
        if not a.lang and any(pages.CJK.search(n["key"] + n["text"]) for n in b["nodes"].values()):
            b = outline.board(file, a.title, "zh")
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, zipfile.BadZipFile) as e:
        sys.exit("%s cannot be read as a mind map or an outline: %s" % (file, e))
    folder.mkdir(parents=True, exist_ok=True)
    Board(folder).save(b)
    print("%d ideas, %d lines between branches\nboard written to %s" % (sum(n["kind"] in ("idea", "group") for n in b["nodes"].values()), len(b["links"]), folder))
    return 0


def show_folder(folder, a):
    """Opens a folder of pages: makes its board the first time, and serves it."""
    if not folder.is_dir():
        sys.exit("%s is not a folder" % folder)
    state = folder / pages.STATE
    if not (state / "board.json").is_file() and not load(folder / "board.json")[1]:
        own(folder)
        return serve(folder, a.port)  # a board made by build.py or from an outline, not a folder of pages
    own(state)
    if not (state / "board.json").is_file():
        state.mkdir(exist_ok=True)
        (state / ".gitignore").write_text("*\n", encoding="utf-8")
        b = pages.empty(folder, a.lang or pages.language(folder))
        problem = apply(b, {"ops": pages.changes(b, folder), "by": "agent"})
        if problem:
            sys.exit(problem)
        b["made"] = mark(state)
        taken = pages.earlier(b, folder)
        if taken:
            b["taken"] = taken
        Board(state).save(b)
        if taken:
            print("%d choices and notes taken over from .html-canvas" % taken, flush=True)
    if a.title or a.lang:
        b = Board(state).load()
        b.update({k: v for k, v in (("title", a.title), ("lang", a.lang)) if v})
        Board(state).save(b)
    return serve(state, a.port)


# ---- the agent's commands ----

def send(folder, change):
    change["by"] = "agent"
    answer = ask(folder, "/change", change)
    if answer is None:
        rev, problem = Board(folder).commit(change)
        answer = {"rev": rev, "problem": problem}
    if answer["problem"]:
        sys.exit("refused: %s" % answer["problem"])


def held(folder):
    """The boards a command is about: one, or all that stand in a folder."""
    return [folder] if (folder / "board.json").is_file() else list(standing(folder).values())


def wait(folder):
    """Returns once the person has handed over, on this board or on one of those in the folder. Outlives a restart of the server."""
    def handed():
        return [f for f in held(folder) for b in [Board(f).load()] if b.get("waiting") and not b.get("picked")]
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
    for f in handed():
        send(f, {"ops": [], "picked": True})


def read(folder, everything):
    """Prints what the person did. With several boards, under the title and the folder of each on which something happened."""
    several, some = not (folder / "board.json").is_file(), False
    for f in held(folder):
        b = Board(f).load()
        lines = []
        for e in b["log"]:
            if e["by"] != "you" or (not everything and e["rev"] <= b.get("read", 0)):
                continue
            if lines and e["say"].endswith(lines[-1]["say"]) and e["say"] != lines[-1]["say"] and e["say"].startswith(("Undo: ", "撤销：")):
                lines.pop()  # done and undone: nothing happened
            else:
                lines.append(e)
        if several and not lines and not b.get("waiting"):
            continue
        if several:
            print("%s%s\n  %s" % ("\n" if some else "", flat(b["title"]), f))
        some = True
        origin(f, b)
        print("\n".join("%s  %s%s" % (e["at"], flat(e["say"]), "  [%s]" % e["on"] if e.get("on") else "") for e in lines) or "nothing new")
        if b.get("waiting"):
            print("The person is waiting for an answer.")
        send(f, {"ops": [], "read": b["rev"]})
    if not some:
        print("nothing new")


def label(n):
    return n.get("key") or " ".join(n.get("text", "").split())[:30]


def show(folder):
    if not (folder / "board.json").is_file():
        for name, f in standing(folder).items():
            print("%s  %s\n  %s" % (name, flat(Board(f).load()["title"]), f))
        return
    b = Board(folder).load()
    origin(folder, b)
    nodes, kids = b["nodes"], {}
    for n in nodes.values():
        kids.setdefault(n["parent"], []).append(n)

    def line(n, depth):
        text = " ".join(n["text"].split())
        marks = [n.get("own"), "the person's" if n["kind"] == "idea" and n["by"] == "you" else None, "waits for the person" if n["state"] == "proposed" or n.get("next") else None, n.get("verdict"), HELD.get(n.get("holds")), "not there any more" if n.get("gone") else None, "not settled" if n.get("off") else None]
        about = ", ".join(m for m in marks if m)
        if n.get("path"):
            text = ""
            print("%s%s" % ("  " * depth, flat(n["path"])))
        print("%s%s  %s%s%s" % ("  " * depth, n["id"], flat(n["key"]), (": " if n["key"] and text else "") + (text if n["kind"] == "idea" else text[:70]), "  (%s)" % about if about else ""))
        for t in n.get("talk", []):
            print("%s  %s: %s" % ("  " * depth, "the person" if t["by"] == "you" else "agent", flat(t["text"])))
        if n.get("result"):
            print("%s  the person settled: %s" % ("  " * depth, flat(" / ".join(n["result"]["text"].splitlines()))))
        for k, q in enumerate(n.get("pins", []), 1):
            print("%s  note %d %s: %s" % ("  " * depth, k, "on the page's words %s" % json.dumps(flat(q["words"]), ensure_ascii=False) if q.get("words") else "at %d%%, %d%%" % (round(q["x"] * 100), round(q["y"] * 100)), flat(q["text"])))
            for t in q.get("talk", []):
                print("%s    %s: %s" % ("  " * depth, "the person" if t["by"] == "you" else "agent", flat(t["text"])))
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
    n = b["nodes"].get(nid) or next((x for x in b["nodes"].values() if x.get("path") == nid), None)
    if not n or n["kind"] not in kinds:
        sys.exit("no %s with the id %s; `show` lists the ids" % (" or ".join(kinds), nid))
    return n


def edit(folder, a):
    """The commands that change the board."""
    b = Board(folder).load()
    says = SAYS[b["lang"]]
    if a.cmd == "doing":
        if a.on:
            a.on = one(b, a.on, ("idea", "group", "page"))["id"]
        return send(folder, {"ops": [], "did": "doing", "doing": a.what, "on": a.on})
    if a.cmd == "seen":
        return send(folder, {"ops": [], "waiting": False, "did": "seen"})
    if a.cmd == "reply":
        n = one(b, a.id, ("idea", "page"))
        a.id = n["id"]
        if n["kind"] == "page":
            pins = n.get("pins", [])
            if a.note is None and len(pins) == 1:
                a.note = 1
            if a.note is None or not 1 <= a.note <= len(pins):
                sys.exit("--note says which note of the page is answered: it has %d" % len(pins))
            pins[a.note - 1]["talk"] = pins[a.note - 1].get("talk", []) + [{"by": "agent", "text": a.text}]
            f = {"pins": pins, "unread": True}
        else:
            f = {"talk": n["talk"] + [{"by": "agent", "text": a.text}], "unread": True}
        ops = [{"op": "set", "id": a.id, "fields": f}]
        return send(folder, {"ops": ops, "say": says["reply"] % label(n), "did": "reply", "waiting": False})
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
        f = {"kind": "idea", "parent": "" if aside else a.parent, "order": 1 if aside else last(b, a.parent), "key": a.title or "", "text": a.text or "", "by": "agent", "quotes": quotes, **({"unread": "new"} if a.cmd == "add" else {})}
        if aside:
            f["off"] = {"x": 0, "y": 62, "from": "D"}
        if a.joins:
            f["rel"] = a.joins
        if a.cmd == "propose":
            f.update(state="proposed", why=a.why, against=a.against, **({"own": a.own} if a.own else {}))
        elif not any(b["nodes"][q["src"]]["of"] == "said" for q in quotes):
            sys.exit("`add` is for what the person said: name their words in --from. An idea of your own goes through `propose`")
        return send(folder, {"ops": [{"op": "set", "id": fresh("a"), "fields": f}], "say": says[a.cmd] % name, "did": a.cmd, "waiting": False})
    n = one(b, a.id, ("idea",))
    a.id = n["id"]
    if not (a.title or a.text or quotes):
        sys.exit("give --title, --text, --from or several of them")
    after = {"key": a.title or n["key"], "text": a.text or n["text"], "why": a.why}
    if quotes:
        problem = quoted(b["nodes"], quotes, True)
        if problem:
            sys.exit("refused: %s" % problem)
        after.update(quotes=quotes, own=a.own)
    ops = [{"op": "set", "id": a.id, "fields": {"next": after, "unread": "changed"}}]
    send(folder, {"ops": ops, "say": says["revise"] % label(n), "did": "revise", "waiting": False})


def put_page(folder, a):
    b, src = Board(folder).load(), Path(a.path).resolve()
    main = src / "index.html" if src.is_dir() else src
    if not main.is_file() or main.suffix.lower() not in PAGES:
        sys.exit("%s: a page is a folder with index.html, or a file ending in %s" % (src, ", ".join(sorted(PAGES))))
    for k in a.shows + a.misses:
        one(b, k, ("idea",))
    if a.group:
        one(b, a.group, ("group",))
    if a.replaces:
        n, stamp = one(b, a.replaces, ("page",)), "%x" % time.time_ns()
        a.replaces = n["id"]
        old = [{"file": n["file"], "stamp": n.get("stamp", "0"), "date": n.get("date", "")}]
        f = {"key": a.title, "text": a.about, "file": place(src, folder / "works", a.replaces + "/" + stamp), "stamp": stamp, "date": time.strftime("%m-%d"), "versions": n.get("versions", []) + old, "verdict": None, "result": None, "unread": "changed"}
        return send(folder, {"ops": [{"op": "set", "id": a.replaces, "fields": f}], "say": SAYS[b["lang"]]["page"] % a.title, "did": "page", "waiting": False})
    nid, parent = fresh("p"), "V" if "V" in b["nodes"] else "W"
    ops = [{"op": "set", "id": nid, "fields": {"kind": "page", "parent": parent, "order": last(b, parent), "key": a.title, "text": a.about, "file": place(src, folder / "works", nid), "date": time.strftime("%m-%d"), "by": "agent", "group": a.group, "unread": "new"}}]
    ops += [{"op": "link", "id": k + "-" + nid, "link": {"a": k, "b": nid, "rel": rel, "by": "agent"}} for rel, ids in (("has", a.shows), ("lacks", a.misses)) for k in ids]
    send(folder, {"ops": ops, "say": SAYS[b["lang"]]["page"] % a.title, "did": "page", "waiting": False})


def given(file):
    """The JSON object in a file, or on stdin for -."""
    try:
        x = json.loads(sys.stdin.read() if file == "-" else Path(file).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        sys.exit("%s: %s" % (file, e))
    if not isinstance(x, dict):
        sys.exit("%s: must hold one JSON object" % file)
    return x


def put_view(folder, a):
    """Another question for the board. The ideas stay as they are; they get a value on the axes the question needs."""
    b, x = Board(folder).load(), given(a.file)
    c, views = Check({}, folder), b.get("views") or [{"id": "trace", "title": SAYS[b["lang"]]["first"]}]
    c.only(x, {"view", "axes", "at", "links", "holds"}, "view")
    axes = dict(b.get("axes", {}), **x.get("axes", {})) if isinstance(x.get("axes", {}), dict) else {}
    for name, v in axes.items():
        c.axis(name, v)
    new = next((v for v in views if v["id"] == x.get("view")), x.get("view"))
    new = new if isinstance(new, dict) else {}
    after = [new if v["id"] == new.get("id") else v for v in views]
    c.views(after if new in after else after + [new])
    ops, ideas = [], [k for k, n in b["nodes"].items() if n["kind"] in ("idea", "page")]
    for nid, at in (x.get("at") or {}).items():
        if nid not in ideas:
            c.fail("at", "names no idea on the board: %r; `show` lists the ids" % nid)
            continue
        c.at({"at": at}, "at %s" % nid)
        ops.append({"op": "set", "id": nid, "fields": {"at": dict(b["nodes"][nid].get("at", {}), **at) if isinstance(at, dict) else {}}})
    for q in x.get("links") or []:
        if not isinstance(q, dict) or q.get("from") not in ideas or q.get("to") not in ideas or q.get("joins", "so") not in JOINS:
            c.fail("links", "each is {from, to, joins} between two ideas on the board: %r" % (q,))
            continue
        ops.append({"op": "link", "id": q["from"] + "-" + q["to"], "link": {"a": q["from"], "b": q["to"], "rel": q.get("joins", "so"), "by": "agent"}})
    held = x.get("holds", {})
    for nid, value in held.items() if isinstance(held, dict) else [("", held)]:
        if nid not in ideas or value not in HOLDS:
            c.fail("holds", "is an object of ideas on the board, each with one of %s: %r" % (", ".join(HOLDS), {nid: value}))
            continue
        ops.append({"op": "set", "id": nid, "fields": {"holds": value}})
    after_ = {k: dict(b["nodes"][k]) for k in ideas if b["nodes"][k]["kind"] == "idea"}
    for op in ops:
        if op["op"] == "set" and op["id"] in after_:
            after_[op["id"]].update(op["fields"])
    known = new in views
    if not known:
        c.ways([new], {k: {"parent": None if n.get("off") else n["parent"], "at": n.get("at", {}), "holds": n.get("holds") or ("open" if n["by"] == "you" else None)} for k, n in after_.items()})
    if c.errors:
        report(c.errors, ", nothing changed")
        sys.exit(1)
    if known and not x.get("axes"):
        return send(folder, {"ops": ops, "say": SAYS[b["lang"]]["placed"] % new["title"], "did": "view", "waiting": False})
    ops += [{"op": "axes", "id": "axes", "axes": axes}, {"op": "views", "id": "views", "views": after if new in after else after + [new], "show": new["id"]}]
    send(folder, {"ops": ops, "say": SAYS[b["lang"]]["view"] % new["title"], "did": "view", "waiting": False})


def put_source(folder, a):
    b, s = Board(folder).load(), given(a.file)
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
    send(folder, {"ops": [{"op": "set", "id": nid, "fields": n}], "say": SAYS[b["lang"]]["source"] % n["key"], "did": "source"})


def export(folder, out):
    """One file with every page inside it. It keeps no changes: the person copies them out."""
    b, files = Board(folder).load(), {}
    for n in b["nodes"].values():
        if n["kind"] == "page":
            f = work(folder, n["file"])
            n.pop("versions", None)
            if n.get("gone"):
                continue
            if not f:
                sys.exit("nothing written: the page %s names a file that is not in the board's works folder: %s" % (n["id"], n["file"]))
            if f.suffix.lower() in pages.HTML + READABLE + pages.FILMS + pages.SOUNDS:
                files[n["file"]] = page_html(f, True)
            else:
                files[n["file"]] = "data:%s;base64,%s" % (TYPES[f.suffix.lower()], base64.b64encode(f.read_bytes()).decode("ascii"))
    for k in ("base", "root", "log", "folder", "made"):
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
    command("serve").add_argument("--port", type=int, help="the one it had before, unless given")
    c = command("open")
    c.add_argument("--port", type=int, help="the one it had before, unless given")
    c.add_argument("--lang", choices=LANGS)
    c.add_argument("--title")
    s.add_parser("list")
    c = s.add_parser("outline")
    c.add_argument("file")
    c.add_argument("dir")
    c.add_argument("--title")
    c.add_argument("--lang", choices=LANGS)
    command("wait")
    command("read").add_argument("--all", action="store_true")
    command("show")
    command("seen")
    command("doing", "what").add_argument("--on", metavar="ID", help="the thing it is about")
    command("stop")
    command("export", "out")
    command("source", "file")
    command("view", "file")
    command("reply", "id", "text").add_argument("--note", type=int, metavar="N", help="the number of the note on a page")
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
    c.add_argument("--replaces", metavar="ID", help="the page this is the next version of")
    a = p.parse_args(argv)
    if a.cmd == "list":
        for x in boards():
            print("%s  %s\n  %s  %s" % (x["at"], x["title"], x["url"] or "not open", x["dir"]))
        return 0
    folder = Path(a.dir).resolve()
    if a.cmd == "outline":
        return from_outline(Path(a.file).resolve(), folder, a)
    if a.cmd == "open":
        return show_folder(folder, a)
    if (folder / pages.STATE / "board.json").is_file():
        folder = folder / pages.STATE
    _, problem = load(folder / "board.json")
    row = standing(folder) if problem and folder.is_dir() else {}
    if problem and not row:
        sys.exit("no board in %s; build.py makes one" % folder)
    if row and a.cmd not in ("serve", "wait", "read", "show", "stop"):
        sys.exit("%s holds %d boards; `%s` takes the folder of one:\n%s" % (folder, len(row), a.cmd, "\n".join("  %s" % f for f in row.values())))
    if not row:
        own(folder)
    elif (folder / ".server").is_symlink() or (folder / ROW).is_symlink():
        sys.exit("%s has a link in place of a file of its own" % folder)
    if a.cmd == "serve":
        return serve(folder, a.port, bool(row))
    if a.cmd in ("wait", "read"):
        if a.cmd == "wait":
            wait(folder)
        read(folder, getattr(a, "all", False))
    elif a.cmd == "show":
        show(folder)
    elif a.cmd == "stop":
        beside = json.loads((folder / ".server").read_text()).get("with") if (folder / ".server").is_file() else None
        if beside and ask(folder, "/board"):
            sys.exit("this board is open together with others; `stop` takes their folder: %s" % beside)
        print("stopped" if ask(folder, "/stop", {}) is not None else "not running")
    elif a.cmd == "export":
        export(folder, a.out)
    elif a.cmd == "page":
        put_page(folder, a)
    elif a.cmd == "view":
        put_view(folder, a)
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
