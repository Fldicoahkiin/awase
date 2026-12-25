# exhibit

See which of your words the agent built on, and what the rest stands on.

![A voice message about a father's seventieth birthday as a tree of thoughts. One idea is opened: the way to it stays lit, and the words it came from and the fares that contradict them stand beside it. Then the same ideas take new places as three venues that each run through what matters.](exhibit-demo.webp)

You talk for a minute, the agent answers with two pages, and you say "fine, go ahead" to something you have not checked. The points you made are in there somewhere, reworded, between things the agent assumed and things it looked up, and nothing on the page tells them apart.

`exhibit` lays the same answer out on a board on your own machine, as a tree. A line runs from the subject. The questions it turns on leave the line as branches, and from each branch one idea leads to the next, as deep as the thought goes. A full line leads to an idea that stands on your words or on a source; a broken one leads to an idea the agent added itself. In a narrow window the line runs down instead of across, and a number stands where a branch is folded.

## One message, thought through

This is somebody planning their father's birthday:

> So Dad turns seventy in May and the more I think about it the more tangled it gets. I want everyone there, the three of us and the kids and Aunt Ros too, but it has to be small, he can't stand a fuss. […] The train to the lake is cheaper than driving anyway. And everyone's free that Sunday. Oh, and it has to be a surprise.

Follow one branch: it is a surprise; so ten people wait behind a door; that is a fuss; and Dad has written "no fuss this year". The branch ends in a suggestion: surprise him with one thing. Every step from the wish to the reason against it can be read, and argued with, on its own.

Open "Three times the price" and two things come to its sides: "The train to the lake is cheaper than driving", in your own message a step before, and the fares, 732 against 236.

![The birthday as a tree: a line from the subject, four branches, and ideas that follow from one another; a number says how many are folded behind an idea](exhibit-tree.webp)

## The same ideas, other questions

**Where to have it?** Your words run together into one sentence, and three places go on from it, each through the four things that matter. The line has a gap where a place does not hold: Tom would miss the lake house, Aunt Ros cannot get in, and it costs too much. It has a question mark where nobody knows yet, with the step that would find out below it: look at the garden gate.

![Six quotations run together into "Everyone there, and no fuss"; from there three venues each run through four things that matter, with crosses where they do not hold and a question mark where nobody looked](exhibit-ways.webp)

The board does not pick a winner. Say that eating and leaving is fine, and that gap closes; say that money is not the point after all, and it falls away for every place. The line you choose turns thick. One button shows the same cards as a table.

**Who does what, when?** Days across, people down.

**Where does it come from?** Your message on the left, word for word, the ideas in the middle, the sources on the right, joined by lines.

The cards are the same ones, so a card you open under one question stays open under the next. Ask a question the board has no answer for, and the agent lays the ideas out for it.

## You change it, and the agent reads what you changed

Right-click an idea to go on from it to the right, the left, up or down, to join it to one in another branch, or to have the agent think on, say why, or argue the other side. Drag a branch to the end of another one, or a card into another cell of a table. Agree, reject, rewrite, or write a line under an idea. The agent reads each change as a sentence ("“Six still to ask” now goes on from “This week”") and answers on the board. What it adds itself is dashed until you keep it.

The keys stand on the buttons, <kbd>⌘K</kbd> finds any card or command, and every change can be undone. Changes made while the connection is gone are kept and handed in later.

## Start from a mind map

```
python3 skills/exhibit/scripts/board.py outline plan.xmind ./board
python3 skills/exhibit/scripts/board.py serve ./board
```

An XMind file or an indented outline becomes a board in its own shape, with its depth and the lines between branches. You and the agent think it further from there. Any branch can be copied out as an outline again.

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
