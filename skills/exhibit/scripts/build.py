"""Builds an exhibit into a board: checks the document, then writes a folder that board.py serves.

  python3 build.py exhibit.json DIR

DIR gets board.json and works/ (a copy of each page). A board the person has already worked on is
not overwritten; change that one with board.py. Prints the problems and exits 1, or prints what
the board holds.
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from check import Check, load, report, short, summary  # noqa: E402

PROSE = (".md", ".markdown", ".mdx", ".txt", ".rst", ".adoc", ".org")  # files whose lines are paragraphs


def card(sid, s):
    """A source as it stands on the board: a heading, a line about where it comes from, and its text."""
    kind, n = s["kind"], {"id": "src-" + sid, "kind": "source", "of": s["kind"], "text": s.get("text", s.get("gist", ""))}
    if kind == "said":
        date = s.get("date", "")
        n.update(key=date[5:] if re.fullmatch(r"\d{4}-\d\d-\d\d( \d\d:\d\d)?", date) else date or s.get("where", ""), about=s.get("where", "") if date else "")
    elif kind == "file":
        lines = "%d" % s["first"] if s["first"] == s["last"] else "%d–%d" % (s["first"], s["last"])
        place = "%s:%s%s" % (s["path"], lines, " @ " + s["rev"] if "rev" in s else "")
        n.update(key=s.get("short", place), about=place if "short" in s else "", prose=Path(s["path"]).suffix.lower() in PROSE)
    elif kind == "record":
        n.update(key=s.get("short", short(s["how"], 60)), about=s["how"] if "short" in s else "", account="text" not in s)
    elif kind == "commits":
        n.update(key=s.get("short", "git log"), about="", text="\n".join("%s  %s  %s" % (c["h"], c["d"], c["s"]) for c in s["commits"]))
    else:
        n.update(key=s.get("title", s["by"]), about=", ".join(s[f] for f in ("by", "date", "behind") if f in s), url=s["url"], find=s.get("find", ""), checked=s["checked"])
    return n


def quote(b, sources):
    """One basis as the board holds it: the card, and for quoted words the words and where they sit."""
    s, q = sources[b["src"]], {"src": "src-" + b["src"]}
    if "at" in b:
        q.update(at=b["at"], words=s["text"][b["at"][0]:b["at"][1]])
    elif "commit" in b:
        rows = ["%s  %s  %s" % (c["h"], c["d"], c["s"]) for c in s["commits"]]
        start = sum(len(r) + 1 for r in rows[:b["commit"]])
        q.update(at=[start, start + len(rows[b["commit"]])], words=rows[b["commit"]])
    return q


def board(doc, c):
    """The board of a checked document."""
    nodes, links, order, rank = {}, [], {}, {}

    def add(nid, kind, parent, **f):
        order[parent] = order.get(parent, 0) + 1
        nodes[nid] = dict({"id": nid, "kind": kind, "parent": parent, "order": order[parent], "key": "", "text": "", "by": "agent", "state": "set", "quotes": [], "why": "", "talk": []}, **f)

    def idea(x, parent, **f):
        own = [b["own"] for b in x["from"] if "own" in b]
        quotes = [quote(b, c.sources) for b in x["from"] if "src" in b]
        for q in quotes:
            rank.setdefault(q["src"], len(rank))
        if own:
            f["own"] = own[0]
        if "joins" in x:
            f["rel"] = x["joins"]
        f.update({k: x[k] for k in ("at", "side", "holds") if k in x})
        add(x["id"], "idea", parent, key=x.get("title", ""), text=x.get("text", ""), why=x.get("why", ""), against=x.get("against", ""), quotes=quotes, state="proposed" if x.get("proposed") else "set", **f)
        for k in x.get("ideas", []):
            idea(k, x["id"])

    labels, work = doc.get("labels", {}), any(c.sources[s]["kind"] != "said" for s in c.used)
    pages = "V" if work else "W"
    for nid, name in (("S", "said"), ("G", "ideas"), ("W", "work" if work else "pages")) + ((("V", "pages"),) if work and doc.get("pages") else ()) + (("D", "loose"),):
        add(nid, "column", "", key=labels.get(name, ""), name=name)
    for i, g in enumerate(doc["groups"]):
        add(g["id"], "group", "G", key=g["title"], color=i % 7, **({"side": g["side"]} if "side" in g else {}))
        for x in g.get("ideas", []):
            idea(x, g["id"])
    for i, x in enumerate(doc.get("loose", [])):
        idea(x, "", off={"x": 0, "y": 62 + 120 * i, "from": "D"})
    for sid in sorted((s for s in c.used if "src-" + s in rank), key=lambda s: rank["src-" + s]):
        n = card(sid, c.sources[sid])
        add(n.pop("id"), n.pop("kind"), "S" if n["of"] == "said" else "W", by="you" if n["of"] == "said" else "source", **n)
    for x in doc.get("pages", []):
        words = [dict(quote(b, c.sources), text=c.sources[b["src"]]["text"], date=c.sources[b["src"]].get("date", "")) for b in x.get("from", [])]
        add(x["id"], "page", pages, key=x["title"], text=x["about"], date=x.get("date", ""), file=x["file"], said=words, group=x.get("group"), **{k: x[k] for k in ("at", "size") if k in x})
        for rel, field in (("has", "shows"), ("lacks", "misses")):
            for k in x.get(field, []):
                links.append({"id": k + "-" + x["id"], "a": k, "b": x["id"], "rel": rel, "by": "agent"})
    for x in doc.get("links", []):
        links.append({"id": x["from"] + "-" + x["to"], "a": x["from"], "b": x["to"], "rel": x.get("joins", "so"), "by": "agent"})
    return {"rev": 1, "lang": doc.get("lang", "en"), "title": doc["title"], "axes": doc.get("axes", {}), "views": doc.get("views", []), "nodes": nodes, "links": links, "log": [], "waiting": False}


def place(src, works, nid):
    """Copies a page beside the board. Returns its path from the board's folder."""
    to = works / nid
    to.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, to, dirs_exist_ok=True)
        return "works/%s/index.html" % nid
    shutil.copy(src, to / src.name)
    return "works/%s/%s" % (nid, src.name)


def main(argv):
    p = argparse.ArgumentParser(description="Check an exhibit and build it into a board.")
    p.add_argument("exhibit", help="the exhibit document, JSON")
    p.add_argument("out", help="the board's folder; made when it does not exist")
    p.add_argument("--root", help="the folder that file and commits sources are read from; a relative path is taken from the document's folder (default: root in the document, else its folder)")
    a = p.parse_args(argv)
    doc, problem = load(a.exhibit)
    if problem:
        print(problem)
        return 1
    base, out = Path(a.exhibit).resolve().parent, Path(a.out).resolve()
    c = Check(doc, base, a.root)
    if not c.run():
        report(c.errors, ", nothing written")
        return 1
    old, _ = load(out / "board.json") if (out / "board.json").exists() else (None, None)
    if old and any(e.get("by") == "you" for e in old.get("log", [])):
        print("nothing written: the person has worked on the board in %s. Change it with board.py, or build into another folder" % out)
        return 1
    b = board(doc, c)
    b["base"], b["root"] = str(base), str(c.root.resolve())
    try:
        out.mkdir(parents=True, exist_ok=True)
        for x in doc.get("pages", []):
            n = b["nodes"][x["id"]]
            n["file"] = place(base / x["file"], out / "works", x["id"])
        with open(out / "board.json", "w", encoding="utf-8", newline="\n") as f:
            json.dump(b, f, ensure_ascii=False, indent=1)
    except OSError as e:
        print("cannot write to %s: %s" % (out, e.strerror or type(e).__name__))
        return 1
    print(summary(c.stats))
    print("board written to %s" % out)
    return 0


if __name__ == "__main__":
    # Problems quote the board's own text, which a console in a legacy encoding cannot always print.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
