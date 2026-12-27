---
name: exhibit
description: "Lay your reasoning out for the person on a board you both change: their exact words and the sources in one zone, what follows from them in another, and each idea standing where its part in the reasoning puts it (what carries it, what follows, what speaks against it, what else is possible, options against criteria, who did what when). Everything is in view, with nothing to open. Takes over a mind map (.xmind) or an outline to think it further. Several boards of one conversation open at one address, where the person switches between them. Also shows a folder of HTML pages, pictures and Markdown side by side, with adopt or reject, pinned notes and earlier versions. Use to take apart an event, a text or a line of thought, to hand over an investigation, research or a design direction with its evidence, to compare design variants, prototypes or screens before and after, to settle a direction over several rounds, or when invoked as awase:exhibit. Not for a short answer, a one-line change or a report to another agent."
---

A person can correct your thinking only when they can see it. In prose they have to rebuild it: which of their words you took to mean what, what each conclusion stands on, how one leads to the next. An exhibit is a board that shows this as one picture, all of it at once. The person moves over it as over a map and opens nothing.

The board has two zones. On the left stand the raw words: what the person said, and what you found, whole. On the right stands what you made of them, in areas, one for each question the subject turns on. Each stretch of words an idea rests on has a number, and the idea carries the same number, so the two zones stay apart and tied.

Inside an area you choose no layout. Where an idea stands follows from what it does to the one it goes on from:

| It says | `joins` | Where it stands | The line |
|---|---|---|---|
| what follows | `so` | to the right | an arrow away |
| what carries it | `because` | to the left | an arrow in, with the word supports |
| what speaks against it | `but` | below, facing it | red, stopping at a bar |
| another possibility | `or` | to the right, from a fork | an open ring |
| a part, an instance, a detail | `and` | close under it | a short rail |

So a chain of consequences runs across, evidence gathers from one side, an objection stands across from what it objects to, and an open choice fans out. A group whose ideas are weighed on two sides, such as options against what matters or people against days, is drawn as that in its own area. The picture has the shape of the thought, and no two boards look alike.

The person moves, rewrites, rejects and adds ideas on the board, and asks about them there. Dropping an idea to the left of another says that it carries it. You answer there, and what you add stays a suggestion until they keep it.

When there is nothing to take apart and the person only has to look at pages and choose, open the folder they are in: [A folder of pages](#a-folder-of-pages).

Give a quick answer, a small change or a single finding as a few sentences in the conversation, because a board costs the person an extra step to open. A report to another agent stays plain text too.

## Take the material apart

Work out the line of thought before you write the document:

1. Read all of what the person said about the subject, the present request and earlier messages and sessions included, and the material itself. Work from the words, not from your memory of them.
2. Find the questions the subject turns on. Each becomes a group. Take as many as the material has, in the order in which one answer leads to the next, and do not start from a standard set: "goal, limits, options, next steps" fits some subjects and bends the rest.
3. Think outward from each question, in every direction that leads somewhere. Ask of each idea: what does this stand on? what follows? what speaks against it? what else could it be? what is it made of? Go on from the answers in the same way until you reach something that can be done, decided or looked up. An idea goes in the `ideas` of the one it answers to, and `joins` says which of these it answers. Where none of the five words is true, leave `joins` out and the line stays plain: a question an idea raises, a comparison, a task it calls for. A wrong word misleads more than none. An idea that only goes on, `so` after `so`, was thought in one direction; look for what it stands on and what speaks against it.
4. An idea is one claim. Write its `title` in two to six words, or up to a dozen Chinese characters, so that it makes sense after the idea before it and the word between them: "Ten people / but / Not small". `text` adds what the title leaves out, in a sentence or two, when there is something to add. If the title states only a topic ("Performance"), write what is the case ("Twice as slow on the old phone"). A doubt is a good title too ("Is the train cheaper?"), with what answers it hanging from it.
5. Tie each idea to the shortest stretch of words that carries it. One statement can carry several ideas, and an idea can rest on several places.
6. Look for what does not fit: two statements that pull against each other, a wish nothing carries out yet, a claim with no support. These are what the person most needs to see. Write them as `but` where the thought runs into them.
7. Thought also comes together. When an idea bears on one in another place, or several lead to one conclusion, join them with `links`, which carry the same words. The line crosses the board, so it shows what no list can; more than one for every ten ideas hides the rest.
8. What has no clear place goes in `loose`. A guess at its place would read as a decision.

Then read it as the person will: from each question outward, titles and the words between them, aloud, along the arrows. Every step has to follow, and every word between two ideas has to be the true one. Where it does not, move the idea or write the missing one before you add detail.

When the person has a mind map or an outline of the subject, start from it: `board.py outline <file> <board folder>` makes a board of it, in its own shape, with every idea theirs. Think it further there with `propose`.

## When ideas are weighed on two sides

Some ideas do not go on from one another. They answer the same few questions side by side, and the reader has to compare them. Give them values on axes, and the board places them by those values:

| The group asks | Side by side | One below the other |
|---|---|---|
| Which one? | the options | what matters to them |
| What happened, or will? | the points in time | who, or which part |
| Does it hold? | for, against, cannot tell | the claims |
| What changed? | before, after | the parts |

Say in `axes` what the values are, in the order they stand in, and in each idea's `at` which value it has. A view in `views` names the axis that goes across and the one that goes down. When most of the ideas in it belong to one group, they are drawn this way in the area of that group, in place of growing from one another, and what has no value there goes on under it. A question that cuts across several groups gets a tab, where the same ideas take other places. Prefer the first: a tab is a second place to look.

- Use axes when the arrangement shows something the relations do not: a conflict across from its counterpart, a step nobody has taken, an option with no answer in one row. An empty cell stays visible. Leave it empty, name it to the person, or find out.
- An idea with a value on one axis alone heads that column or row, so give the options and the dates that value.
- For a choice, write the cells of all options in the same row about the same thing, so that they can be compared by reading across. Give your suggestion a value too, so that it stands where the person decides. Where an option has nothing to say in a row, leave the cell empty.
- A choice that turns on what each option has to meet is drawn as ways, with `ways` in its view ([how](references/model.md#a-choice-as-ways)). The options leave the question, and each option's line runs through everything that matters, with a gap where it does not hold and a question mark where nobody knows; behind the last of them it goes on to what the option leads to. What matters is tied by a line to the idea it comes from. The person can turn it into the table and back. Leave `ways` out where every option meets everything and the choice is a matter of taste or degree: the table compares, the ways rule out.
- Whether an option holds in a cell is a claim like any other. Say `no` only when what stands there makes the option miss what the person asked for, `open` when nobody has looked, and never `yes` because nothing speaks against it. Where something that matters does not apply to an option, write that it does not and why, with `yes`; an empty cell says that nobody looked. When the answer goes beyond the source, name in the cell what the source says and put your step under it. Tie the step that would find out to the open cell with a link. The board does not count or crown: an option without a gap is not yet chosen, and what is wrong with it belongs in its `against`.

[example/birthday](example/birthday/exhibit.json) is one rambling message, thought through: a goal that pulls against itself, two limits, a choice, and who does what. Those are the parts of that message. Yours has others.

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

When a group comes down to choices only the person can make, lay it out as a page too, because a list lets them read about a choice and a page lets them try it. Show what you found about each choice, and beside it the thing the choice changes, changing as they choose: the text with the sentence struck out, the screen with the other layout. Start it from your recommendation, marked as yours, with the strongest case against it. Take the shape from the subject: things sorted by what becomes of them, two sides set against each other, steps on a line, options against criteria. Name the group in `group`, so that its heading opens the page, and let the page tell the board what their choices come to, which the person then hands over with one press ([how](references/model.md#what-a-page-tells-the-board)). Speak to the person as "you" on it. One or two choices that can be answered with yes or no stay suggestions; a page is for choices that hang together or have to be seen. Do not put the same choice to them twice. A group that only explains stays a list.

## Build and open it

1. Collect the sources into files: statements copied character for character, saved copies of articles, command output written by the shell. Keep them and the document outside the person's repository unless they want the board kept with it, and never in this skill's folder.
2. Write the document. [references/model.md](references/model.md) defines it and lists what the build refuses; [example/exhibit.json](example/exhibit.json) is a small case with invented sources and a page. Set `lang` to the person's language (`en` or `zh`) and write the ideas in it.
3. Build the board: `python3 "${CLAUDE_SKILL_DIR}/scripts/build.py" exhibit.json <board folder>`. Keep the boards of a conversation in one folder, each as `<that folder>/<short name>/board`, so that a second one can [stand beside the first](#several-boards). It prints every problem and writes nothing until there are none. When a quotation is not in its source, open the source and copy the words out; if the source does not say it, change the idea.
4. Serve it as a background task: `python3 "${CLAUDE_SKILL_DIR}/scripts/board.py" serve <board folder>`. It prints the address, which is the one to use: a board keeps its address when it is served again, unless something else has taken the port. A board that nobody has open stops by itself after three days. `board.py list` prints the address again, or `not open`.
5. Look at it in a browser before the person does, once in a wide window and once in one 800 pixels wide, as a side pane is: the board as it opens, then moved along to its end, then the whole of it with the F key, then each tab and each page. Add `?look` to the address, so that nothing you do there is kept. Read each idea against the words with its number. A view that has a tab is `#ask-<view id>`, and each thing is an element with `data-id`. After a new build, reload the page.
6. Give the person the address and, in a line or two, what the board shows and what waits for them. Say whether you are listening there (next section) or they should tell you here when they are done.

If a command shows a `${…}` placeholder where a folder belongs, your host did not fill it in: use `scripts/` in the folder this file is in. On Windows the interpreter is `python` or `py`. The scripts need Python 3.9 or later and nothing else; commits, and files as they were at a commit, need `git`.

## Several boards

A conversation can need more than one board. Serve the folder that holds them, and they open at one address. The name at the head of the board unrolls a list of them in which the person switches:

```
python3 "${CLAUDE_SKILL_DIR}/scripts/board.py" serve <folder of boards>
```

Serve it this way from the first board on. A board you build in that folder later joins the list by itself, and the person is told. A folder of pages in it that has been opened once stands there too. One `wait <folder of boards>` listens to all of them and prints what the person did under the title and the folder of each board; `read` and `show` take the folder as well. Every other command takes the folder of one board.

Make another board for:

- another subject, when it shares few of the ideas and sources of the first;
- another version of the thinking, when the person should be able to hold it against the earlier one. Copy the document, keep the ids of the ideas that stay, and say in the title what is different. Going from one to the other then stays at the same idea, what moved is seen to move, and the board says how many ideas were added, dropped or changed and goes to each. An idea with a new id counts as another idea;
- another side of a matter that needs ideas of its own, such as what it costs beside how it works.

Stay on the same board when a line of thought goes on, and use a view when the same ideas only have to stand in other places. Two or three boards are a choice the person can see; more, and they have to remember what is where.

The person can open an empty board, copy one to go on from it, rename boards, move them in the list and put them away. `read` tells you of a board they opened or copied. A copy is their next version: work there, and leave the one it came from as it is.

## Work on it together

Run `board.py wait <board folder>`, or `wait` with the folder that holds several, as a second background task. It returns when the person asks something or hands the board over with the button "Show the agent" ("让 agent 看一眼"), and prints what they did since you last looked. Then:

- Answer a question where it was asked: `reply`. A note pinned to a page is answered under it, with `--note`.
- A card the person moved in a picture now has another value: they say it happened on another day, belongs to another option, speaks for the other side. Take it as said and follow what it changes.
- Offer another form of an idea they called wrong: `revise`. When their objection is to what it rests on, give the new basis with `--from`. They take it or keep theirs.
- Bring in new words of theirs, from the conversation or from what they wrote on the board, as a `said` source: `source`. Then tie them in: `add` writes down what they said as an idea that stands at once, and `revise` rests an idea on them.
- When they ask a question the board has no place for, there or in the conversation, add the view: `view`. The ideas stay as they are and take the places that answer it.
- An idea the person dropped on another side of its neighbour, or whose word they changed, now does something else to it: it carries it, or speaks against it. Take that as said, too.
- Add an idea of your own: `propose`, with `--joins` for what it does to the one it stands under. It waits for them. "Asks you to think on from" an idea, asks why, or asks for the other side: answer with one or several ideas proposed under it, each with its word, and no essay.
- Put up the next version of a page: `page --replaces`. The earlier one stays and can be looked at.
- Carry out what they settled in a page. It is printed with what they did, and it stands as their word.
- When the hand-over needs no answer on the board: `seen`. Each of the others ends the waiting too.
- The person sees that you read what they handed over, what you change as you change it, and that you are done once you listen again. So answer everything they wrote or refused: what you leave is shown to them as read and not answered. Before work that takes more than a minute, say what you are at with `doing`, and `--on` the idea it is about.

`board.py --help` gives the form of each, and `show` prints the whole board with the ids. Afterwards start `wait` again. What the person moved, rewrote or dropped stands as they left it: read it as a correction of your understanding, and carry it into the work the board is about.

When `wait` is not running, the person tells you in the conversation that they have changed the board; run `read`, which prints what they did once, and then the same applies. This is the way on a host that cannot wake you when a background task ends. The page shows the person whether an agent is listening, and how long ago it last did something.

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
