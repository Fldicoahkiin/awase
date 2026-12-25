# The exhibit document

An exhibit is one JSON file. `scripts/build.py` checks it and writes the board; `scripts/check.py` runs the check alone.

```json
{
  "lang": "en",
  "root": "../..",
  "title": "A date nobody can misread",
  "sources": [ … ],
  "groups": [ {"id": "asked", "title": "What the date has to do", "ideas": [ … ]} ],
  "loose": [ … ],
  "axes": {"when": {"title": "When", "of": [ … ]}},
  "views": [ … ],
  "links": [ … ],
  "pages": [ … ],
  "labels": {"work": "In the code"}
}
```

- `title`, `sources` and `groups` are required.
- `lang`: the language of the board's own words, `en` or `zh`. Default `en`.
- `root`: the folder that `file` and `commits` sources are read from: an absolute path, or one relative to the document's folder. `~` is not expanded. Default: the document's own folder. `--root DIR` on the command line replaces it.
- `labels`: other headings for the columns: `said`, `ideas`, `work` (sources that are not the person's words), `pages`, `loose`.

Other paths in the document (`copy`, `out`, a page's `file`) are absolute or relative to the document's folder, and so are those in a source added later with `board.py source`. Text files are read as UTF-8, and one in another encoding is refused. A field that is not listed here is refused, so a misspelt one does not pass unnoticed.

## Groups and ideas

```json
{"id": "nightly", "title": "Leave the nightly import running", "text": "The importer tries the new form first and falls back to the old one.",
 "joins": "but",
 "from": [{"src": "ask", "q": "don't break the importer"}, {"src": "importer", "q": "for form in"}],
 "ideas": [ … ]}
```

- `id`: 1 to 40 letters, digits, `_` or `-`, starting with a lower-case letter, used once on the board. Groups, ideas and pages share one set of ids.
- `title` and `text`: at least one of them. A title has at most 40 characters.
- `from`: at least one basis.
- `joins`: what the idea does to the one it stands under: `so` (it follows from it), `because` (it carries it), `but` (it speaks against it), `or` (it is another possibility) or `and` (it is a part or a detail of it). An idea directly in a group says it of the one before it there. The board puts the idea to the right, to the left, below, at a fork to the right, or close under it, and writes the word on the line, `because` as "supports", since it is read from the reason to what rests on it. Without it the idea stands to the right with a plain line, and one directly in a group answers its question by itself.
- `proposed`: `true` for a suggestion that waits for the person.
- `why` and `against`: the reasons, and the strongest case against. Both are needed when the idea is `proposed` or carries `recommendation`; any idea may have them.
- `ideas`: the ideas that follow from this one, at most sixteen levels deep.
- `side`: where an idea without `joins` stands: `right`, `left`, `up` or `down`. A mind map brings it along; `joins` says more.
- `at`: the idea's value on one or more axes, such as `{"when": "sunday", "who": "tom"}`.
- `holds`: whether the option holds where the idea stands: `yes`, `no` or `open` (not known yet). See [a choice as ways](#a-choice-as-ways).

Each group is an area of the board. The areas are laid out in their order on a sheet about as wide as a window is to its height. `loose` is a list of ideas in the same form that have no place yet.

A basis is one of:

- `{"src": "<source id>", "q": "<exact words>"}`: the idea rests on that source. `q` is required for `said`, for a `record` with output, and for `commits`; optional for `file`; not allowed for `passage` and for a `record` with `gist`. It has to occur in the cited part of the source character for character, capitals and quote marks included; only a run of spaces or line breaks may differ. Where it starts or ends with a letter or digit it has to start or end a word there, so `0 failures` is not found in `10 failures`.
- `{"own": "reading"}`, `{"own": "inference"}` or `{"own": "recommendation"}`: a step of your own. A reading names the source it reads in the same `from`; the other two add the sources they are drawn from when there are any.

A source and an own mark are two objects in `from`.

## Axes, views and links

```json
"axes": {
  "place": {"title": "Place", "of": [{"id": "lake", "title": "Lake house"}, {"id": "home", "title": "Dad's garden"}]},
  "care": {"title": "What matters", "of": [{"id": "all", "title": "Everyone can come"}, {"id": "cost", "title": "What it costs"}]}
},
"views": [
  {"id": "why", "title": "What I made of it"},
  {"id": "where", "title": "Where to have it", "across": "place", "down": "care"}
],
"links": [{"from": "small", "to": "all", "joins": "but"}]
```

- `axes`: each axis under its name, with a `title` and at least two values in `of`, in the order they stand in. The title of a value, at most 40 characters, stands over its column, beside its row or over its panel. For quantities, use ranges as values.
- `views`: at most six pictures. `across` names the axis whose values stand side by side, `down` the one whose values stand one below the other, `each` the one whose values get a panel each. Any of them may be left out, and one of them may be `group`, which stands for the groups of the document. `title` has at most 40 characters. `ways` draws a choice as [ways](#a-choice-as-ways).
- Where a view is drawn follows from its ideas. When at least three ideas have a place in it and three out of four of these belong to one group, it is the picture of that group and stands in its area; a group has one. Any other view gets a tab, where the same ideas take the places it gives them. A view that names no axis is left out: the board always shows the words, the sources and the ideas together.
- A thing stands in a picture when it has a value on every axis the view uses. An idea without one that hangs under an idea with one goes along with it. In a group's own picture an idea with a value on one axis alone heads that column or row, and what has no value stands under the picture. In a tab the rest stands below, under a heading. Nothing is folded away.
- `links`: `from` and `to` are ideas, `joins` is one of the same five words (default `so`), read from the first to the second: the first, `so` the second; the first, `because` of the second, whose line then runs back to the first; the first speaks against the second with `but`.

### A choice as ways

```json
{"id": "where", "title": "Where to have it", "across": "place", "down": "care", "ways": {"aim": "aim", "aside": ["tell"]}}
```

`across` is the axis of the options and `down` the axis of what matters. In the area of its group the options leave the question, and each runs from there through everything that matters and on to what it leads to; a line ties what matters to the idea it comes from. In a tab of its own the board also draws those ideas on the left, runs them together into the aim, and lets the options leave that. On a phone the options run down. The person turns the picture into the table of the same cells and back. What an idea is follows from its `at`:

- A value on both axes: it stands where the option and what matters cross, and the ideas under it go along.
- A value for what matters alone: it is where that comes from. It usually stands in another group, and a line runs from it to what matters. Each value of the `down` axis needs one.
- A value for the option alone: it is the option, and stands at the head of its line, where the person chooses it. Each value of the `across` axis needs one. A second one, such as your suggestion about that option, stands below the first.
- `aim`: the id of the idea that says in one sentence what the choice has to come to. Optional. In the group of the choice it stands at the head of the picture.
- `aside`: the ids of up to three ideas that pull another way. In a tab their words stand apart from the rest, with a line that does not arrive; in an area they stay where they are.
- An idea under an option or under what matters, with no value of its own, stands beside the end of its option or below the picture.

Every idea with a value on both axes, or an idea under it, says in `holds` whether the option holds there. `no` in a cell outweighs `open`, and `open` outweighs `yes`; a cell with no idea counts as not known. The line of an option has a gap with a cross at `no` and a question mark at `open`. It is broken, and the mark hollow, where the idea that decides the cell rests on no source. When one idea is linked to another that stands in an open cell, it is drawn below as the way to find out.

The person can change what holds, say no to an idea so that it no longer counts, say no to all that something that matters rests on so that it falls away for every option, and choose an option, whose line alone then turns thick; choosing another lets go of the first.

`board.py view <board folder> <file>` gives a board that is already open another view. The file holds the view, the axes it needs that the board does not have yet, the values of the ideas on them, and links if there are any:

```json
{"view": {"id": "risk", "title": "What could go wrong", "across": "chance"},
 "axes": {"chance": {"title": "How likely", "of": [{"id": "low", "title": "Unlikely"}, {"id": "high", "title": "Likely"}]}},
 "at": {"garden": {"chance": "high"}, "tell": {"chance": "low"}}}
```

A view with an `id` the board has already replaces that one. `view` may also be the id of a view the board has, to change where ideas stand in it. `holds` says what holds now: `{"view": "where", "holds": {"s-home": "yes"}}`.

## Pages

```json
{"id": "forms", "title": "Three ways to write the day", "about": "The same five orders in each form; sort them and see which lines move.",
 "file": "pages/forms.html", "date": "03-02",
 "from": [{"src": "ruling", "q": "Year first looks right"}], "shows": ["one-way"], "misses": []}
```

- `file`: an HTML file, a picture (`.png`, `.jpg`, `.webp`, `.gif`, `.svg`), or a folder with `index.html`. The build copies it beside the board. It is drawn 1440 pixels wide and 812 high unless `size` says otherwise, and a longer page scrolls. It runs in a frame with no storage of its own, no access to the board and no way to read other files with `fetch`, so a page carries its data inside it. `board.py export` takes in the HTML file alone, so a page meant for export is one file.
- `from`: what the person said about this page, in their words. Optional.
- `shows` and `misses`: the ideas it carries out and those it fails.
- `group`: the id of the group this page lays out. The heading of that group opens the page.
- `size`: `[width, height]` in pixels, each from 100 to 4096. Default `[1440, 812]`.
- `at`: the page's value on the axes, as for an idea.

### What a page tells the board

A page in which the person settles something tells the board what the choices come to, once when it opens and again after each change:

```js
parent.postMessage({board: "choice", text: "Keep: the short form. Drop: the zone.", data: {short: "keep", zone: "drop"}}, "*");
```

While the page is open the board shows `text` in its own bar, beside the button that hands it over. When the person presses that button, the board closes the page, keeps `text` on its card as what they settled, and tells the agent. The page needs no such button of its own. Write `text` so that it can be read without the page: at most 4000 characters, one line for each decision. `data` is anything JSON can hold, up to about 40,000 characters. To start again from it, a page asks when it is ready, and is answered if something was settled before:

```js
addEventListener("message", (e) => { if (e.source === parent && e.data?.board === "data") restore(e.data.data); });
parent.postMessage({board: "ready"}, "*");
```

When the page is opened outside a board, `parent === window`; give it a button there that shows the text to be copied. A page in a frame cannot leave for another address.

## Sources

Each source has an `id` (1 to 40 letters, digits, `_`, `.`, `-`) and a `kind`. A `rev`, `range` or `path` that starts with `-` is refused, because `git` would read it as an option.

### `said`: the person's own words

```json
{"id": "ask", "kind": "said", "text": "…the statement, word for word…", "by": "the person", "date": "2026-03-02", "where": "the request"}
```

`text` is one message as the person the board is for said it, or one unbroken part of a long one, uncorrected, typing errors included. The board shows the whole of it with the quotations marked, because the person checks the board against what they remember saying. To leave something out, end the source before it; never trim inside. A basis on it gives `q`, the stretch the idea rests on. `date` (`YYYY-MM-DD`, or with a time, `YYYY-MM-DD HH:MM`, when several fall on one day) heads the statement on the board, or `where` when there is no date. Sources stand in the order in which the ideas cite them. `by`, `date` and `where` are optional.

### `passage`: something another person published

```json
{"id": "profile", "kind": "passage", "by": "Example Standards Group", "url": "https://example.com/date-profile",
 "gist": "…what the passage says, in your words…",
 "title": "…", "date": "2019", "short": "a few words", "behind": "who publishes it, who pays, what others say of it",
 "origin": "profile", "find": "a short run of the source's own words", "copy": "saved/date-profile.txt"}
```

- `by`, `url` and `gist` are required. `gist` is a paraphrase in the language of the board: the board links to a published text and does not reprint it. It is marked as a paraphrase, so keep it to what the passage says.
- `find` is 8 to 160 characters of the source's own wording: long enough to mark one place for the reader to search for, short enough that the board does not reprint the text.
- `copy` is the path of a saved copy of the source's text as plain text, without markup; a phrase with a tag inside it is not found in saved HTML. The copy stays on disk and never enters the board. With a copy and a `find`, the check confirms that `find` occurs in the copy as whole words (case, spacing and quote style aside) and marks the source `checked`. With a copy it also refuses a `gist` or `short` that repeats 60 characters of the copy in a row. A passage with no copy, or with a copy and no `find`, is not checked, and the count the build prints and the board both say so.
- `origin` names where the claim started, so that two articles repeating one study can be told from two studies. `awase:research` supplies it.
- `behind` says who is behind the source, for the person to weigh it.

A passage is cited whole, without `q`.

### `file`: a file and its lines

```json
{"id": "importer", "kind": "file", "path": "importer.py", "lines": [5, 12], "rev": "4f2a91c"}
```

The build reads those lines of `path`, taken from `root`, and puts them on the board, so the person sees the lines and not a description of them. The board shows all of them and marks the quoted ones, so cite no more lines than the claim needs and quote every line it counts on. Files such as `.md` and `.txt` are set as prose, others as code. With `rev` it reads the file as it was at that commit; without, the working file, whose `path` may also be absolute. `lines` is `[first, last]`, or one number for one line: at most 80 lines, and a final line break does not count as a line. A basis may give `q`, a stretch inside those lines; without `q` it is the whole of them. `short` is a heading for the card; without it the path and the lines are the heading.

### `record`: a record of work

```json
{"id": "tests", "kind": "record", "how": "python3 -m unittest -v", "out": "saved/test-output.txt", "lines": [1, 9], "date": "2026-03-03"}
```

`how` is the command that was run, or how the thing was observed. Then exactly one of:

- `out`: a file holding the output as printed, optionally cut to `lines`. Save the output with the shell (`<command> > saved/name.txt 2>&1`) and name the file here; retyped output is where wrong figures come from. Windows PowerShell 5 writes UTF-16 with `>`, so there use `<command> 2>&1 | Out-File -Encoding utf8 saved\name.txt`.
- `text`: the output itself, for a line or two.
- `gist`: what was observed, in your words, when there is no output to keep (a look at a screen, a remark heard in a call). It is cited whole, without `q`, and both the board and the count the build prints say that it is your account.

At most 6000 characters of output. A basis on `out` or `text` gives `q`, which is looked for in the output; words in `how` are not found.

### `commits`: a repository as its commits and state

```json
{"id": "log", "kind": "commits", "path": ".", "count": 12}
```

The build runs `git log` in `root`/`path` and puts the commits on the board: short hash, date, subject. Give `count` (default 12) with an optional `rev` to start from, or a `range` such as `origin/main..HEAD`. At most 300 commits. A basis gives `q`: a hash of at least seven characters, or whole words from one commit's subject.

## What the build prints

```
7 ideas: 4 rest on a source, 2 on a source with the agent's own step, 1 are the agent's own; 1 wait for the person.
6 sources cited, 0 not cited and left out; 0 passages not checked against a copy, 0 records in the agent's words. 1 pages.
board written to /tmp/dates
```

The first line tells the person's words from your steps: in an analysis most ideas carry a step of yours, in a summary of what the person wants few do. Otherwise the build prints every problem, writes nothing and exits 1. The lines met most often:

- `source <id>: …; text that cites <id> was not checked`: the source did not load. Fix it and build again; ideas that cite it are not reported, since their words were never compared.
- `「…」 is not in <id>: those characters, as whole words, are not in the cited part`: the usual causes are a changed capital, a straight quote mark for a curly one, an added full stop, and words outside the cited `lines`.
- `no basis: …`: name the source, say which own step it is, or cut the idea.
- `the title has … characters; at most 40`: put the rest in `text`.
- `nothing written: the person has worked on the board in …`: a build would overwrite what they did. Change that board with `board.py`.
