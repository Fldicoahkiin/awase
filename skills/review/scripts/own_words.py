"""Lists the stretches of a deliverable that repeat what the person wrote in the conversation.

A reviewer that never saw the conversation cannot tell which words were carried in from it, and
the agent that held the conversation tends not to notice. This compares the two texts. It lists
and does not judge: a product name, a term, or a sentence the person asked to use word for word
is listed too.

The person's words come from a Claude Code session file (what they typed, and what they wrote as
an answer to a question) or from a plain-text file. Without --from it reads the session it runs in.
"""
import argparse
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

# A match counts one for each Chinese, Japanese or Korean character, two for each other word, and
# nothing for a number: a version or a date is no one's wording.
MIN = 8
SEED = 4
CJK = re.compile("[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uf900-\ufaff]")
UNIT = re.compile(CJK.pattern + r"|[^\W_]+?(?=" + CJK.pattern + r"|[\W_]|$)")
TAG = re.compile(r"</?[a-zA-Z][^<>]*>")
SHOWN = re.compile(r"""\b(alt|title|aria-label|placeholder|content|label)\s*=\s*("[^"]*"|'[^']*')""", re.I)
# Text the host puts inside a person's message, and addresses, which are no one's wording.
INSERTED = re.compile(r"<(system-reminder|pasted_content|command-[a-z]+|local-command-[a-z]+)\b.*?</\1[^>]*>", re.S)
ADDRESS = re.compile(r"https?://\S+|@\"[^\"]+\"|(?<!\S)@?[~.]?/[^\s，。；、]+")
# How a message starts when a file without origin marks holds something the person did not type.
NOT_TYPED = ("<", "[Request interrupted", "Another Claude session", "Caveat:", "Base directory for this skill", "This session is being continued")


class Problem(Exception):
    """Something the caller has to fix before the comparison means anything."""


def units(text):
    """The words of a text, or its characters where words are not spaced, each with its place."""
    # Folding width and case one character at a time keeps the places in the original text.
    folded = "".join(c if len(c) == 1 else o for o, c in ((o, unicodedata.normalize("NFKC", o).lower()) for o in text))
    return [(m.group(), m.start(), m.end()) for m in UNIT.finditer(folded)]


def weight(run):
    return sum(1 if CJK.match(u) else 0 if u.isdigit() else 2 for u in run)


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def answers(result):
    """What the person wrote when asked a question; an option they picked is the agent's wording."""
    if not isinstance(result, dict) or not isinstance(result.get("answers"), dict):
        return
    offered = {o.get("label") for q in result.get("questions") or [] for o in q.get("options") or []}
    for given in result["answers"].values():
        for one in given if isinstance(given, list) else [given]:
            if isinstance(one, str) and one not in offered:
                yield one


def session_words(path):
    """(when, text) for each thing the person wrote in a Claude Code session file."""
    marked, unmarked, written = [], [], []
    lines = path.read_text(encoding="utf-8", errors="replace").split("\n")
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError as e:
            if n == len(lines) and n > 1:
                break  # the session is still being written
            raise Problem(f"{path}: line {n} is not JSON ({e.msg}); give a plain-text file another ending than .jsonl")
        when = str(entry.get("timestamp", ""))[:16].replace("T", " ")
        if entry.get("type") == "user":
            holder, text = entry, text_of((entry.get("message") or {}).get("content"))
            written += [(when, a) for a in answers(entry.get("toolUseResult"))]
        elif entry.get("type") == "attachment" and (entry.get("attachment") or {}).get("type") == "queued_command":
            holder = entry["attachment"]
            text = text_of(holder.get("prompt"))
        else:
            continue
        origin = holder.get("origin")
        if isinstance(origin, dict):
            if origin.get("kind") == "human":
                marked.append((when, text))
        elif entry["type"] == "user" and not any(entry.get(k) for k in ("isMeta", "isSidechain", "isCompactSummary", "toolUseResult")) and not text.lstrip().startswith(NOT_TYPED):
            unmarked.append((when, text))
    return (marked or unmarked) + written


def this_session():
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    found = sorted((home / "projects").glob(f"*/{sid}.jsonl")) if sid else []
    if not found:
        raise Problem("no session file found for this session; save the person's messages to a text file and name it with --from")
    return found


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise Problem(f"{path}: not UTF-8 text; convert it to text first")
    except OSError as e:
        raise Problem(f"{path}: {e.strerror}")


def said_index(sources):
    """The person's words as unit lists, and where each short run of units occurs in them."""
    said, seeds = [], {}
    for path in sources:
        if not path.is_file():
            raise Problem(f"{path}: no such file")
        words = session_words(path) if path.suffix == ".jsonl" else [("", read(path))]
        for when, text in words:
            text = ADDRESS.sub("\n", INSERTED.sub("\n", text))
            us = units(text)
            if us:
                said.append((when, text, us))
    if not said:
        raise Problem("found nothing the person wrote in " + ", ".join(map(str, sources)))
    for i, (_, _, us) in enumerate(said):
        for j in range(len(us) - SEED + 1):
            seeds.setdefault(tuple(u for u, _, _ in us[j:j + SEED]), []).append((i, j))
    return said, seeds


def matches(text, said, seeds, least):
    """The longest repeated runs, left to right: (start, end, which message, place in it)."""
    us = units(text)
    i = 0
    while i <= len(us) - SEED:
        best = (0, 0, 0)
        for m, j in seeds.get(tuple(u for u, _, _ in us[i:i + SEED]), ()):
            theirs, n = said[m][2], SEED
            while i + n < len(us) and j + n < len(theirs) and us[i + n][0] == theirs[j + n][0]:
                n += 1
            if n > best[0]:
                best = (n, m, j)
        n, m, j = best
        if n and weight(u for u, _, _ in us[i:i + n]) >= least:
            yield us[i][1], us[i + n - 1][2], m, (said[m][2][j][1], said[m][2][j + n - 1][2])
            i += n
        else:
            i += 1


def blank(text, spans):
    """The text with the spans replaced by spaces, so that every place stays where it was."""
    out, last = [], 0
    for a, b in spans:
        out += [text[last:a], re.sub(r"[^\n]", " ", text[a:b])]
        last = b
    return "".join(out) + text[last:]


def views(text):
    """The text without its tags, then the attributes a reader meets: a tag may split a sentence, and may hold one."""
    tags = [m.span() for m in TAG.finditer(text)]
    if not tags:
        return [text]
    shown = [m.span(2) for a, b in tags for m in SHOWN.finditer(text, a, b)]
    around = list(zip([0] + [b for _, b in shown], [a for a, _ in shown] + [len(text)]))
    return [blank(text, tags), blank(text, around)]


def one_line(s):
    return " ".join(s.split())


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("deliverable", nargs="+", help="a text file, or - for standard input")
    p.add_argument("--from", dest="sources", action="append", type=Path, metavar="FILE", help="a session .jsonl or a text file with the person's words; repeatable")
    p.add_argument("--min", type=int, default=MIN, help=f"shortest match to list: a Chinese, Japanese or Korean character counts 1, another word 2, a number 0 (default {MIN})")
    a = p.parse_args()
    try:
        said, seeds = said_index(a.sources or this_session())
        found = {}
        for name in a.deliverable:
            text = sys.stdin.read() if name == "-" else read(Path(name))
            for view in views(text):
                for start, end, m, (s, e) in matches(view, said, seeds, a.min):
                    run = one_line(view[start:end])
                    found.setdefault(run, (m, s, e, []))[3].append(f"{name}:{text.count(chr(10), 0, start) + 1}")
    except Problem as e:
        print(e, file=sys.stderr)
        return 2
    for run, (m, s, e, places) in sorted(found.items(), key=lambda kv: -len(kv[0])):
        when, words, _ = said[m]
        more = f" and {len(places) - 5} more" if len(places) > 5 else ""
        print(f"{', '.join(places[:5])}{more}\n  in the deliverable: {run}")
        print(f"  the person wrote{' on ' + when if when else ''}: …{one_line(words[max(0, s - 30):e + 30])}…\n")
    print(f"{len(found)} repeated stretch{'' if len(found) == 1 else 'es'}, compared with {len(said)} message{'' if len(said) == 1 else 's'} the person wrote")
    return 0


if __name__ == "__main__":
    sys.exit(main())
