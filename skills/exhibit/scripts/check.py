"""Checks an exhibit: every text on the page is tied to what it rests on, or marked as the agent's own.

An exhibit is a JSON document with `sources` (what the page rests on) and `content` (a tree
whose texts are units). The check knows sources and units and nothing about layout, so a
renderer can lay the tree out any way it likes. The data model is in ../references/model.md.

Prints the problems and exits 1, or prints a count and exits 0.
"""
import argparse
import base64
import datetime
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

OWN = ("reading", "inference", "recommendation", "connective")
MADE = ("text", "code", "diff", "html", "image")
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif", ".svg": "image/svg+xml"}
TOKEN = re.compile(r"[A-Za-z0-9_.:/#@+-]{1,64}\Z")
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


def connects(u):
    """True for a unit that only joins or labels."""
    basis = u.get("from") if isinstance(u, dict) else None
    return isinstance(basis, list) and any(isinstance(b, dict) and b.get("own") == "connective" for b in basis)


def reasons(why):
    """True when `why` holds at least one unit that says something."""
    return isinstance(why, list) and any(isinstance(u, dict) and not connects(u) for u in why)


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
        self.stats = {"units": 0, "sourced": 0, "mixed": 0, "own": 0, "connective": 0, "made": 0}
        for name in list(FIELDS) + list(OWN[:3]):
            self.stats[name] = 0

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
            self.fail(where, "find is %d characters; from %d to %d: long enough to mark one place, short enough that the page links to the text and does not reprint it" % (len(find), FIND_MIN, FIND_MAX))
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
            self.fail(where, "holds %d characters of output; at most %d, so keep the part the page rests on (out with lines)" % (len(out["text"]), RECORD_CHARS))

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

    def cite(self, c, where, in_unit):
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
                self.fail(where, "%s is cited whole, without q: the page holds a paraphrase of it, not its words" % sid)
            return kind
        if q is None:
            if in_unit and kind != "file":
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

    def unit(self, u, where, reasoned=False):
        """One stretch of the page's text with what it rests on. `reasoned`: the object holding it carries reasons in `why`."""
        text = u.get("t")
        if not isinstance(text, str) or not text.strip():
            return self.fail(where, "a unit needs text in t")
        where = "%s 「%s」" % (where, short(text, 30))
        extra = set(u) - {"t", "from", "why"}
        if extra:
            self.fail(where, "a unit has t, from and why, not %s" % ", ".join(sorted(extra)))
        basis = u.get("from")
        if "from" in u and not isinstance(basis, list):
            return self.fail(where, 'from is a list of bases, such as [{"src": "id", "q": "…"}]')
        if not basis:
            return self.fail(where, "no basis: name in from the source this text rests on; if it is a step of your own, say which (reading, inference, recommendation); if it is neither, cut it")
        self.stats["units"] += 1
        kinds, own = set(), set()
        for b in basis:
            if not isinstance(b, dict) or ("own" not in b and "src" not in b):
                self.fail(where, 'a basis is {"src": …} or {"own": …}')
            elif "own" in b and "src" in b:
                self.fail(where, "a basis has src or own, not both: put the source and the own mark in two objects of from")
            elif "own" in b:
                if b["own"] not in OWN or len(b) > 1:
                    self.fail(where, "own must be one of %s, with nothing beside it" % ", ".join(OWN))
                else:
                    own.add(b["own"])
            else:
                if set(b) - {"src", "q"}:
                    self.fail(where, "a basis on a source has src and q only")
                kind = self.cite(b, where, True)
                if kind:
                    kinds.add(kind)
        why = u.get("why")
        if "why" in u:
            if not isinstance(why, list) or not why:
                self.fail(where, "why is a list of units")
            else:
                self.walk(why, where + " why")
        if "connective" in own and (len(own) > 1 or kinds):
            self.fail(where, "connective text states nothing to check, so it has no other basis: text that rests on a source or takes a step is not connective. Drop the connective mark")
        if "reading" in own and not kinds:
            self.fail(where, "a reading names the source it reads, in the same from")
        if "recommendation" in own and not kinds and not reasons(why) and not reasoned:
            self.fail(where, "a recommendation shows its reasons: a source in from, or why holding at least one unit that is not connective (its own why, or the why of the block it is in)")
        kinds.discard("unread")
        for k in kinds:
            self.stats[k] += 1
        for k in own - {"connective"}:
            self.stats[k] += 1
        self.stats["connective" if "connective" in own else "own" if not kinds else "mixed" if own else "sourced"] += 1

    def made(self, m, where):
        """The thing made, shown as itself: a draft, code, a diff, a sketch, an image."""
        self.stats["made"] += 1
        if m.get("made") not in MADE:
            return self.fail(where, "made must be one of %s" % ", ".join(MADE))
        extra = set(m) - {"made", "body", "file", "lang", "height"}
        if extra:
            self.fail(where, "a made item has made, body or file, lang and height, not %s" % ", ".join(sorted(extra)))
        if ("body" in m) == ("file" in m):
            return self.fail(where, "a made item has body or file, one of them")
        if "lang" in m and not (isinstance(m["lang"], str) and TOKEN.match(m["lang"])):
            self.fail(where, "lang must be a short name")
        if "height" in m and not (isinstance(m["height"], int) and 40 <= m["height"] <= 2000):
            self.fail(where, "height must be a number of pixels from 40 to 2000")
        if "body" in m:
            if not isinstance(m["body"], str) or not m["body"].strip():
                self.fail(where, "body must be text")
            elif m["made"] == "image" and not m["body"].startswith("data:image/"):
                self.fail(where, "an image body is a data:image/ URL; or name the image in file")
            return
        name = m.pop("file")
        if not isinstance(name, str):
            return self.fail(where, "file must be a path")
        if m["made"] != "image":
            body = self.read(where, name)
            if body is not None:
                m["body"] = body
            return
        kind = IMAGE_TYPES.get(Path(name).suffix.lower())
        if not kind:
            return self.fail(where, "an image file ends in %s" % ", ".join(sorted(IMAGE_TYPES)))
        try:
            m["body"] = "data:%s;base64,%s" % (kind, base64.b64encode((self.base / name).read_bytes()).decode("ascii"))
        except OSError as e:
            self.fail(where, "cannot read %s at %s (%s)" % (name, self.base / name, type(e).__name__))

    def walk(self, x, where, reasoned=False):
        if isinstance(x, list):
            for i, v in enumerate(x):
                self.walk(v, "%s[%d]" % (where, i), reasoned)
        elif isinstance(x, dict):
            if "t" in x or "from" in x:
                self.unit(x, where, reasoned)
            elif isinstance(x.get("made"), str):
                self.made(x, where)
            else:
                rest = x
                if "src" in x:
                    self.cite(x, where, False)
                    rest = {k: v for k, v in x.items() if k not in ("src", "q", "at", "commit")}
                has_reasons = reasons(x.get("why"))
                for k, v in rest.items():
                    self.walk(v, "%s.%s" % (where, k) if where else k, has_reasons and k != "why")
        elif isinstance(x, str):
            if not TOKEN.match(x) and not URL.match(x):
                self.fail(where, 'text outside a unit: 「%s」. Text the page shows is a unit, {"t": "…", "from": […]}; any other string is a short name with no spaces' % short(x))

    def run(self):
        doc = self.doc
        if not isinstance(doc, dict):
            self.fail("exhibit", "the file holds one object")
            return None
        extra = set(doc) - {"lang", "root", "sources", "content"}
        if extra:
            self.fail("exhibit", "has lang, root, sources and content, not %s" % ", ".join(sorted(extra)))
        lang = doc.get("lang", "en")
        if not isinstance(lang, str) or not TOKEN.match(lang):
            self.fail("lang", "must be a language tag such as en or zh")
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
        if not isinstance(doc.get("content"), (dict, list)) or not doc["content"]:
            self.fail("content", "is missing")
        else:
            self.walk(doc["content"], "")
        if not self.stats["units"] and not self.errors:
            self.fail("content", "holds no unit")
        if self.errors:
            return None
        cited = [self.sources[sid] for sid in self.used]
        self.stats["sources"] = len(cited)
        self.stats["unused"] = len(self.sources) - len(cited)
        self.stats["unchecked"] = len([s for s in cited if s["kind"] == "passage" and not s["checked"]])
        self.stats["accounts"] = len([s for s in cited if s["kind"] == "record" and "text" not in s])
        return {
            "v": 1,
            "lang": lang,
            "built": datetime.date.today().isoformat(),
            "content": doc["content"],
            "sources": {sid: self.sources[sid] for sid in self.used},
            "stats": self.stats,
        }


def check(doc, base, root=None):
    """Returns (data for a renderer, problems). `data` is None when there are problems."""
    c = Check(doc, base, root)
    data = c.run()
    return data, c.errors


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig")), None
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return None, "%s: %s" % (path, e)


def summary(stats):
    return ("%(units)d units: %(sourced)d rest on a source, %(mixed)d on a source with the agent's own step, "
            "%(own)d are the agent's own, %(connective)d connect.\n"
            "%(sources)d sources cited, %(unused)d not cited and left out; %(unchecked)d passages not checked against a copy, "
            "%(accounts)d records in the agent's words. %(made)d made items." % stats)


def report(errors, note=""):
    print("%d problem%s%s:" % (len(errors), "" if len(errors) == 1 else "s", note))
    for e in errors:
        print("  " + e)


def main(argv):
    p = argparse.ArgumentParser(description="Check an exhibit document without building a page.")
    p.add_argument("exhibit", help="the exhibit document, JSON")
    p.add_argument("--root", help="the folder that file and commits sources are read from; a relative path is taken from the document's folder (default: root in the document, else its folder)")
    a = p.parse_args(argv)
    doc, problem = load(a.exhibit)
    if problem:
        print(problem)
        return 1
    data, errors = check(doc, Path(a.exhibit).resolve().parent, a.root)
    if errors:
        report(errors)
        return 1
    print(summary(data["stats"]))
    return 0


if __name__ == "__main__":
    # Problems quote the page's own text, which a console in a legacy encoding cannot always print.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
