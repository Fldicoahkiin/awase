---
name: exhibit
description: "Lay your reasoning out for the person on a board you both change: their words, what you understood, and what it stands on, joined by lines, and the same ideas placed anew for each question (options against criteria, who did what when, for and against). Also shows a folder of HTML pages, pictures and Markdown side by side, with adopt or reject, pinned notes and earlier versions. Use to take apart an event, a text or a line of thought, to hand over an investigation, research or a design direction with its evidence, to compare design variants, prototypes or screens before and after, to settle a direction over several rounds, or when invoked as awase:exhibit. Not for a short answer, a one-line change or a report to another agent."
---

A person can correct your thinking only when they can see it. In prose they have to rebuild it: which of their words you took to mean what, what each conclusion stands on, how one leads to the next. An exhibit is a board that shows this as one connected picture. On the left stand the person's statements, word for word. In the middle stand the ideas you took from them, in groups that follow the reasoning. On the right stands what else the ideas rest on: lines of a file, output, commits, published texts, and the pages you made. A line runs from the exact words to the idea, and from the idea to the place that carries it.

The board can be asked other questions too. Where to hold it, who did what on which day, what speaks for and against: for each the same ideas take new places, and the place says what the idea is.

The person moves, rewrites, rejects and adds ideas on the board, and asks about them there. You answer there, and what you add stays a suggestion until they keep it.

When there is nothing to take apart and the person only has to look at pages and choose, open the folder they are in: [A folder of pages](#a-folder-of-pages).

Give a quick answer, a small change or a single finding as a few sentences in the conversation, because a board costs the person an extra step to open. A report to another agent stays plain text too.

## Take the material apart

Work out the line of thought before you write the document:

1. Read all of what the person said about the subject, the present request and earlier messages and sessions included, and the material itself. Work from the words, not from your memory of them.
2. Find the few questions the subject turns on. Each becomes a group, in the order in which one answer leads to the next: what has to be solved, how, whether it holds, what follows. Three to six groups; a group with one idea belongs in another.
3. Under each question write the ideas that answer it. An idea is one claim. `title` says it in a few words that make sense alone, since from far away the titles are all that shows; `text` adds what the title leaves out, in a sentence or two. If the title states only a topic ("Performance"), write what is the case ("Twice as slow on the old phone").
4. Tie each idea to the shortest stretch of words that carries it. One statement can carry several ideas, and an idea can rest on several places.
5. Look for what does not fit: two statements that pull against each other, a wish nothing carries out yet, a claim with no support. These are what the person most needs to see. Write them as ideas, and say in the text that they pull or are missing.
6. What has no clear place goes in `loose`. A guess at its place would read as a decision.

Then read it as the person will: groups and titles alone, top to bottom. If that does not give the line of thought, change the groups before you add detail.

## Let the question decide where things stand

The first view shows what each idea rests on. It answers "where does this come from" and nothing else. Ask what the person will want to know next, and give the board a view for each such question:

| They ask | Side by side | One below the other |
|---|---|---|
| Which one? | the options | what matters to them |
| What happened? | the points in time | who, or which part |
| Does it hold? | for, against, cannot tell | the claims |
| Why did it happen? | cause, event, effect | the lines of cause |
| What changed? | before, after | the parts |

Say in `axes` what the values are, in the order they stand in, and in each idea's `at` which value it has. A view names the axis that goes across and the one that goes down. An idea without a value there is folded away under the picture, so leave `at` out where it does not apply; do not force one. Join ideas that lead to each other or pull against each other with `links`: in a picture they are drawn as arrows.

- A view earns its place when the arrangement shows something the list does not: a conflict across from its counterpart, a step nobody has taken, an option with no answer in one row. An empty cell stays visible. Leave it empty, name it to the person, or find out.
- Write the title of a view as what it answers, in the person's words. One to three views beside the first are enough; a subject with one question needs none.
- For a choice, write the cells of all options in the same row about the same thing, so that they can be compared by reading across. In the first view the cells stand in a list: hang them under an idea for their option, so that a short title makes sense in both places.
- A picture needs many ideas. On a board of more than thirty, the first view folds a group that a picture shows better into one line.

[example/birthday](example/birthday/exhibit.json) is one rambling message seen four ways.

## What an idea rests on

Every idea names its basis in `from`. A basis is something the person can open and compare: their own words as written, a passage you opened yourself, lines of a file, output a command printed, a commit. Your memory of what they said, a page you did not open, a test you expect to pass and another agent's report of what a file says are not bases. Open the thing itself. That something is absent rests on the search that found nothing: run it, save the output and cite it as a `record`. When the conversation has been summarised, go back to the transcript for the words.

An idea that goes beyond its sources says so with a mark beside them, and one with no source carries the mark alone:

- `reading`: what you take a source to mean, where its words allow another meaning.
- `inference`: a conclusion no source states.
- `recommendation`: what you would do.

An idea that restates the person's words needs no mark. They can see the words beside it and correct you.

The build confirms that quoted words are in their source. Whether they support the idea is your judgment, so read each quotation in its whole statement before you use it: a request, a complaint about something else and a passing remark all look alike once cut out.

## Suggestions

Mark what you want the person to rule on as `proposed`. It is drawn dashed and waits for them to keep or drop it. Give the reasons in `why` and the strongest case against it in `against`, because a person who sees only the case for it will tend to agree. Suggest what matters to the subject and no more than they can weigh in one sitting; three is often enough.

## Pages

A page is something finished that the person can judge by using it: a prototype, a variant, a chart, a picture. It runs inside a frame on the board, and the person opens it, rejects it or pins a note to a spot. Give the size it is made for in `size`, such as `[390, 844]` for a phone. Tie it to the ideas it carries out (`shows`) and to those it fails (`misses`). What they said about it goes in its `from`. Make a chart or a drawing when a set of figures or a shape explains an idea better than a sentence, and leave the rest as text.

When a group comes down to choices only the person can make, lay it out as a page too, because a list lets them read about a choice and a page lets them try it. Show what you found about each choice, and beside it the thing the choice changes, changing as they choose: the text with the sentence struck out, the screen with the other layout. Start it from your recommendation, marked as yours, with the strongest case against it. Take the shape from the subject: things sorted by what becomes of them, two sides set against each other, steps on a line, options against criteria. Name the group in `group`, so that its heading opens the page, and let the page tell the board what their choices come to, which the person then hands over with one press ([how](references/model.md#what-a-page-tells-the-board)). Speak to the person as "you" on it. Do not put the same choice to them twice, on a page and as a suggestion. A group that only explains stays a list.

## Build and open it

1. Collect the sources into files: statements copied character for character, saved copies of articles, command output written by the shell. Keep them and the document outside the person's repository unless they want the board kept with it, and never in this skill's folder.
2. Write the document. [references/model.md](references/model.md) defines it and lists what the build refuses; [example/exhibit.json](example/exhibit.json) is a small case with invented sources and a page. Set `lang` to the person's language (`en` or `zh`) and write the ideas in it.
3. Build the board: `python3 "${CLAUDE_SKILL_DIR}/scripts/build.py" exhibit.json <board folder>`. It prints every problem and writes nothing until there are none. When a quotation is not in its source, open the source and copy the words out; if the source does not say it, change the idea.
4. Serve it as a background task: `python3 "${CLAUDE_SKILL_DIR}/scripts/board.py" serve <board folder>`. It prints the address, which is the one to use: when the port you asked for with `--port` is taken, it takes another. `board.py list` prints it again.
5. Look at it in a browser before the person does: the whole board, then each view, then an idea opened with a click, then each page. Add `?look` to the address, so that nothing you do there is kept. Read each idea against the words its lines lead to. Each view is a tab `#ask-<view id>` and each thing an element with `data-id`. After a new build, reload the page.
6. Give the person the address and, in a line or two, what the board shows and what waits for them. Say whether you are listening there (next section) or they should tell you here when they are done.

If a command shows a `${…}` placeholder where a folder belongs, your host did not fill it in: use `scripts/` in the folder this file is in. On Windows the interpreter is `python` or `py`. The scripts need Python 3.9 or later and nothing else; commits, and files as they were at a commit, need `git`.

## Work on it together

Run `board.py wait <board folder>` as a second background task. It returns when the person asks something or hands the board over with the button "Show the agent" ("让 agent 看一眼"), and prints what they did since you last looked. Then:

- Answer a question where it was asked: `reply`. A note pinned to a page is answered under it, with `--note`.
- A card the person moved in a picture now has another value: they say it happened on another day, belongs to another option, speaks for the other side. Take it as said and follow what it changes.
- Offer another form of an idea they called wrong: `revise`. When their objection is to what it rests on, give the new basis with `--from`. They take it or keep theirs.
- Bring in new words of theirs, from the conversation or from what they wrote on the board, as a `said` source: `source`. Then tie them in: `add` writes down what they said as an idea that stands at once, and `revise` rests an idea on them.
- When they ask a question the board has no view for, there or in the conversation, add the view: `view`. The ideas stay as they are and take the places that answer it.
- Add an idea of your own: `propose`. It waits for them.
- Put up the next version of a page: `page --replaces`. The earlier one stays and can be looked at.
- Carry out what they settled in a page. It is printed with what they did, and it stands as their word.
- When the hand-over needs no answer on the board: `seen`. Each of the others ends the waiting too.

`board.py --help` gives the form of each, and `show` prints the whole board with the ids. Afterwards start `wait` again. What the person moved, rewrote or dropped stands as they left it: read it as a correction of your understanding, and carry it into the work the board is about.

When `wait` is not running, the person tells you in the conversation that they have changed the board; run `read`, which prints what they did once, and then the same applies. This is the way on a host that cannot wake you when a background task ends. The page shows the person whether an agent is listening.

Stop the server with `board.py stop <board folder>` when the work on the board is over. The board stays in its folder and can be served again.

## A folder of pages

For variants of a design, screens before and after, drafts of a document, or pictures to choose from, there is nothing to write but the pages:

```
python3 "${CLAUDE_SKILL_DIR}/scripts/board.py" open <folder>
```

Run it as a background task. Every HTML file, picture, Markdown or text file, table (CSV), video and sound file in the folder is a page; a subfolder is a panel with its name over it. A file is shown again as soon as it is saved, and its earlier version is kept. Name files and folders so that they sort in the order to be read. An HTML page is one self-contained file and may say more in its `<head>`:

```html
<title>B, the list stays open</title>
<meta name="canvas-width" content="390">
<meta name="canvas-height" content="844">
<meta name="canvas-parent" content="base.html">
<meta name="canvas-description" content="One tap fewer, but the title moves down.">
```

The parent is the page this one was made from, as a path from the folder or from beside the file; several are separated by commas. The page then stands to the right of it, and the person can swap the two in one place to see what changed. For before and after, make the after page a child of the before page. The size is 1280 by 800 when none is given, so give the screen as it is now the same tags as the variants. A page runs without storage and without access to other files, holds still while it is too small to see, and Esc closes it unless the page handles the key with `preventDefault`.

Look at the board before the person does, with `?look` added to the address: nothing done there is kept. Your message says which one you would take, why, and what speaks against it.

The person opens a page, goes through them one by one, adopts, rejects or keeps each, and pins notes to a spot or to words. `wait`, `read`, `show`, `reply` and `export` take the same folder. `show` lists every page by its path with the choice and the notes. Work from what they adopted, put the next version beside it as a new file with the adopted page as its parent, and keep what they rejected for comparison. Decisions a folder already has from HTML Canvas are taken over the first time it is opened. `board.py list` prints the boards on this machine.

## A copy for someone else

`board.py export <board folder> board.html` writes the board into one file that opens without a server, pages included. It keeps no changes; the person copies theirs out as text.

Everything the board cites goes with it: the whole of each statement, paths and cited lines, commands and their output, the subject of each listed commit. Look at what comes along before you cite or export, since a message or an output can hold names, keys or a third person's words. End a `said` source before the private part, narrow `lines`, or ask. Published text is paraphrased and linked and never reprinted, because it is its author's to publish.
