# awase

You asked for tomato and eggs, then said no to the braised pork. The PR comes back titled "Tomato and eggs (no braised pork)".

You told the agent the landing page should feel calm, not corporate. The hero now reads "Calm. Not corporate."

You shared a reference for tone. The new copy ends on the reference's last line.

Many sessions in, the repo is full of `_v2` files and fallbacks for options nobody wants.

An agent builds from whatever sits closest to it, and that is the conversation, not the person who will read the result.

awase (合わせ, "bringing two things into line") is a set of agent skills for that gap. A rule that describes the reader helps with content; a list of words readers now recognise helps with wording; neither stops the conversation from leaking in. What does is changing what the agent holds when it writes: the agent brings more terms, options, sources and checks to the table, you choose among them, and a fresh context that sees only the result of those choices does the writing.

## Install

Claude Code:

```
/plugin marketplace add Fldicoahkiin/awase
/plugin install awase@awase
```

Agents that read Agent Skills:

```
npx skills add Fldicoahkiin/awase
```

eta (a workbench for always-on agents that loads Agent Plugins): awase is an [Agent Plugins](https://agent-plugins.org) plugin (`plugin.json` at the repo root). Add `Fldicoahkiin/awase` as a git source in eta's settings, or put a checkout in `~/.eta/plugins/awase/`.

## Requirements

The agent needs to be able to start subagents (fresh contexts) and open web pages. Without subagents, `brief` and `review` write their brief or review packet to a file and ask you to open a new session with only that file.

`exhibit` builds and serves its board with scripts that ship in the skill: Python 3.9 or later, standard library only, plus `git` when a board cites commits or a file as it was at a commit. The board is served to your machine alone. `review` compares a deliverable with your messages the same way: Python 3.9 or later, standard library only, on your machine.

## Where to start

Run `awase` before substantial work, or when a request is only half-said. Call a single command when you already know which one you need.

In Claude Code the commands are named `/awase:<name>`, for example `/awase:probe`.

## Commands

**`awase`** — The entry point. Divides the work by what each side does best: the agent finds out (on the web and in other products as well as in the project), widens the options, builds finished versions to look at, and checks them; you set the purpose and choose. It goes by its own recommendation on anything that does not block, asks only what blocks or cannot be undone, and keeps its record in a file you do not have to read. Use it before substantial work, when a request is half-said, when the direction changes, or when a result feels wrong. Output: the work, with what was found and what is left for you to decide. [docs/why.md](docs/why.md) gives the reason for each of its rules, where it came from and whether it was tested.

**`terms`** — Gives the expert terms for what you are describing, the neighbouring fields that solved the same problem, and your request restated in those terms. Output: the restated request.

**`deepen`** — The direction is set, but the task is shallow. Adds what an expert would do, the raw material they would start from, their methods, and what would prove it worked. Output: a rewritten request, shown to you while work starts on the parts your reply would not change.

**`research`** — Before anything gets made. Finds the reader, the specifics only this case has, the field's standards, and what the common version looks like. Output: a sourced report; the common-version list goes to the reviewer only.

**`probe`** — Lays out what the files and sources already answer, then puts what is left to you one decision at a time, each with a recommended answer. Output: a definition of done added to the record of the work; whatever no open answer affects starts meanwhile.

**`decide`** — A trade-off that only you can make. Lays it out, then records the decision with its reason, its scope, and when it stops applying. Output: an entry in `decisions.md`.

**`brief`** — Gathers material, sorts your words into constraints, purpose, feel and dropped, and writes a brief. A fresh context produces the result from the brief alone (for design or copy, one finished screen or passage for each main kind of answer), and another reviews it. Output: the result and the review marks.

**`review`** — A context that never saw the work reads it as its reader would and marks what only makes sense to someone who was there, and wording that reads as generated. Before that, a script lists the stretches the work shares with what you wrote in the conversation, which a reader who never saw it cannot find. Output: a list of marks with rewrites. In Claude Code the plugin ships that reader as the `awase:cold-reader` subagent, which starts without your CLAUDE.md files and has no file-editing tools.

**`exhibit`** — Shows which of your words the agent built on, and what the rest stands on.

![A board with a voice message on the left and what an agent made of it on the right. One idea is pressed and its chain lights up; a question is put to the agent, which reads it, works and answers; a second version of the board shows what changed](docs/exhibit-demo.webp)

- Your words and what the agent found, such as lines of a file, a command's output, commits and published texts, stand whole in one zone; what follows from them stands in another, tied to them by numbers.
- An idea stands where its part in the reasoning puts it: what carries it to the left, what follows to the right, what speaks against it below, options against what matters, people against days. All of it is in view, and pressing an idea lights up its chain back to the exact words.
- You move, rewrite, reject and add ideas on the board, and the agent answers there. What it adds waits until you keep it. The board shows whether the agent is listening, reading or working, and which of your words it read and left without an answer.
- Several boards of one conversation, such as subjects or versions, open at one address, and going from one version to the next shows what changed.
- The build refuses a quote that is not in its source and an idea with neither a source nor a mark that it is the agent's own; whether a source supports the idea stays yours to judge.
- It takes over an XMind file or an outline to think further, and opens a folder of HTML pages, pictures and Markdown to compare, choose from and pin notes to.

Output: a board served on your machine, or one HTML file. [What it looks like](docs/exhibit.md), with one message thought through and [a board that introduces `exhibit`](docs/introduction/exhibit.html) to download and open.

**`realign`** — For a project that grew through many rounds of agent edits. Recovers what it is for now, lists what only the history explains, settles with you what stays, and rebuilds in small reversible steps. Output: a description of the project, the list of leftovers, and the commits.

## How the pieces hand over

The work happens in more than one context.

- `terms`, `deepen`, `research`, `probe` and `decide` widen what is on the table and get your choices.
- `brief` turns those choices into the only thing the producing context sees. It starts fresh, without the conversation.
- `review` runs in another context that never saw the work, with the common-version list from `research`. Its marks go to a new context to revise.
- `exhibit` lays the reasoning and the result in front of you. Its sources are what you said, what `research` found, and the files, command output and commits of the work; its checks run in a script, so they hold whether or not the agent remembers them.

The producing context sees only the brief.

## What it draws on

- Linda Flower, [Writer-Based Prose](https://doi.org/10.58680/ce197916016) (1979): writers draft in the order they thought, and a second pass turns it toward the reader. `brief` and `review` make that second pass a separate context.
- Herbert Clark on common ground, and the curse of knowledge (Camerer, Loewenstein & Weber, 1989): once you know something, it is hard to write as someone who doesn't. The agent's "knowledge" is its context; a fresh one doesn't have the curse.
- Paul Grice's maxim of quantity: saying something implies it matters. "No braised pork" tells the reader pork was on the table.
- Louis Kaplow, [Rules versus Standards](https://doi.org/10.2307/1372840) (1992): a standard ("write for the reader who wasn't there") reaches cases a list of rules never named, which is why awase describes the reader for content and keeps word lists for wording.
- Anthropic's [Claude Code best practices](https://code.claude.com/docs/en/best-practices): let the agent interview you into a spec, then build from it in a fresh session; a fresh reviewer helps because it hasn't seen your reasoning.
- Kirk et al., [Understanding the Effects of RLHF on LLM Generalisation and Diversity](https://arxiv.org/abs/2310.06452) (ICLR 2024): tuned models give narrower outputs, which is where the default look comes from. `research` brings in material the average doesn't have.
- Shape Narrative, [设计规范为什么会失效？](https://mp.weixin.qq.com/s/C3tmg9gJ1DtSHzla6KwfVg): in design teams, a one-off exception becomes the next template unless its reason, scope and end date are written down. `decide` records exactly those.
- Anthropic's [skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices): prefer scripts for deterministic operations, and validate in a loop of run, fix, run again. `exhibit` keeps what can be checked in its build script and what needs judgment in prose.
- Ding et al., [Citations and Trust in LLM Generated Responses](https://arxiv.org/abs/2501.01303) (2025), and Kim et al., [Fostering Appropriate Reliance on Large Language Models](https://arxiv.org/abs/2502.08554) (2025): a citation raises trust even when it is random, trust falls among readers who check the citations, and reliance on wrong answers falls when sources are provided. `exhibit` ties each idea to what it rests on by a number and a line (the cited words, or for published text a paraphrase and a link) and marks the agent's own steps as its own.
- tt-a1i's [HTML Canvas](https://github.com/tt-a1i/html-canvas) puts live prototypes in frames on a canvas, with a verdict and pinned notes on each; `exhibit` shows finished pages the same way, reads the same tags in a page, and takes over the choices made there.
- Studies of how people check a model's reasoning: an [interactive graph](https://arxiv.org/abs/2510.22922) led to more of the errors than plain text did, [summaries](https://arxiv.org/abs/2605.25856) raised trust without improving performance, and [arguments for and against](https://arxiv.org/abs/2605.10930) did better than explanations. `exhibit` lets the person change the reasoning, marks the agent's own steps, and refuses a suggestion without the case against it.
- Barbara Tversky's [Visualizing Thought](https://www.tc.columbia.edu/faculty/bt2158/faculty-profile/files/2011_Tversky_VisualizingThoughts.pdf) (2011): what is closer in thought is put closer on the page, readers of English lay time out from left to right, and an arrow is read as a relation that runs one way. On `exhibit`'s board the side an idea stands on says what it does to the one it goes on from.
- MindNode's [Automatic Layout with a Personal Touch](https://mindnode.com/post/automatic-layout-with-a-personal-touch) lets one node leave the layout while the rest keep to it; on `exhibit`'s board an idea let go in the open stays there, not settled yet.
- Going from one of `exhibit`'s boards to another: [tldraw](https://tldraw.dev/sdk-features/pages) keeps your place on each page, and Keynote's [Magic Move](https://support.apple.com/guide/keynote/tanff5ae749e/mac) moves what two slides share and dissolves the rest.
- Innei's [Artideck](https://github.com/Innei/artideck) shows on each comment whether the agent has read it and is working on it; `exhibit` follows what you changed the same way, and says when it was read and not answered.
- Matt Pocock's [grill-me](https://github.com/mattpocock/skills), GitHub's [Spec Kit](https://github.github.com/spec-kit/) and obra's [Superpowers](https://github.com/obra/superpowers) showed that asking before building works; awase adds the hand-off to a clean context and the cold read at the end.

## Tests

```
python3 -m unittest discover tests
```

The tests build `exhibit`'s example board, check what the build accepts and refuses, and run the agent's commands against a served board. They need `git`. With Playwright and its Chromium installed, they also use the board in a browser; without, those tests are skipped. One test holds [docs/why.md](docs/why.md) to the text of the entry skill, so a changed rule needs its reason changed with it.

## License

MIT
