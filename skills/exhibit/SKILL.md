---
name: exhibit
description: "Hand work to the human as an exhibit: one HTML page where each sentence the agent wrote opens onto what it rests on or is marked as the agent's own. Not for a short answer, a one-line change or a report to another agent. Use to hand a person an investigation's finding, design variants, a change to review, research or a point-by-point reply to a long message, or when invoked as awase:exhibit."
---

A person can check a claim only when they can see what it rests on, and most of what you hand over is claims in text. An exhibit is one page in the form called Exhibits: an HTML file on which each stretch of text you wrote opens onto what it rests on, or is marked as your own. For the person's words, files, command output and commits, what opens is the words themselves. For published text it is your paraphrase, a link and a short phrase to search for.

Use it to hand a person work they have to judge and that rests on more than they can hold in their head: what an investigation found, design options to choose between, a change to code or architecture, research findings, a point-by-point reply to a long message. Give a quick answer or a small change as a few sentences in the conversation, because a page costs the person an extra step to open. A report to another agent stays plain text too, because the page is drawn for a person to read.

You write a JSON document; a script checks it and builds the page. Read [references/model.md](references/model.md) before you write: it defines the document, the fields named below (`q`, `find`, `copy`, `out`, `why`, `root`) and what the check refuses. [renderers/page.md](renderers/page.md) lists the blocks of the default page, `lede` among them, and [example/exhibit.json](example/exhibit.json) is a made-up case with invented sources that uses every block except `history`. Each stretch of text the page lays out, titles and labels included, is a unit: the text and what it rests on. The check confirms that quoted words occur in their source. Whether the source supports the sentence is your judgment first and the person's after.

## What counts as a basis

A basis is something the person can open and compare with the sentence: their own words as they wrote them, a passage you opened yourself, lines of a file, output that a command printed, a commit. Your memory of what they said, a page you did not open, a summary of a summary and a test you expect to pass are not bases: with each you would be writing down words that are not in front of you now. The same holds once the conversation has been summarised, for a fetch tool that answered a question about a page without returning its text, and for another agent's report of what a file says. Open the thing itself, or cite the report as a `record` of what that agent said and mark your sentence `inference`.

A `record` with `gist` is the one basis the person cannot open: your account of something that left no output, such as a look at a rendered page. Use it only then: nothing checks it, and the count the build prints lists it as a record in the agent's words.

When a sentence has no basis, find one, mark the sentence as your own, or cut it. A source that is near the topic and does not support the sentence is worse than marking the sentence as your own, because it tells the reader the claim was checked.

## Your own text

A sentence that goes beyond its sources carries a mark beside them, and a sentence with no source carries a mark alone, so the reader knows what kind of step they are weighing. There are four marks:

- `reading`: what you take one source to mean, where its words allow another meaning. It names that source beside the mark.
- `inference`: a conclusion no source states, which you drew from the sources or from what you know. Output of a command you wrote to try something shows what that command did; that the code under discussion behaves the same way is an inference.
- `recommendation`: what you would do. It says what should happen; the other two say what is the case.
- `connective`: a heading, a label or a joining sentence. It states nothing a reader could call wrong; if a reader could, it is one of the other three.

Wherever you decide or recommend, put the reasons on the page in `why`, as units with their own bases, because a person cannot rule on a recommendation whose reasons they cannot see. The build refuses a recommendation that has neither a source nor a reason that is more than a label; whether the reasons are the ones that moved you is yours to get right.

## Writing the text

- State the point as a plain statement, such as "The importer reads both forms", and let the basis beside it show whose words it rests on. Phrases like "you said" and "according to" repeat what the reader already sees.
- Put one claim in each unit and cite the shortest stretch that still says it on its own, so the reader compares one sentence with one place. A stretch cut down to a name or a number is found in other places too.
- Open with the conclusion in `lede`, because the person decides from the first lines how closely to read the rest.

## Sources

- **The person's words** go in uncorrected, typing errors included, because the person compares the page with what they remember writing. One `said` source holds one message, or one unbroken part of a long one; to leave something out, end the source before it and never trim inside. Copy them character for character from the conversation: the check compares your quotes with the text you stored and cannot tell whether that text is what they wrote.
- **Published text** is paraphrased in `gist`, linked, and given a `find` key, a short run of its own wording that the reader can search the linked page for. The page does not reprint it, because the text is its author's to publish and the page may be passed on. `gist` is your writing and carries no mark, so keep it to what the passage says. Save the page's text as plain text, without markup, and name the file in `copy`, so the build confirms the key. A passage that lacks `copy` or `find` is listed as not checked in the count the build prints and on the page.
- **Output** is saved to a UTF-8 file by the shell (`<command> > saved/name.txt 2>&1`) and named in `out`, because retyped output is where wrong figures come from.
- **In research**, each passage says who is behind it (`behind`) and where its claim started (`origin`), so ten pages that repeat one study count as one origin. `awase:research` supplies both.

Copy every `q` out of the source. It has to match character for character, capitals and quote marks included; only the length of a gap between words may differ, so one space matches a line break. A `q` that starts or ends with a letter or digit has to start or end a word in the source. A passage takes no `q`.

## Choosing the shape

The content decides the block. A point-by-point answer is a `reply`. Options are `variants`, each shown as the thing itself with a place for the person's verdict, because the person judges the thing and a description of it is one more claim. A change is a `change` with what shows it works. A repository is a `history`. Research results are `findings`. `decision`, `table`, `quote` and `made` are in [page.md](renderers/page.md). `para` is for what has no shape of its own, such as an account of how a piece of code works. When a page that holds options, a change or research is all `para`, look again for the shape.

Whatever the shape, the page discloses itself in steps, which is called progressive disclosure. The first view holds the claims and reads through without touching anything; a claim's basis opens when the person goes to that claim; the whole original opens on one more step. So the blocks hold what the person has to read to judge, which is the claims, the options and the change, and what backs a claim stays in its source, where the page opens it on demand. A `quote` block or a long made item sits in the first view and is read by everyone, so place one only when the statement or the thing is itself what the person is judging.

## Build and hand over

1. Collect the sources into files: saved copies, command output, diffs. Keep them and the document in the session's working folder, or in the project when the person wants the exhibit kept with it, so the person's repository gains no files they did not ask for. Keep them out of the skill folder, which every project that loads the skill shares.
2. Write the document. `file` and `commits` sources are read from the document's folder unless `root` names another, so a document outside the project gives the project's absolute path in `root`.
3. Build it with `python3 "${CLAUDE_SKILL_DIR}/scripts/build.py" "<exhibit.json>" "<out.html>"`, writing the page into an existing folder the person can reach, beside the document unless they named another. If that command shows a `${…}` placeholder where a folder path belongs, your host did not fill it in: use `scripts/build.py` in the folder this file is in. On Windows the interpreter is `python` or `py`. The scripts need Python 3.9 or later and nothing else; `commits` sources and `file` sources with `rev` need `git`.
4. Read what the build prints; [model.md](references/model.md#what-the-build-prints) lists its messages. It prints every problem and writes nothing until there are none, so a page from an earlier build stays in place. The page is current only when the output ends with a count of units and sources and the bytes written. Compare the count with what you meant to write: more units that `connect` or are `the agent's own` than you intended means a mark was used to get past a refusal.
5. Fix a problem in the text or in the source. Fix `source …` lines first and build again, because text that cites a source the build could not load has not been compared yet. A quote reported as not in its source means those exact characters are not in the cited part: open the source and copy the words out. If they sit outside the cited `lines`, the sentence rests on another place, so cite that place. If the source does not say it, change the sentence, cite other words, or mark the sentence as your own. Swapping in nearby words that happen to match, relabelling a claim as `connective` or editing the check produces a page that passes and misleads.
6. The page is at most 450,000 bytes, because the Claude desktop app's file pane stops showing a local page near 480 KB. When the build reports the size, cite fewer lines, shrink or drop images and `html` items, or split the page.
7. Read each sentence against its basis before you hand the page over, since that is the judgment the check cannot make. The default page shows a basis in full only when a reader points at the unit, so build a second copy with `--renderer plain`, which draws the cited words under each sentence, and read that in a browser or as a dump of its rendered text; without a browser, read the units in the document. Open the source file wherever the quoted words alone do not settle whether the source supports the sentence. For work with much at stake, `awase:review` reads the finished page cold and marks claims stronger than their support.
8. Give the person the file and, in a line or two, what is left for them to decide.

## After the person rules

Add their words as a new `said` source, rest the ruling on it (`verdict` in a `variants` block, elsewhere a `decision` block whose `whose` is `person`), and rebuild, so the page records the decision in their words.

## A page others may see

Everything the page cites is embedded in the file, and so is every made item: the whole text of a `said` source even when one phrase is quoted, the path as you typed it and the cited lines of a file, the command and the output of a record, and for `commits` every listed commit, with the branch name when neither `rev` nor `range` is given. Saved copies of published text stay on disk, and a source that nothing cites is left out. Before you cite, look at what comes along: a message, a range of a file or saved output can hold names, paths, keys or a third person's words. Narrow `lines`, end a `said` source before the private part, or ask the person when you cannot tell whether they would show it to whoever receives the page.
