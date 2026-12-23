"""A folder of pages as a board: each file is a page, each subfolder a panel, and a page made from another stands to its right.

Used by `board.py open`. The board and the earlier versions of pages are kept in FOLDER/.exhibit; the
files themselves are only read.
"""
import base64
import csv
import hashlib
import html
import io
import json
import mimetypes
import re
import shutil
import time
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path

HTML = (".html", ".htm")
IMAGES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg")
FILMS = (".mp4", ".webm", ".mov")
SOUNDS = (".mp3", ".wav", ".m4a", ".ogg")
WRITTEN = (".md", ".markdown", ".txt", ".csv", ".tsv")
SHOWN = HTML + IMAGES + FILMS + SOUNDS + WRITTEN
PAGES = 400
HEAD = 65536
VERSIONS = 20
STATE = ".exhibit"
STEP, ROW, FOLDER = "step", "row", "folder"
CJK = re.compile("[\u3040-\u30ff\u4e00-\u9fff]")


class Head(HTMLParser):
    """The title of a page and what its <meta name="canvas-…"> tags say about it."""

    def __init__(self):
        super().__init__()
        self.meta, self.title, self.inside = {}, "", False

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        self.inside = tag == "title" and not self.title
        if tag == "meta" and a.get("name", "").lower().startswith("canvas-"):
            self.meta[a["name"].lower()[7:]] = a.get("content", "").strip()

    def handle_endtag(self, tag):
        self.inside = False

    def handle_data(self, data):
        if self.inside:
            self.title += data


def natural(path):
    return [(0, int(p), "") if p.isdigit() else (1, 0, p.lower()) for p in re.split(r"(\d+)", str(path))]


def listed(folder):
    """Every file of the folder that can be a page, in order. A subfolder with index.html is one page."""
    found = []

    def walk(d):
        items = sorted(d.iterdir(), key=lambda p: natural(p.name))
        if d != folder and (d / "index.html") in items and not (d / "index.html").is_symlink():
            found.append(d / "index.html")
            return
        for p in items:
            if p.name.startswith(".") or p.name == "node_modules" or p.is_symlink():
                continue
            if p.is_dir():
                walk(p)
            elif p.suffix.lower() in SHOWN:
                found.append(p)
    walk(folder)
    return found


def glance(folder):
    """What tells whether anything changed, without opening a file."""
    return [(str(p), stamp(p)) for p in listed(folder)]


def files(folder):
    """The pages of a folder, in order. A picture that a page of the folder uses is part of that page."""
    found, text = listed(folder), []
    for p in found:
        if p.suffix.lower() in HTML + (".md", ".markdown"):
            text.append(p.read_text(encoding="utf-8", errors="replace"))
    whole = "\n".join(text)
    used = {p for p in found if p.suffix.lower() in IMAGES + FILMS + SOUNDS and re.search(r"""["'(/=]""" + re.escape(p.name) + r"""["')\s?#]""", whole)}
    return [p for p in found if p not in used][:PAGES]


def whole(text, least, most, other):
    return int(text) if text.isdigit() and least <= int(text) <= most else other


def describe(folder, path):
    """What a file says about itself: its title, size, description and the pages it was made from."""
    rel = path.relative_to(folder).as_posix()
    name = path.parent.name if path.name == "index.html" and path.parent != folder else path.stem
    n = {"path": rel, "key": name, "text": "", "size": [1280, 800], "from": []}
    if path.suffix.lower() in HTML:
        h = Head()
        with open(path, encoding="utf-8", errors="replace") as f:
            head = f.read(HEAD)
        h.feed(re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", "", re.split(r"(?i)</head\s*>|<body\b", head)[0]))
        n["key"] = " ".join(h.title.split()) or name
        n["text"] = " ".join(h.meta.get("description", "").split())
        n["size"] = [whole(h.meta.get("width", ""), 100, 4096, 1280), whole(h.meta.get("height", ""), 100, 4096, 800)]
        n["from"] = [p.strip() for p in re.split("[,，]", h.meta.get("parent", "")) if p.strip()]
    elif path.suffix.lower() in WRITTEN:
        n["size"] = [860, 1000]
        first = re.search(r"(?m)^#\s+(.+)$", path.read_text(encoding="utf-8", errors="replace")[:4000]) if path.suffix.lower() in (".md", ".markdown") else None
        n["key"] = first.group(1).strip() if first else name
    elif path.suffix.lower() in IMAGES:
        n["size"] = picture(path) or n["size"]
    elif path.suffix.lower() in SOUNDS:
        n["size"] = [640, 160]
    return n


def picture(path):
    """Width and height of a PNG, GIF, JPEG or WebP file, held to what a page may have; None when they cannot be read."""
    with open(path, "rb") as f:
        d = f.read(262144)
    w = h = 0
    if d[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = int.from_bytes(d[16:20], "big"), int.from_bytes(d[20:24], "big")
    elif d[:3] == b"GIF":
        w, h = int.from_bytes(d[6:8], "little"), int.from_bytes(d[8:10], "little")
    elif d[:4] == b"RIFF" and d[12:16] == b"VP8X":
        w, h = 1 + int.from_bytes(d[24:27], "little"), 1 + int.from_bytes(d[27:30], "little")
    elif d[:4] == b"RIFF" and d[12:16] == b"VP8 ":
        w, h = int.from_bytes(d[26:28], "little") & 0x3FFF, int.from_bytes(d[28:30], "little") & 0x3FFF
    elif d[:4] == b"RIFF" and d[12:16] == b"VP8L":
        b = int.from_bytes(d[21:25], "little")
        w, h = 1 + (b & 0x3FFF), 1 + (b >> 14 & 0x3FFF)
    elif d[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(d) and d[i] == 0xFF:
            if 0xC0 <= d[i + 1] <= 0xCF and d[i + 1] not in (0xC4, 0xC8, 0xCC):
                w, h = int.from_bytes(d[i + 7:i + 9], "big"), int.from_bytes(d[i + 5:i + 7], "big")
                break
            i += 2 + int.from_bytes(d[i + 2:i + 4], "big")
    if not w or not h:
        return None
    k = min(1, 4096 / max(w, h))
    return [max(100, round(w * k)), max(100, round(h * k))]


def ident(rel):
    return "f" + hashlib.sha1(rel.encode("utf-8")).hexdigest()[:12]


def places(pages):
    """Where each page stands: a panel for its folder, a row for the pages made from one another, a step for how far along it is."""
    by, at = {p["path"]: p for p in pages}, {}
    for p in pages:
        here = p["path"].rpartition("/")[0]
        p["from"] = [q for q in (f if f in by else (here + "/" + f if here else f) for f in p["from"]) if q in by and q != p["path"]]
    folders = {p["path"]: p["path"].rpartition("/")[0] for p in pages}

    def step(path, seen=()):
        near = [q for q in by[path]["from"] if folders[q] == folders[path] and q not in seen]
        return 1 + max(step(q, seen + (path,)) for q in near) if near else 0

    def root(path, seen=()):
        near = [q for q in by[path]["from"] if folders[q] == folders[path] and q not in seen]
        return root(near[0], seen + (path,)) if near else path
    chained = {root(p["path"]) for p in pages if step(p["path"])}
    rows, axes = [], {FOLDER: [], ROW: [], STEP: []}
    for p in pages:
        f, r, s = folders[p["path"]], root(p["path"]), step(p["path"])
        row = ident(r) if r in chained else "all-" + ident(f)
        at[p["path"]] = {FOLDER: ident(f), ROW: row, STEP: "s%d" % s}
        if ident(f) not in [x["id"] for x in axes[FOLDER]]:
            axes[FOLDER].append({"id": ident(f), "title": f})
        if row not in rows:
            rows.append(row)
    axes[ROW] = [{"id": r, "title": ""} for r in rows]
    axes[STEP] = [{"id": "s%d" % i, "title": ""} for i in range(1 + max([int(a[STEP][1:]) for a in at.values()] or [0]))]
    if len(axes[FOLDER]) == 1:
        axes[FOLDER][0]["title"] = ""
    return at, {k: {"title": k, "of": v} for k, v in axes.items()}


def stamp(path):
    s = path.stat()
    return "%x-%x" % (s.st_mtime_ns // 1000000, s.st_size)


def shelf(folder, nid):
    """Where the earlier versions of a page are kept. A link in its place is refused: what is written there would land somewhere else."""
    d = folder / STATE / "versions" / nid
    for p in (folder / STATE, d.parent, d):
        if p.is_symlink():
            raise ValueError("%s is a link; the board keeps its own files there" % p)
        p.mkdir(exist_ok=True)
    return d


def changes(b, folder):
    """The operations that bring board `b` in line with its folder. An empty list when nothing changed."""
    ops, nodes = [], b["nodes"]
    found = files(folder)
    stamps = {ident(p.relative_to(folder).as_posix()): stamp(p) for p in found}
    if stamps == {k: n.get("stamp") for k, n in nodes.items() if n["kind"] == "page" and n.get("path") and not n.get("gone")}:
        return []
    pages = [describe(folder, p) for p in found]
    at, axes = places(pages)
    for nid, n in nodes.items():  # a page whose file is gone keeps its place while something is said about it
        if n["kind"] == "page" and n.get("path") and nid not in stamps and (n.get("verdict") or n.get("pins") or n.get("result")):
            for k, v in n["at"].items():
                if v not in [x["id"] for x in axes[k]["of"]]:
                    axes[k]["of"].append({"id": v, "title": n["path"].rpartition("/")[0] if k == FOLDER else ""})
    if axes != b["axes"]:
        ops.append({"op": "axes", "id": "axes", "axes": axes})
    links = {}
    for i, (p, src) in enumerate(zip(pages, found)):
        nid = ident(p["path"])
        old, new = nodes.get(nid), {"key": p["key"], "text": p["text"], "size": p["size"], "at": at[p["path"]], "stamp": stamps[nid], "order": i + 1}
        if old is None:
            new.update(kind="page", parent="V", by="agent", file="files/" + p["path"], path=p["path"])
        elif old.get("gone"):
            new["gone"] = None
        if old and old.get("stamp") != stamps[nid] and old.get("stamp"):
            was = shelf(folder, nid) / (old["stamp"] + src.suffix.lower())
            if was.is_file():
                new["versions"] = (old.get("versions", []) + [{"file": "versions/%s/%s" % (nid, was.name), "stamp": old["stamp"], "date": old.get("date", "")}])[-VERSIONS:]
        if not old or old.get("stamp") != stamps[nid]:
            new["date"] = time.strftime("%m-%d %H:%M", time.localtime(src.stat().st_mtime))
            now = shelf(folder, nid) / (stamps[nid] + src.suffix.lower())
            if not now.exists() and not now.is_symlink():
                shutil.copyfile(src, now, follow_symlinks=False)
            known = {v["file"].rpartition("/")[2] for v in new.get("versions", (old or {}).get("versions", []))} | {now.name}
            for f in now.parent.iterdir():
                if f.name not in known and not f.is_symlink() and re.fullmatch(r"[0-9a-f]+-[0-9a-f]+\.\w+", f.name):
                    f.unlink()
        fields = {k: v for k, v in new.items() if not old or old.get(k) != v}
        if fields:
            ops.append({"op": "set", "id": nid, "fields": fields})
        for q in p["from"]:
            links[ident(q) + "-" + nid] = (ident(q), nid)
    for nid, n in nodes.items():
        if n["kind"] == "page" and n.get("path") and nid not in stamps and not n.get("gone"):
            kept = n.get("verdict") or n.get("pins") or n.get("result")
            ops.append({"op": "set", "id": nid, "fields": {"gone": True}} if kept else {"op": "del", "id": nid})
    here = {x["id"] for x in b["links"]}
    ops += [{"op": "link", "id": k, "link": {"a": a, "b": c, "rel": "next", "by": "agent"}} for k, (a, c) in links.items() if k not in here]
    ops += [{"op": "unlink", "id": x["id"]} for x in b["links"] if x["rel"] == "next" and x["id"] not in links]
    return ops


def empty(folder, lang):
    """A board for a folder, before its pages are on it."""
    nodes = {"V": {"id": "V", "kind": "column", "parent": "", "order": 1, "key": "", "text": "", "by": "agent", "state": "set", "quotes": [], "why": "", "talk": [], "name": "pages"}}
    return {"rev": 1, "lang": lang, "title": folder.name, "folder": str(folder), "axes": {}, "views": [{"id": "pages", "title": "", "across": STEP, "down": ROW, "each": FOLDER}],
            "nodes": nodes, "links": [], "log": [], "waiting": False, "base": str(folder), "root": str(folder)}


def language(folder):
    return "zh" if any(CJK.search(p.relative_to(folder).as_posix() + describe(folder, p)["key"]) for p in files(folder)) else "en"


def earlier(b, folder):
    """Takes over the choices and notes that HTML Canvas kept for this folder. Its file is only read."""
    try:
        frames = json.loads((folder / ".html-canvas" / "state.json").read_text(encoding="utf-8"))["frames"]
    except (OSError, ValueError, KeyError):
        return 0
    taken = 0
    for rel, f in frames.items():
        n = b["nodes"].get(ident(rel))
        if not n or not isinstance(f, dict):
            continue
        if f.get("status") in ("adopt", "reject", "keep"):
            n["verdict"] = f["status"]
            taken += 1
        notes = [{"x": q["x"], "y": q["y"], "text": q["text"]} for q in f.get("notes", []) if isinstance(q, dict) and {"x", "y", "text"} <= set(q)]
        if notes:
            n["pins"] = notes
            taken += len(notes)
    return taken


# ---- files that are not pages yet ----

STYLE = """<style>:root{color-scheme:light dark}body{margin:0 auto;max-width:720px;padding:44px 40px 90px;font:16px/1.75 'Geist','PingFang SC','Noto Sans SC',system-ui,sans-serif;color:light-dark(#17191C,#ECEEF1);background:light-dark(#fff,#1B1E23)}
h1,h2,h3,h4{line-height:1.35;margin:1.7em 0 .5em}h1{font-size:28px;margin-top:0}h2{font-size:21px}h3{font-size:17px}p,ul,ol,pre,table,blockquote{margin:0 0 1em}li{margin:.25em 0}
pre,code{font:13.5px/1.6 ui-monospace,Menlo,Consolas,monospace}pre{background:light-dark(#F3F1EC,#262A31);padding:14px 16px;border-radius:8px;overflow:auto}code{background:light-dark(#F3F1EC,#262A31);border-radius:4px;padding:1px 5px}pre code{padding:0;background:none}
table{border-collapse:collapse;font-size:14.5px;display:block;overflow:auto}th,td{border-bottom:1px solid light-dark(#E0DED8,#2F343B);padding:7px 14px 7px 0;text-align:left;vertical-align:top}blockquote{border-left:3px solid light-dark(#B7B4AC,#59616C);padding-left:16px;margin-left:0}
img,video{max-width:100%}a{color:inherit}hr{border:0;border-top:1px solid light-dark(#E0DED8,#2F343B)}video,audio{width:100%;display:block}.film{padding:0;max-width:none;background:#000;height:100vh;display:grid;place-items:center}.film video{height:100vh}.plain{white-space:pre-wrap;font:14px/1.65 ui-monospace,Menlo,Consolas,monospace}</style>"""


def inline(t):
    """The marks inside a line of Markdown."""
    kept = []

    def keep(s):
        kept.append(s)
        return "\x00%d\x00" % (len(kept) - 1)
    t = re.sub(r"`([^`]+)`", lambda m: keep("<code>%s</code>" % html.escape(m.group(1))), t)
    t = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)[^)]*\)", lambda m: keep('<img alt="%s" src="%s">' % (html.escape(m.group(1)), html.escape(m.group(2)))), t)
    t = re.sub(r"\[([^\]\x00]+)\]\((https?://[^)\s\x00]+|mailto:[^)\s\x00]+|[\w./#-]+)(?=[\s)])[^)]*\)", lambda m: keep('<a href="%s" target="_blank" rel="noopener">' % html.escape(m.group(2))) + m.group(1) + keep("</a>"), t)
    t = html.escape(t, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"<i>\1</i>", t)
    return re.sub("\x00(\\d+)\x00", lambda m: kept[int(m.group(1))], t)


def table(rows):
    cells = ["".join("<%s>%s</%s>" % (tag, c, tag) for c in r) for r, tag in zip(rows, ["th"] + ["td"] * len(rows))]
    return "<table><tr>%s</tr></table>" % "</tr><tr>".join(cells)


def markdown(text):
    out, lines, i = [], text.replace("\r\n", "\n").replace("\x00", "").split("\n"), 0
    item = re.compile(r"(\s*)([-*+]|\d+[.)])\s+(.*)")
    while i < len(lines):
        s = lines[i]
        if re.match(r"\s*(```|~~~)", s):
            end, body = s.strip()[:3], []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(end):
                body.append(lines[i])
                i += 1
            out.append("<pre><code>%s</code></pre>" % html.escape("\n".join(body)))
        elif re.match(r"#{1,6}\s", s):
            n = len(s) - len(s.lstrip("#"))
            out.append("<h%d>%s</h%d>" % (n, inline(s[n:].strip().rstrip("#").strip()), n))
        elif re.match(r"\s*([-*_])(\s*\1){2,}\s*$", s):
            out.append("<hr>")
        elif s.lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append([inline(c.strip()) for c in re.split(r"(?<!\\)\|", lines[i].strip().strip("|"))])
                i += 1
            out.append(table([rows[0]] + rows[2:]))
            continue
        elif s.lstrip().startswith(">"):
            body = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                body.append(lines[i].lstrip()[1:].lstrip(" "))
                i += 1
            out.append("<blockquote>%s</blockquote>" % markdown("\n".join(body)))
            continue
        elif item.match(s):
            open_, depth = [], []
            while i < len(lines) and (item.match(lines[i]) or lines[i].startswith("  ") and lines[i].strip()):
                m = item.match(lines[i])
                if not m:
                    out.append(" " + inline(lines[i].strip()))
                    i += 1
                    continue
                d, tag = len(m.group(1)), "ol" if m.group(2)[0].isdigit() else "ul"
                while depth and d < depth[-1]:
                    out.append("</li></%s>" % open_.pop())
                    depth.pop()
                if not depth or d > depth[-1]:
                    out.append("<%s>" % tag)
                    open_.append(tag)
                    depth.append(d)
                else:
                    out.append("</li>")
                out.append("<li>" + inline(m.group(3)))
                i += 1
            out += ["</li></%s>" % t for t in reversed(open_)]
            continue
        elif s.strip():
            body = []
            while i < len(lines) and lines[i].strip() and not re.match(r"\s*(#{1,6}\s|```|~~~|>|\|)", lines[i]) and not item.match(lines[i]):
                body.append(lines[i].strip())
                i += 1
            if not body:
                body = [s.strip()]
                i += 1
            out.append("<p>%s</p>" % inline("\n".join(body)))
            continue
        i += 1
    return "\n".join(out)


def beside(path, name):
    """Whether `name` is a picture in the folder of `path` or below it."""
    f = path.parent / name
    return f.suffix.lower() in IMAGES and f.is_file() and not f.is_symlink() and path.parent.resolve() in f.resolve().parents


def written(path, whole=False):
    """A file that is not HTML, as a page. `whole` puts the film, sound or pictures inside, for a page that has no files beside it."""
    def inside(name):
        f = path.parent / name
        return "data:%s;base64,%s" % (mimetypes.guess_type(f.name)[0] or "application/octet-stream", base64.b64encode(f.read_bytes()).decode("ascii"))
    kind = path.suffix.lower()
    if kind in FILMS + SOUNDS:
        tag = "video" if kind in FILMS else "audio"
        body, cls = '<%s controls src="%s"></%s>' % (tag, inside(path.name) if whole else html.escape(urllib.parse.quote(path.name)) + "?raw", tag), ' class="film"' if tag == "video" else ""
    else:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        cls = ""
        if kind in (".csv", ".tsv"):
            rows = list(csv.reader(io.StringIO(text), delimiter="\t" if kind == ".tsv" else ","))[:2000]
            body = table([[html.escape(c) for c in r] for r in rows]) if rows else ""
        elif kind == ".txt":
            body = '<div class="plain">%s</div>' % html.escape(text)
        else:
            body = markdown(text)
            if whole:
                body = re.sub(r'(<img alt="[^"]*" src=")([^":?#]+)"', lambda m: m.group(1) + (inside(m.group(2)) if beside(path, m.group(2)) else m.group(2)) + '"', body)
    return '<!doctype html><meta charset="utf-8"><title>%s</title>%s<body%s>%s' % (html.escape(path.stem), STYLE, cls, body)
