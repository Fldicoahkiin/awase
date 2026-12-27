# exhibit

See which of your words the agent built on, and what the rest stands on.

![A voice message about a father's seventieth birthday, whole and marked with numbers, beside what an agent made of it. “Dad: no fuss this year” is pressed, and its chain runs out from it. Further along, the garden has a question mark where nobody has looked at the steps. A line to the agent says there is one step and a plank; the agent reads it, works on it and answers, and the question mark becomes a point. A second board, in the garden, joins the list; on it, what differs from the first is ringed](exhibit-demo.webp)

You talk for a minute, the agent answers with two pages, and you say "fine, go ahead" to something you have not checked. The points you made are in there somewhere, reworded, between things the agent assumed and things it looked up, and nothing on the page tells them apart.

`exhibit` lays the same answer out on a board on your own machine. Your words and what the agent found stand on the left, whole. What the agent made of them stands on the right. A stretch of your message that an idea rests on has a number, and the idea has the same number. All of it is there from the start: you move over the board and read, and there is nothing to unfold.

`exhibit` can introduce itself. [Download this board](introduction/exhibit.html) ([中文](introduction/exhibit.zh.html)) and open the file in a browser: it takes one reader's question apart, says when a board is the wrong answer, and what nobody knows yet. The reader is invented. The other sources are real: this guide, the build refusing a false quote, published studies. What the agent inferred is dotted.

[![The board that introduces exhibit: what is hard, how the board answers it, what must not be lost, when to use a chat, a document or a board, and what nobody knows yet](exhibit-introduction.webp)](introduction/exhibit.html)

## The shape follows the thought

An idea stands where its part in the reasoning puts it. What follows from another idea is to its right. What carries it comes in from the left. What speaks against it stands below and faces it. Other possibilities leave a fork, and details stand close underneath. The word stands on the line: so, supports, but, or, and. A line starts where the words of one idea end and stops where the next begin, and goes round everything between them.

Press an idea, and its whole chain lights up, outward from where you pressed: back through what carries it to the exact words, and on through what follows to the question it answers, with the objections to each step. It stays while you move over the board and read, until you press the open board. <kbd>C</kbd> brings all of it into the window.

This is somebody planning their father's birthday:

> So Dad turns seventy in May and the more I think about it the more tangled it gets. I want everyone there, the three of us and the kids and Aunt Ros too, but it has to be small, he can't stand a fuss. […] The train to the lake is cheaper than driving anyway. And everyone's free that Sunday. Oh, and it has to be a surprise.

It has to be a surprise, so ten people wait behind a door, but that is a fuss, because Dad has written "no fuss this year". So: surprise him with one thing. Every step from the wish to the reason against it can be read, and argued with, on its own.

"The train is cheaper?" meets "Three times the price" below it, and the two fares, 732 and 236, come in from the left. The number on it leads to your own words, where you said the opposite in passing.

![The whole birthday board: the voice message and five sources on the left; on the right the goal, two limits, three venues that each run through four things that matter, and who does what in which week](exhibit-tree.webp)

## Where ideas have to be compared

**Where to have it?** Three places leave the question, and each runs through the four things that matter. The line has a gap where a place does not hold: Tom would miss the lake house, Aunt Ros cannot get in, and it costs too much. It has a question mark where nobody knows yet, and "look at the garden gate" in next week's list points at it. Each thing that matters is tied to the idea it comes from.

![Three venues each run through four things that matter, with crosses where they do not hold and a question mark where nobody looked](exhibit-ways.webp)

The board does not pick a winner. Say that eating and leaving is fine, and that gap closes; say that money is not the point after all, and it falls away for every place. The line you choose turns thick. The same cells can be read as a table.

**Who does what, when?** Days across, people down.

Each of these is drawn in the place of its own question, among the rest. A question that cuts across the whole board gets a tab, where the same ideas take other places. Ask one the board has no answer for, and the agent lays the ideas out for it.

## Several boards in one conversation

A second subject, a later version of the same thinking, or a side of the matter with ideas of its own gets a board of its own. They open at one address, and one the agent builds later joins them while you watch. The name at the top unrolls the list of them, each with what sets it apart from the board you are on and the number of things on it that wait for you. The list stays open while you go from one to another and rolls up when you turn to the board. <kbd>B</kbd> opens it, and <kbd>[</kbd> and <kbd>]</kbd> go to the board before and the one after without it.

A board you come back to is as you left it. Between two versions of the same board you stay at the same idea. What stands elsewhere moves there before your eyes, and a line says how many ideas were added, dropped or changed and takes you to them one by one.

![The list of two boards, unrolled from the name at the top: the birthday, and the same birthday in the garden. The board shows the three places again; the garden now has one step and a plank, a line below says one idea more, two fewer, three changed](exhibit-boards.webp)

You can open an empty board, copy one to go on from it, rename them, put them in another order, and put away those you are done with.

## You change it, and the agent reads what you changed

Drag an idea to the left of another, and it now carries it; below, and it speaks against it; into another cell, and it says that of another option. While an idea is picked out, a bar at the edge of the window takes your yes, your no or a line to the agent, and the board stays as it is. Right-click to add an idea with its word, to join two that stand apart, or to have the agent think on, say why, or argue the other side. The agent reads each change as a sentence ("“That is a fuss” because “Dad: no fuss this year”") and answers on the board. What it adds itself waits for you, on a broken line.

At the top right stands what the agent is at: listening, reading what you handed over, or working, and on what. When it falls silent, the board says for how long. Press it to see what has passed between you. A small round on each thing you changed fills as it is handed over and read, and what you wrote or refused and got no answer to says so.

The keys stand on the buttons, <kbd>⌘K</kbd> finds any card or command, and every change can be undone. Changes made while the connection is gone are kept and handed in later.

## Start from a mind map

```
python3 skills/exhibit/scripts/board.py outline plan.xmind ./board
python3 skills/exhibit/scripts/board.py serve ./board
```

An XMind file or an indented outline becomes a board in its own shape, with its depth and the lines between branches, all of it unfolded. You and the agent think it further from there. Any branch can be copied out as an outline again.

## A folder of pages

```
python3 skills/exhibit/scripts/board.py open ./variants
```

The same board shows a folder of HTML files, pictures, Markdown and tables. Subfolders become panels; a page made from another stands to its right, and one key swaps the two in place, so that what changed is what moves. Adopt, reject, pin a note to a spot or to words. Saving a file updates the board and keeps the version before. Pages hold still until they are large enough to see, so a board of animated prototypes does not keep the machine busy.

## What it checks, and what it does not

- The build refuses a quote that is not in its source, and an idea with neither a source nor a mark that says it is the agent's own reading, inference or recommendation.
- It cannot tell whether a quote supports the claim it is attached to. That is what the line is for: the two stand next to each other, and you judge.
- Published articles are paraphrased and linked, not reprinted.
- The board is served to your machine alone. `board.py export` writes it into one file when you want to send it.

## Does laying it out help?

The evidence is mixed, and it shaped the design.

- When 125 people checked a model's solutions for errors, an interactive graph of the reasoning led them to 85.6% of the errors, plain text to 73.5% ([study](https://arxiv.org/abs/2510.22922)).
- Summaries of a model's reasoning raised trust without improving performance among 556 people ([study](https://arxiv.org/abs/2605.25856)). A tidy board could do the same. That is why the agent's own steps carry a mark, and why the board is made to be argued with.
- Reasoning and explanations made people accept a model's answers whether or not they were right; arguments for and against did better ([study](https://arxiv.org/abs/2605.10930)). A suggestion on the board has to come with the strongest case against it, or the build refuses it.
- Citations raise trust even when they are random, and trust falls among people who check them ([study](https://arxiv.org/abs/2501.01303)). Here the cited words stand beside the claim, so checking is a glance.

None of these studies tested `exhibit`.

## Start

Install [awase](../README.md#install), then ask your agent to take something apart: a message you wrote, a decision you are stuck on, a report you have to judge. In Claude Code the command is `/awase:exhibit`.

The birthday is in the repository, with its invented sources:

```
python3 skills/exhibit/scripts/build.py skills/exhibit/example/birthday/exhibit.json /tmp/birthday
python3 skills/exhibit/scripts/board.py serve /tmp/birthday
```
