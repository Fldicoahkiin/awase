# exhibit

See which of your words the agent built on, and what the rest stands on.

![A long voice message about a father's seventieth birthday, taken apart on a board. One idea is opened and lights up the words it came from and the fares that contradict them; then the same ideas take new places as a table of three venues.](exhibit-demo.webp)

You talk for a minute, the agent answers with two pages, and you say "fine, go ahead" to something you have not checked. The points you made are in there somewhere, reworded, between things the agent assumed and things it looked up, and nothing on the page tells them apart.

`exhibit` lays the same answer out on a board on your own machine. On the left stand your words, as you said them. In the middle stand the claims the agent took from them. On the right stands what else those rest on: lines of a file, a command's output, a commit, an article. A line runs from the exact words to the claim and on to its source.

## One message, four questions

This is somebody planning their father's birthday:

> So Dad turns seventy in May and the more I think about it the more tangled it gets. I want everyone there, the three of us and the kids and Aunt Ros too, but it has to be small, he can't stand a fuss. […] The train to the lake is cheaper than driving anyway. And everyone's free that Sunday. Oh, and it has to be a surprise.

**What did the agent make of it?** The first view answers that, claim by claim. Open "The train costs more, not less" and two things light up: "The train to the lake is cheaper than driving", in the message, and the fares, 732 against 236.

**What pulls apart?** The same cards move into two columns, towards a party and towards a quiet day. "It is a surprise" now stands across from "A surprise is a fuss", which rests on a message from Dad: no fuss this year, just a meal together.

**Where to have it?** Three places side by side, four things that matter one below the other. One cell is empty: nobody has looked whether Aunt Ros can get into the garden.

![Three venues compared on four points; the cell for Aunt Ros and the garden is empty](exhibit-table.webp)

**Who does what, when?** Days across, people down.

Across and down mean something different each time, and the agent picks what they mean from the question. The cards are the same ones, so a card you open under one question stays open under the next.

## You change it, and the agent reads what you changed

Drag a card into another cell and you have said it belongs there: another day, another option, the other side. Agree, reject, rewrite, add your own, or write a line under a card. The agent reads each change as a sentence ("moved “14 steps to the door” from “Lake house” to “Restaurant in town”") and answers on the board. What it adds itself is dashed until you keep it.

The keys stand on the buttons, <kbd>⌘K</kbd> finds any card or command, and every change can be undone. Changes made while the connection is gone are kept and handed in later.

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
