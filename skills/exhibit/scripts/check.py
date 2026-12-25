"""Checks an exhibit: every idea on the board is tied to what it rests on, or marked as the agent's own.

An exhibit is a JSON document with `sources` (what the board rests on), `groups` of ideas and
`pages` (finished things shown in frames). The form is in ../references/model.md.

Prints the problems and exits 1, or prints a count and exits 0.
"""
import argparse
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

OWN = ("reading", "inference", "recommendation")
JOINS = ("and", "but", "so", "because")
LANGS = ("en", "zh")
HOLDS = ("yes", "no", "open")
AXIS = {"across": "what stands side by side", "down": "what stands one below the other", "each": "what gets a panel of its own"}
VIEWS = 6
ASIDE = 3
LABELS = ("said", "ideas", "work", "pages", "loose")
PAGES = (".html", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg")
NODE_ID = re.compile(r"[a-z][A-Za-z0-9_-]{0,39}\Z")
TITLE = 40
DEPTH = 16
SIDES = ("right", "left", "down", "up")
GROW = ("spine", "both") + SIDES
URL = re.compile(r"https?://\S{1,300}\Z")
SOURCE_ID = re.compile(r"[A-Za-z0-9_.-]{1,40}\Z")
WORD = re.compile(r"[A-Za-z0-9]")
FIELDS = {
    "said": {"text", "by", "date", "where"},
    "passage": {"by", "gist", "url", "title", "date", "behind", "origin", "short", "find", "copy"},
    "file": {"path", "lines", "rev", "short"},
    "record": {"how", "text", "out", "lines", "gist", "date", "short"},
    "commits": {"path", "rev", "count", "range", "short"},
}
NEEDED = {"said": ("text",), "passage": ("by", "gist", "url"), "file": ("path", "lines"), "record": ("how",), "commits": ()}
TEXT_FIELDS = ("text", "by", "date", "where", "gist", "url", "title", "behind", "origin", "short", "find", "copy", "path", "rev", "how", "out", "range")
PRIVATE = ("copy", "out", "lines", "count", "range")
FILE_LINES = 80
RECORD_CHARS = 6000
COMMITS = 300
FIND_MIN = 8
FIND_MAX = 160
REPRINT_CHARS = 60
GIT_SECONDS = 10


def loose(s):
    """Text as compared with a saved copy of a published source: case, spacing and quote style do not count."""
    s = unicodedata.normalize("NFKC", s)
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'), ("\u201d", '"'), ("\u00ad", "")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip().lower()


def span(q, text):
    """Where `q` sits in `text`, as [start, end].

    A run of whitespace in `q` matches any run in `text`. Where `q` starts or ends with an ASCII
    letter or digit, the match starts or ends a word, so "0 failures" is not found in "10 failures".
    """
    parts = q.split()
    if not parts:
        return None
    pattern = r"\s+".join(re.escape(p) for p in parts)
    if WORD.match(parts[0][0]):
        pattern = r"(?<![A-Za-z0-9])" + pattern
    if WORD.match(parts[-1][-1]):
        pattern += r"(?![A-Za-z0-9])"
    m = re.search(pattern, text)
    return [m.start(), m.end()] if m else None


def short(s, n=40):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[:n] + "…"


class Check:
    def __init__(self, doc, base, root=None):
        self.doc = doc
        self.base = Path(base)
        self.root = self.base
        self.root_given = root
        self.errors = []
        self.sources = {}
        self.unread = set()
        self.used = []
        self.names = set()
        self.axes = {}
        self.stats = {"ideas": 0, "sourced": 0, "mixed": 0, "own": 0, "proposed": 0, "pages": 0}

    def fail(self, where, what):
        self.errors.append("%s: %s" % (where, what))

    # ---- sources ----

    def read(self, where, path, folder=None):
        full = (folder or self.base) / path
        try:
            return full.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            self.fail(where, "%s is not UTF-8 text; save it as UTF-8" % path)
        except FileNotFoundError:
            self.fail(where, "cannot read %s: no file at %s" % (path, full))
        except OSError as e:
            self.fail(where, "cannot read %s at %s (%s)" % (path, full, type(e).__name__))
        return None

    def git(self, where, repo, *args, optional=False):
        """Output of a git command; `optional` is for facts a repository may lack, such as an upstream."""
        try:
            r = subprocess.run(["git", "-C", str(repo)] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=GIT_SECONDS)
        except (OSError, subprocess.TimeoutExpired) as e:
            self.fail(where, "git %s did not run in %s (%s)" % (args[0], repo, type(e).__name__))
            return None
        if r.returncode:
            if not optional:
                self.fail(where, "git %s failed in %s: %s" % (" ".join(args), repo, short(r.stderr, 120)))
            return None
        return r.stdout

    def cut(self, where, text, lines, most):
        """The lines [first, last] of `text`, 1-based and inclusive."""
        rows = text.split("\n")
        if rows[-1] == "":
            rows.pop()
        if isinstance(lines, int) and not isinstance(lines, bool):
            lines = [lines, lines]
        ok = isinstance(lines, list) and len(lines) == 2 and all(isinstance(n, int) and not isinstance(n, bool) for n in lines)
        if not ok or not 1 <= lines[0] <= lines[1] <= len(rows):
            self.fail(where, "lines must be [first, last] within the %d lines of the file" % len(rows))
            return None, None
        if lines[1] - lines[0] + 1 > most:
            self.fail(where, "cites %d lines; at most %d, so narrow the range to what the text rests on" % (lines[1] - lines[0] + 1, most))
            return None, None
        return "\n".join(rows[lines[0] - 1:lines[1]]), lines

    def source(self, s, where):
        if not isinstance(s, dict):
            return self.fail(where, "a source is an object")
        sid, kind = s.get("id"), s.get("kind")
        if not isinstance(sid, str) or not SOURCE_ID.match(sid):
            return self.fail(where, "id must be 1 to 40 letters, digits, _ . or -")
        where = "source " + sid
        if sid in self.sources or sid in self.unread:
            return self.fail(where, "id is used twice")
        before = len(self.errors)
        if kind not in FIELDS:
            self.fail(where, "kind must be one of %s" % ", ".join(FIELDS))
        else:
            extra = set(s) - FIELDS[kind] - {"id", "kind"}
            if extra:
                self.fail(where, "a %s source has no field %s" % (kind, ", ".join(sorted(extra))))
            for f in NEEDED[kind]:
                if f not in s:
                    self.fail(where, "a %s source needs %s" % (kind, f))
            for f in TEXT_FIELDS:
                if f in s and (not isinstance(s[f], str) or not s[f].strip()):
                    self.fail(where, "%s must be text" % f)
            for f in ("rev", "range", "path"):
                if isinstance(s.get(f), str) and s[f].startswith("-"):
                    self.fail(where, "%s must not start with -" % f)
        out = {k: v for k, v in s.items() if k not in PRIVATE and k != "id"}
        if len(self.errors) == before:
            getattr(self, "source_" + kind)(s, out, where)
        if len(self.errors) > before:
            # Text that cites a source the check could not load is not reported as wrong: its words were never compared.
            self.unread.add(sid)
            self.errors[-1] += "; text that cites %s was not checked" % sid
            return
        out.setdefault("origin", sid)
        self.sources[sid] = out

    def source_said(self, s, out, where):
        pass

    def source_passage(self, s, out, where):
        if not URL.match(s["url"]):
            self.fail(where, "url must start with http:// or https://")
        find = s.get("find")
        if find is not None and not FIND_MIN <= len(find) <= FIND_MAX:
            self.fail(where, "find is %d characters; from %d to %d: long enough to mark one place, short enough that the board links to the text and does not reprint it" % (len(find), FIND_MIN, FIND_MAX))
        out["checked"] = False
        if "copy" not in s:
            return
        copy = self.read(where, s["copy"])
        if copy is None:
            return
        copy = loose(copy)
        if find is not None:
            if span(loose(find), copy):
                out["checked"] = True
            else:
                self.fail(where, "find 「%s」 is not in %s; the copy must be the page's text without markup" % (short(find), s["copy"]))
        for f in ("gist", "short"):
            mine = loose(s.get(f, ""))
            for i in range(0, max(0, len(mine) - REPRINT_CHARS) + 1):
                if len(mine) >= REPRINT_CHARS and mine[i:i + REPRINT_CHARS] in copy:
                    self.fail(where, "%s repeats %d characters of the source in a row (「%s」); paraphrase it" % (f, REPRINT_CHARS, short(mine[i:i + REPRINT_CHARS])))
                    break

    def source_file(self, s, out, where):
        if "rev" in s:
            text = self.git(where, self.root, "show", "%s:./%s" % (s["rev"], s["path"].replace("\\", "/")))
        else:
            text = self.read(where, s["path"], self.root)
        if text is None:
            return
        text, lines = self.cut(where, text, s["lines"], FILE_LINES)
        if text is not None:
            out["text"], out["first"], out["last"] = text, lines[0], lines[1]

    def source_record(self, s, out, where):
        bodies = [f for f in ("text", "out", "gist") if f in s]
        if len(bodies) != 1:
            return self.fail(where, "a record has exactly one of text (the output as printed), out (a file holding it) or gist (what was observed, in the agent's words)")
        if "lines" in s and "out" not in s:
            self.fail(where, "lines goes with out")
        if "out" in s:
            text = self.read(where, s["out"])
            if text is None:
                return
            if "lines" in s:
                text, _ = self.cut(where, text, s["lines"], 10 ** 6)
                if text is None:
                    return
            out["text"] = text.rstrip("\n")
        if len(out.get("text", "")) > RECORD_CHARS:
            self.fail(where, "holds %d characters of output; at most %d, so keep the part the board rests on (out with lines)" % (len(out["text"]), RECORD_CHARS))

    def source_commits(self, s, out, where):
        repo = self.root / s.get("path", ".")
        count = s.get("count", 12)
        if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= COMMITS:
            return self.fail(where, "count must be a number from 1 to %d" % COMMITS)
        if "range" in s and ("rev" in s or "count" in s):
            return self.fail(where, "give range, or rev and count, not both")
        tip = s.get("rev", "HEAD")
        pick = [s["range"]] if "range" in s else ["-n", str(count), tip]
        log = self.git(where, repo, "log", "--format=%h%x1f%ad%x1f%s", "--date=short", *pick, "--")
        if log is None:
            return
        rows = [line.split("\x1f") for line in log.splitlines() if line]
        if not rows or len(rows) > COMMITS:
            return self.fail(where, "names %d commits; from 1 to %d" % (len(rows), COMMITS))
        out["commits"] = [{"h": r[0], "d": r[1], "s": r[2]} for r in rows]
        out.pop("path", None)
        if "range" in s:
            tip = re.split(r"\.{2,3}", s["range"])[-1] or "HEAD"
        total = self.git(where, repo, "rev-list", "--count", tip, "--")
        state = {"total": int(total)} if total and total.strip().isdigit() else {}
        if "rev" not in s and "range" not in s:
            branch = self.git(where, repo, "rev-parse", "--abbrev-ref", "HEAD")
            dirty = self.git(where, repo, "status", "--porcelain")
            if branch is None or dirty is None:
                return
            state.update(branch=branch.strip(), uncommitted=len([x for x in dirty.splitlines() if x.strip()]))
            ahead = self.git(where, repo, "rev-list", "--count", "@{upstream}..HEAD", optional=True)
            if ahead and ahead.strip().isdigit():
                state["unpushed"] = int(ahead)
        out["state"] = state

    # ---- content ----

    def cite(self, c, where):
        """A pointer at a source: {"src": id, "q": the exact words}. Returns the source's kind."""
        sid = c.get("src")
        if isinstance(sid, str) and sid in self.unread:
            return "unread"
        src = self.sources.get(sid) if isinstance(sid, str) else None
        if src is None:
            self.fail(where, "names no source: %r" % (sid,))
            return None
        if sid not in self.used:
            self.used.append(sid)
        kind, q = src["kind"], c.get("q")
        if q is not None and (not isinstance(q, str) or not q.strip()):
            self.fail(where, "q is empty: give the exact words%s" % (", or leave q out to cite all the lines of the file" if kind == "file" else ""))
            return kind
        if kind == "passage" or (kind == "record" and "text" not in src):
            if q is not None:
                self.fail(where, "%s is cited whole, without q: the board holds a paraphrase of it, not its words" % sid)
            return kind
        if q is None:
            if kind != "file":
                self.fail(where, "needs q, the exact words in %s it rests on" % sid)
            return kind
        if kind == "commits":
            for i, commit in enumerate(src["commits"]):
                if span(q, commit["s"]) or (len(q) >= 7 and (commit["h"].startswith(q) or q.startswith(commit["h"]))):
                    c["commit"] = i
                    return kind
            self.fail(where, "「%s」 matches no commit in %s: give a hash of seven characters or more, or whole words of one subject" % (short(q), sid))
            return kind
        at = span(q, src["text"])
        if at is None:
            self.fail(where, "「%s」 is not in %s: those characters, as whole words, are not in the cited part" % (short(q), sid))
        else:
            c["at"] = at
        return kind

    def basis(self, items, where, who="an idea"):
        """What an idea rests on: a list of sources and own steps. Returns (kinds of source, own steps)."""
        kinds, own = set(), set()
        if not isinstance(items, list) or not items:
            self.fail(where, 'no basis: name in from the source it rests on, such as [{"src": "id", "q": "…"}]; if it is a step of your own, say which (%s); if it is neither, cut it' % ", ".join(OWN))
            return kinds, own
        for b in items:
            if not isinstance(b, dict) or ("own" in b) == ("src" in b):
                self.fail(where, 'a basis is {"src": …} or {"own": …}, one of them in each object')
            elif "own" in b:
                if b["own"] not in OWN or len(b) > 1:
                    self.fail(where, "own must be one of %s, with nothing beside it" % ", ".join(OWN))
                else:
                    own.add(b["own"])
            else:
                if set(b) - {"src", "q"}:
                    self.fail(where, "a basis on a source has src and q only")
                kind = self.cite(b, where)
                if kind:
                    kinds.add(kind)
        if "reading" in own and not kinds:
            self.fail(where, "a reading names the source it reads, in the same from")
        return kinds, own

    def name(self, x, where):
        """The id of a group, an idea or a page, used once on the board."""
        nid = x.get("id")
        if not isinstance(nid, str) or not NODE_ID.match(nid):
            self.fail(where, "id must be 1 to 40 letters, digits, _ or -, starting with a lower-case letter")
            return None
        if nid in self.names:
            self.fail(where, "id %s is used twice" % nid)
        self.names.add(nid)
        return nid

    def text(self, x, field, where, needed=False):
        v = x.get(field)
        if v is None and not needed:
            return ""
        if not isinstance(v, str) or not v.strip():
            self.fail(where, "%s must be text" % field)
            return ""
        return v

    def only(self, x, fields, where):
        """True when `x` is an object with these fields and no others, so that a misspelt one does not pass unnoticed."""
        if not isinstance(x, dict):
            self.fail(where, "must be an object")
            return False
        extra = set(x) - fields
        if extra:
            self.fail(where, "has no field %s; it has %s" % (", ".join(sorted(extra)), ", ".join(sorted(fields))))
        return True

    def many(self, x, where):
        if x is None:
            return []
        if not isinstance(x, list):
            self.fail(where, "must be a list")
            return []
        return x

    def idea(self, x, where, depth=0):
        if not self.only(x, {"id", "title", "text", "from", "why", "against", "proposed", "joins", "ideas", "at", "side", "holds"}, where):
            return
        nid = self.name(x, where)
        title, text = self.text(x, "title", where), self.text(x, "text", where)
        where = "idea %s 「%s」" % (nid, short(title or text, 30))
        if not title and not text:
            self.fail(where, "needs a title, a text or both")
        if len(title) > TITLE:
            self.fail(where, "the title has %d characters; at most %d, since from far away the title is all that shows. Put the rest in text" % (len(title), TITLE))
        if "joins" in x and x["joins"] not in JOINS:
            self.fail(where, "joins must be one of %s" % ", ".join(JOINS))
        if "side" in x and x["side"] not in SIDES:
            self.fail(where, "side must be one of %s" % ", ".join(SIDES))
        if not isinstance(x.get("proposed", False), bool):
            self.fail(where, "proposed is true or false")
        if "holds" in x and x["holds"] not in HOLDS:
            self.fail(where, "holds is one of %s" % ", ".join(HOLDS))
        self.at(x, where)
        why, against = self.text(x, "why", where), self.text(x, "against", where)
        kinds, own = self.basis(x.get("from"), where)
        if (x.get("proposed") or "recommendation" in own) and not (why and against):
            self.fail(where, "a recommendation or a proposal gives its reasons in why and the strongest case against it in against: the person cannot rule on what they cannot see")
        kinds.discard("unread")
        self.stats["ideas"] += 1
        self.stats["proposed"] += bool(x.get("proposed"))
        self.stats["own" if not kinds else "mixed" if own else "sourced"] += 1
        below = self.many(x.get("ideas"), where + " ideas")
        if below and depth >= DEPTH:
            self.fail(where, "ideas hang at most %d deep; start a group instead" % DEPTH)
        for i, k in enumerate(below):
            self.idea(k, "%s ideas[%d]" % (where, i), depth + 1)

    def at(self, x, where):
        """Where a thing belongs on the axes: {axis: value}."""
        at = x.get("at", {})
        if not isinstance(at, dict):
            return self.fail(where, 'at is an object such as {"when": "monday"}')
        for axis, value in at.items():
            if axis not in self.axes:
                self.fail(where, "at names no axis: %r" % axis)
            elif value not in self.axes[axis]:
                self.fail(where, "%r is not on the axis %s, which has %s" % (value, axis, ", ".join(self.axes[axis])))

    def axis(self, name, x):
        where = "axis %s" % name
        self.axes[name] = []
        if not NODE_ID.match(name) or name == "group":
            self.fail(where, "the name must be 1 to 40 letters, digits, _ or -, starting with a lower-case letter, and not group, which every board has")
        if not self.only(x, {"title", "of"}, where):
            return
        self.text(x, "title", where, True)
        values = self.many(x.get("of"), where + " of")
        if len(values) < 2:
            self.fail(where, "of lists at least two values, in the order in which they stand")
        for v in values:
            if self.only(v, {"id", "title"}, where + " of"):
                self.text(v, "title", where + " of", True)
                if len(v.get("title") or "") > TITLE:
                    self.fail(where, "「%s」 has more than %d characters; it stands over a column or beside a row" % (short(v["title"], 30), TITLE))
                if not isinstance(v.get("id"), str) or not NODE_ID.match(v["id"]) or v["id"] in self.axes[name]:
                    self.fail(where, "each value has an id of its own: 1 to 40 letters, digits, _ or -, starting with a lower-case letter")
                else:
                    self.axes[name].append(v["id"])

    def views(self, views):
        """The questions the board can be asked, and what across, down and each panel stand for in the answer."""
        seen, plain = set(), 0
        if len(views) > VIEWS:
            self.fail("views", "lists %d questions; at most %d" % (len(views), VIEWS))
        for i, v in enumerate(views):
            where = "views[%d]" % i
            if not self.only(v, {"id", "title", "grow", "ways"} | set(AXIS), where):
                continue
            title = self.text(v, "title", where, True)
            if len(title) > TITLE:
                self.fail(where, "the title has %d characters; at most %d" % (len(title), TITLE))
            if not isinstance(v.get("id"), str) or not NODE_ID.match(v["id"]) or v["id"] in seen:
                self.fail(where, "each view has an id of its own: 1 to 40 letters, digits, _ or -, starting with a lower-case letter")
            seen.add(str(v.get("id")))
            used = [v[k] for k in AXIS if k in v]
            if "grow" in v and (v["grow"] not in GROW or used):
                self.fail(where, "grow is one of %s, and goes with no axis" % ", ".join(GROW))
            for a in used:
                if a != "group" and a not in self.axes:
                    self.fail(where, "names no axis: %r" % (a,))
            if len(set(map(str, used))) < len(used):
                self.fail(where, "uses one axis twice")
            if used == ["group"]:
                self.fail(where, "needs an axis beside group; a view with none of %s shows the groups with what they rest on" % ", ".join(AXIS))
            plain += not used and "grow" not in v
            if "ways" in v and self.only(v["ways"], {"aim", "aside"}, where + " ways"):
                if set(AXIS) & set(v) != {"across", "down"} or "group" in used:
                    self.fail(where, "ways needs the options in across and what matters in down, each an axis of its own, and no each")
                if not isinstance(v["ways"].get("aside", []), list) or len(v["ways"].get("aside", [])) > ASIDE:
                    self.fail(where, "aside is a list of at most %d ideas" % ASIDE)
        if plain > 1:
            self.fail("views", "has %d views without an axis; they would look the same" % plain)

    def ways(self, views, ideas):
        """What a choice drawn as ways needs from the ideas: where each thing that matters comes from, and in every cell whether the option holds there.
        `ideas` holds for each id its `parent`, `at` and `holds`."""
        for v in views:
            if self.errors or not isinstance(v, dict) or "ways" not in v:
                continue
            where, a, d = "view %s" % v["id"], v["across"], v["down"]
            if "aim" not in v["ways"]:
                self.fail(where, "ways needs aim: the id of the idea that says in one sentence what the choice has to come to")
            for k in [v["ways"]["aim"]] * ("aim" in v["ways"]) + v["ways"].get("aside", []):
                if k not in ideas:
                    self.fail(where, "ways names no idea: %r" % (k,))
            cells = {k: k for k, n in ideas.items() if a in n["at"] and d in n["at"]}
            for k in ideas:
                up = k
                while up and up not in cells:
                    up = ideas[up]["parent"] if up in ideas else None
                if up:
                    cells[k] = cells[up]
            for m in self.axes[d]:
                if not [k for k, n in ideas.items() if n["at"].get(d) == m and a not in n["at"]]:
                    self.fail(where, "nothing says where %r on the axis %s comes from: give the idea it rests on that value and none on %s" % (m, d, a))
            for o in self.axes[a]:
                if not [k for k, n in ideas.items() if n["at"].get(a) == o and d not in n["at"]]:
                    self.fail(where, "no idea stands for the option %r: give the idea of it that value on the axis %s and none on %s, so that the person can choose it" % (o, a, d))
            said = {cells[k] for k in cells if ideas[k].get("holds")}
            for k in sorted(set(cells.values()) - said):
                self.fail(where, "idea %s does not say whether %s holds there: give it, or an idea under it, holds: %s" % (k, ideas[k]["at"][a], ", ".join(HOLDS)))

    def page(self, x, where):
        if not self.only(x, {"id", "title", "about", "file", "date", "from", "shows", "misses", "group", "at", "size"}, where):
            return
        nid = self.name(x, where)
        where = "page %s" % nid
        for f in ("title", "about", "file"):
            self.text(x, f, where, True)
        self.text(x, "date", where)
        self.at(x, where)
        size = x.get("size", [1440, 812])
        if not isinstance(size, list) or len(size) != 2 or not all(isinstance(n, int) and not isinstance(n, bool) and 100 <= n <= 4096 for n in size):
            self.fail(where, "size is [width, height] in pixels, each from 100 to 4096")
        if "from" in x:
            kinds, own = self.basis(x["from"], where)
            if own or kinds - {"said", "unread"}:
                self.fail(where, "from holds the person's own words about this page and nothing else")
        if isinstance(x.get("file"), str):
            path = self.base / x["file"]
            path = path / "index.html" if path.is_dir() else path
            if not path.is_file():
                self.fail(where, "no file at %s" % path)
            elif path.suffix.lower() not in PAGES:
                self.fail(where, "a page is a folder with index.html, or a file ending in %s" % ", ".join(sorted(PAGES)))
        self.stats["pages"] += 1

    def run(self):
        doc = self.doc
        if not isinstance(doc, dict):
            self.fail("exhibit", "the file holds one object")
            return False
        self.only(doc, {"lang", "root", "title", "labels", "sources", "groups", "loose", "pages", "axes", "views", "links"}, "exhibit")
        if doc.get("lang", "en") not in LANGS:
            self.fail("lang", "must be one of %s" % ", ".join(LANGS))
        self.text(doc, "title", "exhibit", True)
        labels = doc.get("labels", {})
        if self.only(labels, set(LABELS), "labels"):
            for k in labels:
                self.text(labels, k, "labels", True)
        root = self.root_given if self.root_given is not None else doc.get("root", ".")
        if not isinstance(root, str):
            self.fail("root", "must be the path of a folder")
        else:
            self.root = self.base / root
            if not self.root.is_dir():
                self.fail("root", "%s is not a folder (looked at %s)" % (root, self.root))
        if not isinstance(doc.get("sources"), list):
            self.fail("sources", "must be a list")
        else:
            for i, s in enumerate(doc["sources"]):
                self.source(s, "sources[%d]" % i)
        axes = doc.get("axes", {})
        if not isinstance(axes, dict):
            self.fail("axes", "must be an object: each axis under its name")
        else:
            for name, x in axes.items():
                self.axis(name, x)
        self.views(self.many(doc.get("views"), "views"))
        groups = self.many(doc.get("groups"), "groups")
        if not groups:
            self.fail("groups", "is missing: a board has at least one group of ideas")
        for i, g in enumerate(groups):
            where = "groups[%d]" % i
            if self.only(g, {"id", "title", "ideas", "side"}, where):
                if "side" in g and g["side"] not in SIDES:
                    self.fail(where, "side must be one of %s" % ", ".join(SIDES))
                self.name(g, where)
                self.text(g, "title", where, True)
                for k, x in enumerate(self.many(g.get("ideas"), where + " ideas")):
                    self.idea(x, "%s ideas[%d]" % (where, k))
        for i, x in enumerate(self.many(doc.get("loose"), "loose")):
            self.idea(x, "loose[%d]" % i)
        known, ideas = set(self.names), {}

        def gather(l, parent):
            for x in l if isinstance(l, list) else []:
                if isinstance(x, dict) and isinstance(x.get("id"), str):
                    ideas[x["id"]] = {"parent": parent, "at": x["at"] if isinstance(x.get("at"), dict) else {}, "holds": x.get("holds")}
                    gather(x.get("ideas"), x["id"])
        for g in groups:
            gather(g.get("ideas") if isinstance(g, dict) else [], None)
        gather(doc.get("loose"), None)
        self.ways(self.many(doc.get("views"), "views"), ideas)
        for i, x in enumerate(self.many(doc.get("pages"), "pages")):
            self.page(x, "pages[%d]" % i)
            for f in ("shows", "misses") if isinstance(x, dict) else ():
                for k in self.many(x.get(f), "pages[%d] %s" % (i, f)):
                    if k not in known:
                        self.fail("page %s" % x.get("id"), "%s names no idea: %r" % (f, k))
            if isinstance(x, dict) and x.get("group") is not None and x["group"] not in [g.get("id") for g in self.many(doc.get("groups"), "groups") if isinstance(g, dict)]:
                self.fail("page %s" % x.get("id"), "group names no group: %r" % x["group"])
        for i, x in enumerate(self.many(doc.get("links"), "links")):
            where = "links[%d]" % i
            if self.only(x, {"from", "to", "joins"}, where):
                if x.get("joins", "so") not in JOINS:
                    self.fail(where, "joins must be one of %s" % ", ".join(JOINS))
                for f in ("from", "to"):
                    if x.get(f) not in known or x[f] in [g.get("id") for g in groups if isinstance(g, dict)]:
                        self.fail(where, "%s names no idea: %r" % (f, x.get(f)))
                if x.get("from") == x.get("to"):
                    self.fail(where, "joins an idea to itself")
        cited = [self.sources[sid] for sid in self.used]
        self.stats["sources"] = len(cited)
        self.stats["unused"] = len(self.sources) - len(cited)
        self.stats["unchecked"] = len([s for s in cited if s["kind"] == "passage" and not s["checked"]])
        self.stats["accounts"] = len([s for s in cited if s["kind"] == "record" and "text" not in s])
        return not self.errors


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig")), None
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return None, "%s: %s" % (path, e)


def summary(stats):
    return ("%(ideas)d ideas: %(sourced)d rest on a source, %(mixed)d on a source with the agent's own step, "
            "%(own)d are the agent's own; %(proposed)d wait for the person.\n"
            "%(sources)d sources cited, %(unused)d not cited and left out; %(unchecked)d passages not checked against a copy, "
            "%(accounts)d records in the agent's words. %(pages)d pages." % stats)


def report(errors, note=""):
    print("%d problem%s%s:" % (len(errors), "" if len(errors) == 1 else "s", note))
    for e in errors:
        print("  " + e)


def main(argv):
    p = argparse.ArgumentParser(description="Check an exhibit document without building a board.")
    p.add_argument("exhibit", help="the exhibit document, JSON")
    p.add_argument("--root", help="the folder that file and commits sources are read from; a relative path is taken from the document's folder (default: root in the document, else its folder)")
    a = p.parse_args(argv)
    doc, problem = load(a.exhibit)
    if problem:
        print(problem)
        return 1
    c = Check(doc, Path(a.exhibit).resolve().parent, a.root)
    if not c.run():
        report(c.errors)
        return 1
    print(summary(c.stats))
    return 0


if __name__ == "__main__":
    # Problems quote the board's own text, which a console in a legacy encoding cannot always print.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
