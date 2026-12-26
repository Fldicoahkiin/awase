"""A mind map or an outline as a board: what somebody thought already, ready to be thought further.

Reads an XMind file (.xmind), and Markdown or plain text in which what is further in hangs under what is further out.
Used by `board.py outline`. The file is only read.
"""
import json
import re
import zipfile

MOST = 2000
SIZE = 20_000_000
GROW = {"fishbone": "spine", "logic": "right", "org-chart": "down", "tree": "down", "map": "both", "timeline": "spine"}
MARK = re.compile(r"^(\s*)(?:(#{1,6})\s+|[-*+\u2022]\s+|\d+[.)]\s+)?(.*)$")


def line(text):
    return " ".join(str(text or "").split())


def xmind(path):
    """The first sheet: (title, how it grows, branches, jumps). A branch is (id, title, note, branches), a jump a pair of ids."""
    with zipfile.ZipFile(path) as z:
        entry = z.getinfo("content.json")
        if entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):  # the others unpack whole, whatever is asked for
            raise ValueError("the map is packed in a way XMind does not use")
        with z.open(entry) as f:
            data = f.read(SIZE + 1)  # what comes out counts, not the size the file gives for itself
    if len(data) > SIZE:
        raise ValueError("the map is larger than %d bytes" % SIZE)
    sheet = json.loads(data)[0]
    root = sheet["rootTopic"]

    def branch(t, depth=0):
        if depth > 100:
            raise ValueError("the map is more than 100 levels deep")
        below = t.get("children", {})
        note = t.get("notes", {}).get("plain", {}).get("content", "") if isinstance(t.get("notes"), dict) else ""
        return (t.get("id"), line(t.get("title")), line(note), [branch(x, depth + 1) for k in ("attached", "detached") for x in below.get(k, [])])
    shape = str(root.get("structureClass") or "map")
    grow = next((v for k, v in GROW.items() if k in shape), "both")
    top = branch(root)
    return top[1], grow, top[3], [(r.get("end1Id"), r.get("end2Id")) for r in sheet.get("relationships", [])]


def written(path):
    """An outline in Markdown or plain text, in the same form."""
    top, up, title, k = [], [], "", 0
    for raw in path.read_text(encoding="utf-8-sig").expandtabs(2).splitlines():
        m = MARK.match(raw)
        text = line(m.group(3))
        if not text:
            continue
        depth = len(m.group(2)) * 2 - 14 if m.group(2) else len(m.group(1))
        k += 1
        node = ("o%d" % k, text, "", [])
        while up and up[-1][0] >= depth:
            up.pop()
        (up[-1][1][3] if up else top).append(node)
        up.append((depth, node))
    if len(top) == 1 and top[0][3]:
        title, top = top[0][1], top[0][3]
    return title or path.stem, "spine" if len(top) > 2 else "right", top, []


def read(path):
    return xmind(path) if path.suffix.lower() == ".xmind" else written(path)


def blank(title, lang, base):
    """A board with nothing on it, for the person to begin."""
    nodes = {nid: {"id": nid, "kind": "column", "parent": "", "order": i, "key": "", "text": "", "by": "agent", "state": "set", "quotes": [], "why": "", "talk": [], "name": label}
             for i, (nid, label) in enumerate((("S", "said"), ("G", "ideas"), ("W", "work"), ("D", "loose")), 1)}
    return {"rev": 0, "lang": lang, "title": title, "axes": {}, "views": [{"id": "tree", "title": "\u601d\u8def" if lang == "zh" else "The thinking", "grow": "right"}], "nodes": nodes, "links": [], "log": [], "waiting": False, "base": str(base), "root": str(base)}


def board(path, title, lang):
    """The board of a map. Every idea on it is the person's own."""
    name, grow, top, jumps = read(path)
    nodes, ids, count = {}, {}, [0]

    def add(nid, kind, parent, order, **f):
        nodes[nid] = dict({"id": nid, "kind": kind, "parent": parent, "order": order, "key": "", "text": "", "by": "you", "state": "set", "quotes": [], "why": "", "talk": []}, **f)

    def hang(b, parent, order, kind="idea"):
        old, text, note, below = b
        if not text and not below:
            return
        count[0] += 1
        if count[0] > MOST:
            raise ValueError("the map has more than %d entries" % MOST)
        nid = "m%d" % count[0]
        ids[old] = nid
        if kind == "group":
            add(nid, kind, parent, order, key=text or "\u2026", color=(order - 1) % 7)
        else:
            add(nid, kind, parent, order, key=text if note else "", text=note or text or "\u2026")
        for i, x in enumerate(below, 1):
            hang(x, nid, i)
    for i, (nid, label) in enumerate((("S", "said"), ("G", "ideas"), ("W", "work"), ("D", "loose")), 1):
        add(nid, "column", "", i, name=label, by="agent")
    for i, b in enumerate(top, 1):
        hang(b, "G", i, "group")
    if not count[0]:
        raise ValueError("nothing is written in it")
    links = [{"id": ids[a] + "-" + ids[b], "a": ids[a], "b": ids[b], "rel": "so", "by": "you"} for a, b in jumps if a in ids and b in ids and a != b]
    views = [{"id": "tree", "title": "\u601d\u8def" if lang == "zh" else "The thinking", "grow": grow}]
    return {"rev": 1, "lang": lang, "title": title or name or path.stem, "axes": {}, "views": views, "nodes": nodes, "links": links, "log": [], "waiting": False, "base": str(path.parent), "root": str(path.parent)}
