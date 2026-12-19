# The page renderer

`page.html` draws an exhibit as one scrolling page with a fixed reading width. The text runs down the middle, and beside it sits one short line for each source. When the reader points at a unit, focuses it or taps it, its basis opens in place in full, with a line from the unit to the cited place: the quoted words for the person's words, a file, output or a commit, and for published text your paraphrase with its `find` phrase and a link. On a narrow screen the bases open under the text. A long statement or a long run of lines opens folded around the cited place; a click anywhere on it, or on the control under it, shows the rest, and another folds it again.

Under the title and `lede` the page prints its own count from the build: how many units rest on sources, add a step of the agent's own or are the agent's own, how many sources are cited, how many published ones were not checked against a saved copy, and how many records are in the agent's words. Its interface words exist in `en` and `zh`; any other `lang` gets `en`.

## Progressive disclosure

A renderer that draws the page a person reads has one rule to meet: the page discloses itself in three steps, so that the person reads the claims first and goes into the evidence only where they doubt.

1. **The first view holds the claims** and reads through without touching anything: every unit, every made item, and for each source at most one short line.
2. **A claim's basis opens when the person goes to it** by pointing at it, focusing it or tapping it: the cited words with enough around them to read, or your paraphrase of a published text.
3. **The whole original opens on one more step**: the whole statement, all the cited lines or output, the published page behind its link.

`page.html` keeps this in every block. A `quote` block puts a statement in the first view, since there the statement is the content; one longer than about 240 characters rests folded around `q`, or to its opening, and a click shows the rest. A `findings` row gives each source one line, who it is by and the start of who is behind it, and the rest opens with the source. A made item is in the first view whole, because it is the thing being judged. `plain.html` is outside the rule: it draws every basis under its sentence at once, for your own read before the hand-over.

## Sources

How it shows each kind of source:

- `said`: labelled "your words", whatever `by` says. Use `said` only for the person the page is handed to; another person's or another agent's words go in a `record`.
- `passage`: who it is by, who is behind it, your `gist` labelled as the agent's words, the `find` phrase marked as found in a saved copy or as not checked, and the link.
- `file`: its lines, numbered from the first cited line.
- `record`: `how` and the output, without line numbers.
- `commits`: the cited commits.

## Content

It draws this `content`:

```
{
  "title": [unit],
  "lede": [unit, …],
  "sections": [{"id": "asked", "title": [unit], "blocks": [block, …]}]
}
```

`lede` is optional: the page in two or three sentences, the conclusion first. Text between backticks in a unit is set as inline code. Each `id` is a short name. Give every section its own, since the build does not compare them.

## Blocks

The samples show shape only: `unit` stands for one unit object as [model.md](../references/model.md) defines it, `{made item}` for one made item, `block` for one of the blocks below, and `…` for more of the same. [The example](../example/exhibit.json) has every block except `history` written out. Pick the block that has the shape of the content; `para` is for what has no shape of its own.

The build checks each block's `type` and the name of each key against the lists `page.html` declares. The keys are: `title lede sections id blocks type units rows to items name made why against pick note verdict item ask what shows marks label claim whose cols caption`. A key outside the list is refused. The build does not check which block a key sits in or what a value names: a `units` key in a `change` block, a `pick` or `verdict.item` that names no item and a `quote` on a source that is not `said` all build and draw wrongly or draw nothing, so compare the built page with your document block by block.

**`para`**: running text.

```
{"type": "para", "units": [unit, …]}
```

**`quote`**: one `said` source in place. With `q`, that stretch is marked. A long statement rests folded and opens on a click.

```json
{"type": "quote", "src": "ask"}
```

**`reply`**: an answer to a long message, point by point. Each row sets a stretch of the person's words beside what you say to it, and each of your sentences beside what it rests on.

```
{"type": "reply", "rows": [{"to": {"src": "ask", "q": "…"}, "units": [unit, …]}]}
```

**`variants`**: options side by side, each shown as itself with the reasons for and against it.

```
{"type": "variants",
 "ask": [unit],
 "items": [{"id": "a", "name": [unit], "made": {made item}, "why": [unit, …], "against": [unit, …]}],
 "pick": "b",
 "note": [unit, …],
 "verdict": {"src": "ruling", "q": "B looks right", "item": "b"}}
```

`made` and `against` are optional. `pick` is the `id` of the item you would choose and `note` says why; the build accepts a `pick` without a `note`, so write the `note`. `verdict` is the person's choice in their own words, with the `id` of the chosen item in `item`; leave it out until they have chosen, and the page keeps an empty place for it.

**`change`**: one change to code, a design or a document: what changed, why, and what shows it works.

```
{"type": "change", "what": [unit, …], "made": {made item}, "why": [unit, …], "shows": [unit, …]}
```

`made` is optional, usually a diff. The units in `shows` rest on `record` sources: a test run, a measurement, a look at the result.

**`history`**: a repository as its line of commits and its present state. `marks` label the commits worth naming; a run of five or more commits without a label is folded behind a control that opens it.

```
{"type": "history", "src": "log", "marks": [{"src": "log", "q": "4f2a91c", "label": [unit]}]}
```

**`findings`**: research results. For each claim the page lists the sources that the units in `claim` cite, of every kind, with who is behind each, and counts their independent origins. Passages that share an `origin` count once; every other source counts as its own origin.

```
{"type": "findings", "rows": [{"claim": [unit, …], "note": [unit, …]}]}
```

`note` is optional: how far you would trust the claim, and why.

**`decision`**: something settled or proposed, with whose it is and why. `whose` is `person`, `agent` or `open`; any other value is drawn as `open`.

```
{"type": "decision", "what": [unit], "whose": "agent", "why": [unit, …]}
```

**`table`**: a grid whose cells are units.

```
{"type": "table", "cols": [[unit], [unit]], "rows": [[[unit, …], [unit, …]]]}
```

**`made`**: a made item on its own, with a caption.

```
{"type": "made", "caption": [unit], "item": {made item}}
```
