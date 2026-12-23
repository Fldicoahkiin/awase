---
name: exhibit
description: "Lay your reasoning out for the person on a board you both change: their words, what you understood, and what it stands on, joined by lines, with finished pages open in frames. Use to take apart an event, a text or a line of thought, to hand over an investigation, research or a design direction together with its evidence, to settle a direction over several rounds, or when invoked as awase:exhibit. Not for a short answer, a one-line change or a report to another agent."
---

A person can correct your thinking only when they can see it. In prose they have to rebuild it: which of their words you took to mean what, what each conclusion stands on, how one leads to the next. An exhibit is a board that shows this as one connected picture. On the left stand the person's statements, word for word. In the middle stand the ideas you took from them, in groups that follow the reasoning. On the right stands what else the ideas rest on: lines of a file, output, commits, published texts, and the pages you made. A line runs from the exact words to the idea, and from the idea to the place that carries it.

The person moves, rewrites, rejects and adds ideas on the board, and asks about them there. You answer there, and what you add stays a suggestion until they keep it.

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

A page is something finished that the person can judge by using it: a prototype, a variant, a chart, a picture. It runs inside a frame on the board, and the person opens it, rejects it or pins a note to a spot. Tie it to the ideas it carries out (`shows`) and to those it fails (`misses`). What they said about it goes in its `from`. Make a chart or a drawing when a set of figures or a shape explains an idea better than a sentence, and leave the rest as text.

When a group comes down to choices only the person can make, lay it out as a page too, because a list lets them read about a choice and a page lets them try it. Show what you found about each choice, and beside it the thing the choice changes, changing as they choose: the text with the sentence struck out, the screen with the other layout. Start it from your recommendation, marked as yours, with the strongest case against it. Take the shape from the subject: things sorted by what becomes of them, two sides set against each other, steps on a line, options against criteria. Name the group in `group`, so that its heading opens the page, and let the page tell the board what their choices come to, which the person then hands over with one press ([how](references/model.md#what-a-page-tells-the-board)). A group that only explains stays a list.

## Build and open it

1. Collect the sources into files: statements copied character for character, saved copies of articles, command output written by the shell. Keep them and the document outside the person's repository unless they want the board kept with it, and never in this skill's folder.
2. Write the document. [references/model.md](references/model.md) defines it and lists what the build refuses; [example/exhibit.json](example/exhibit.json) is a small case with invented sources. Set `lang` to the person's language (`en` or `zh`) and write the ideas in it.
3. Build the board: `python3 "${CLAUDE_SKILL_DIR}/scripts/build.py" exhibit.json <board folder>`. It prints every problem and writes nothing until there are none. When a quotation is not in its source, open the source and copy the words out; if the source does not say it, change the idea.
4. Serve it as a background task: `python3 "${CLAUDE_SKILL_DIR}/scripts/board.py" serve <board folder>`. It prints the address; `--port` asks for a certain one.
5. Look at it in a browser before the person does: the whole board, then an idea opened with a click, then each page. Add `?look` to the address, so that nothing you do there is kept. Read each idea against the words its lines lead to. After a new build, reload the page.
6. Give the person the address and, in a line or two, what the board shows and what waits for them. Say whether you are listening there (next section) or they should tell you here when they are done.

If a command shows a `${…}` placeholder where a folder belongs, your host did not fill it in: use `scripts/` in the folder this file is in. On Windows the interpreter is `python` or `py`. The scripts need Python 3.9 or later and nothing else; commits, and files as they were at a commit, need `git`.

## Work on it together

Run `board.py wait <board folder>` as a second background task. It returns when the person asks something or hands the board over, and prints what they did since you last looked. Then:

- Answer a question where it was asked: `reply`.
- Offer another form of an idea they called wrong: `revise`. When their objection is to what it rests on, give the new basis with `--from`. They take it or keep theirs.
- Bring in new words of theirs, from the conversation or from what they wrote on the board, as a `said` source: `source`. Then tie them in: `add` writes down what they said as an idea that stands at once, and `revise` rests an idea on them.
- Add an idea of your own: `propose`. It waits for them.
- Put up the next version of something: `page`.
- Carry out what they settled in a page. It is printed with what they did, and it stands as their word.
- When the hand-over needs no answer on the board: `seen`.

`board.py --help` gives the form of each, and `show` prints the whole board with the ids. Afterwards start `wait` again. What the person moved, rewrote or dropped stands as they left it: read it as a correction of your understanding, and carry it into the work the board is about.

When `wait` is not running, the person tells you in the conversation that they have changed the board; run `read`, which prints what they did once, and then the same applies. This is the way on a host that cannot wake you when a background task ends. The page shows the person whether an agent is listening.

Stop the server with `board.py stop <board folder>` when the work on the board is over. The board stays in its folder and can be served again.

## A copy for someone else

`board.py export <board folder> board.html` writes the board into one file that opens without a server, pages included. It keeps no changes; the person copies theirs out as text.

Everything the board cites goes with it: the whole of each statement, paths and cited lines, commands and their output, the subject of each listed commit. Look at what comes along before you cite or export, since a message or an output can hold names, keys or a third person's words. End a `said` source before the private part, narrow `lines`, or ask. Published text is paraphrased and linked and never reprinted, because it is its author's to publish.
