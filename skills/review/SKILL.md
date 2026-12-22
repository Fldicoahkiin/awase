---
name: review
description: "Read a finished deliverable as its reader would, in a context that never saw how it was made, and mark what only makes sense to someone who watched the work. Use before handing over a design, copy, docs, a PR or a piece of writing, or when invoked as awase:review."
---

Before you hand it over, compare the deliverable with what the person wrote in the conversation. The fresh reader cannot do this, because it never saw those words, and you tend to read past them:

```
python3 "${CLAUDE_SKILL_DIR}/scripts/own_words.py" <file>...
```

It reads the session it runs in and lists each stretch the two have in common. In another host, or when the words are in an earlier session, name a session `.jsonl` or a text file holding the person's messages with `--from`. Convert a Word file or a PDF to text first. If the command shows a `${…}` placeholder, use `scripts/own_words.py` in the folder this file is in. It needs Python 3.9 or later.

The list is for you to judge. A name, a term, a fact that has only one wording and a sentence the person asked to use word for word stay. The rest was said to you, not to the reader: add its place and the stretch to the marks for the reviser, without the message it came from. An empty list means no stretch was copied; words that were reworded are still for the fresh reader to find.

Give a fresh subagent only three things: the deliverable, who reads it and what they need, and the brief or spec it was made from if there is one, including what the user said would make it a success. Nothing from the conversation. When the agent types on offer include `cold-reader` (`awase:cold-reader` where awase is installed as a plugin), start that one: it begins without the user's and the project's CLAUDE.md and has no file-editing tools, so those two do not rest on the prompt. If you cannot start a subagent, write these three things to a file and ask the human to open a new session with only that file.

Ask it to mark, with location and a rewrite:

- what refers to the making of it: rejected options, earlier versions, the order things were tried, the requester's own words carried in, rules it says it followed;
- where it falls short of the success the user named: for design, whether it is striking, comfortable or satisfying to use, not only whether it is understood;
- what the reader needs and doesn't get;
- terms the reader hasn't been given;
- where it reads as the common version of this kind of thing (use the common-version list from `awase:research` if there is one);
- wording that readers now recognise as generated, from [references/reads-as-ai.md](references/reads-as-ai.md);
- claims stronger than their support.

Send the marks and the brief to a new subagent to revise. The context that holds the conversation does not do the fixing. Check the revised version the same way if the changes were large.
