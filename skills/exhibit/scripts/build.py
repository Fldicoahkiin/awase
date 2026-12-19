"""Builds an exhibit into one HTML file: checks the document, then hands the checked data to a renderer.

A renderer is one HTML file that holds the marker /*__EXHIBIT__*/null exactly once; the checked
data replaces `null` there. Renderers live in ../renderers/. A renderer may name what it draws
in <meta name="exhibit-shapes" content="…"> (block types) and <meta name="exhibit-keys"
content="…"> (the keys it reads in the content tree); a document that uses another type or
key is refused, because the renderer would leave it off the page without a word.

Prints the problems and exits 1, or writes the file and prints what it holds.
"""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from check import check, load, report, summary  # noqa: E402

RENDERERS = HERE.parent / "renderers"
MARK = "/*__EXHIBIT__*/null"
# The Claude desktop app's file pane opens a local page as a data: URL and stops showing it near 480 KB.
LIMIT = 450_000
# A page opened as a data: URL has no folder, no origin and no network of its own. This list
# catches the usual ways a renderer reaches for them; it is a reminder to its author, not a sandbox.
BANNED = ("localStorage", "sessionStorage", "indexedDB", "XMLHttpRequest", "fetch(", "<link ", 'src="http', "src='http", "@import", "url(http", 'href="#')
META = re.compile(r"<meta\b[^>]*>", re.I)
ATTR = re.compile(r"""([a-zA-Z-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
CITE_KEYS = ("src", "q", "at", "commit")


def declared(text, name):
    """The words a renderer lists in <meta name="…" content="…">, or None when it has no such tag."""
    for tag in META.findall(text):
        attrs = {m.group(1).lower(): m.group(2) if m.group(2) is not None else m.group(3) for m in ATTR.finditer(tag)}
        if attrs.get("name") == name:
            return set(attrs.get("content", "").split())
    return None


def layout(x):
    """The block types and the keys a content tree uses outside units, made items and pointers."""
    kinds, keys = set(), set()
    if isinstance(x, list):
        for v in x:
            a, b = layout(v)
            kinds |= a
            keys |= b
    elif isinstance(x, dict) and "t" not in x and not isinstance(x.get("made"), str):
        if isinstance(x.get("type"), str):
            kinds.add(x["type"])
        for k, v in x.items():
            if k not in CITE_KEYS:
                keys.add(k)
                a, b = layout(v)
                kinds |= a
                keys |= b
    return kinds, keys


def template(name):
    """Returns (text of the renderer, problems)."""
    path = Path(name) if name.endswith(".html") else RENDERERS / (name + ".html")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        known = ", ".join(sorted(p.stem for p in RENDERERS.glob("*.html")))
        return None, ["renderer %s: cannot read %s (%s). Renderers here: %s" % (name, path, type(e).__name__, known)]
    errors = []
    if text.count(MARK) != 1:
        errors.append("renderer %s: must hold %s exactly once" % (path.name, MARK))
    for b in BANNED:
        if b in text:
            errors.append("renderer %s: uses %s, which does not work in a page opened as a data: URL" % (path.name, b))
    return text, errors


def build(doc, base, renderer="page", root=None, limit=LIMIT):
    """Returns (html, data, problems). `html` is None when there are problems."""
    data, errors = check(doc, base, root)
    text, more = template(renderer)
    errors = errors + more
    if data and text:
        kinds, keys = layout(data["content"])
        for what, used, name in (("block types", kinds, "exhibit-shapes"), ("keys", keys, "exhibit-keys")):
            known = declared(text, name)
            if known is not None and used - known:
                errors.append("renderer %s does not draw the %s: %s. It draws: %s" % (renderer, what, ", ".join(sorted(used - known)), " ".join(sorted(known))))
    if errors:
        return None, data, errors
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    # Cited text may hold anything, "<!--<script" included; no "<" from the data reaches the HTML parser.
    blob = blob.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    html = text.replace(MARK, blob)
    size = len(html.encode("utf-8"))
    if size > limit:
        return None, data, ["the page is %d bytes; the limit is %d. Cite fewer lines, shrink or drop images and html items, or split the page" % (size, limit)]
    return html, data, []


def main(argv):
    p = argparse.ArgumentParser(description="Check an exhibit and build it into one HTML file.")
    p.add_argument("exhibit", help="the exhibit document, JSON")
    p.add_argument("out", help="the HTML file to write, in a folder that exists")
    p.add_argument("--renderer", default="page", help="a name in the skill's renderers folder (page, plain), or the path of an .html renderer, taken from the current folder (default: page)")
    p.add_argument("--root", help="the folder that file and commits sources are read from; a relative path is taken from the document's folder (default: root in the document, else its folder)")
    p.add_argument("--limit", type=int, default=LIMIT, help="largest output in bytes (default: %(default)s)")
    a = p.parse_args(argv)
    doc, problem = load(a.exhibit)
    if problem:
        print(problem)
        return 1
    html, data, errors = build(doc, Path(a.exhibit).resolve().parent, a.renderer, a.root, a.limit)
    if errors:
        report(errors, ", nothing written")
        return 1
    try:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(html)
    except OSError as e:
        print("cannot write %s: %s" % (a.out, e.strerror or type(e).__name__))
        return 1
    print(summary(data["stats"]))
    print("%d bytes written to %s" % (len(html.encode("utf-8")), a.out))
    return 0


if __name__ == "__main__":
    # Problems quote the page's own text, which a console in a legacy encoding cannot always print.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
