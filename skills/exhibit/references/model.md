# The exhibit document

An exhibit is one JSON file. `scripts/check.py` reads it and refuses it when a rule below is broken; `scripts/build.py` then hands the checked data to a renderer. The check knows sources, units and made items and nothing about layout, so the same document can be drawn by any renderer.

```json
{
  "lang": "en",
  "root": "../..",
  "sources": [ … ],
  "content": { … }
}
```

- `lang`: the language of the page's own interface words. The default page has them in `en` and `zh` and uses `en` for any other tag. Default `en`.
- `root`: the folder that `file` and `commits` sources are read from: an absolute path, or one relative to the document's folder. It has to be an existing folder, and `~` is not expanded. Default: the document's own folder. `--root DIR` on the command line replaces it and is resolved the same way, from the document's folder, whatever folder the command runs in.
- `sources`: everything the page rests on.
- `content`: a tree of objects and lists that the renderer lays out. Its form belongs to the renderer; [page.md](../renderers/page.md) describes the one the default renderer draws.

Other paths in the document (`copy`, `out`, a made item's `file`) are relative to the document's folder. Text files read from disk are read as UTF-8, with or without a byte-order mark, and one in another encoding is refused. A file read from a commit has any bytes that are not UTF-8 replaced.

## Sources

Each source has an `id` (1 to 40 letters, digits, `_`, `.`, `-`) and a `kind`. A field not listed for its kind is refused, so a misspelt field does not pass unnoticed. A `rev`, `range` or `path` that starts with `-` is refused, because `git` would read it as an option.

### `said`: the person's own words

```json
{"id": "ask", "kind": "said", "text": "…the statement, word for word…", "by": "the person", "date": "2026-03-02", "where": "the request"}
```

`text` is one message as the person the page is for said it, or one unbroken part of a long one, uncorrected. The page holds the whole of `text`, whatever part a unit quotes, because the person is checking the page against what they remember saying. A unit that rests on it gives `q`, the stretch it rests on. `by`, `date` and `where` are optional.

### `passage`: something another person published

```json
{"id": "profile", "kind": "passage", "by": "Example Standards Group", "url": "https://example.com/date-profile",
 "gist": "…what the passage says, in your words…",
 "title": "…", "date": "2019", "short": "a few words", "behind": "who publishes it, who pays, what others say of it",
 "origin": "profile", "find": "a short run of the source's own words", "copy": "saved/date-profile.txt"}
```

- `by`, `url` and `gist` are required. `gist` is a paraphrase: the page links to a published text and does not reprint it. It reaches the page as written, with no own mark on it, so keep it to what the passage says.
- `find` is 8 to 160 characters of the source's own wording: long enough to mark one place for the reader to search for, short enough that the page does not reprint the text.
- `copy` is the path of a saved copy of the source's text as plain text, without markup; a phrase with a tag inside it is not found in saved HTML. The copy stays on disk and never enters the page. With a copy and a `find`, the check confirms that `find` occurs in the copy as whole words (case, spacing and quote style aside) and marks the source `checked`. With a copy it also refuses a `gist` or `short` that repeats 60 characters of the copy in a row. A passage with no copy, or with a copy and no `find`, is not checked: the count the build prints and the page both say so.
- `origin` names where the claim started. Two pages that repeat one study carry the same `origin` and count once. Default: the source's own id.
- `behind` says who is behind the source, for the reader to weigh it.
- `short` is a few words a renderer can show when there is no room for `gist`. `file`, `record` and `commits` sources may carry one too.

A passage is cited whole, without `q`.

### `file`: a file and its lines

```json
{"id": "importer", "kind": "file", "path": "importer.py", "lines": [5, 12], "rev": "4f2a91c"}
```

The build reads those lines of `path`, taken from `root`, and puts them on the page, so the reader sees the lines and not a description of them. With `rev` it reads the file as it was at that commit; without, the working file, whose `path` may also be absolute. `lines` is `[first, last]`, or one number for one line: at most 80 lines, and a final line break does not count as a line. A unit may give `q`, a stretch inside those lines; without `q` it rests on all of them.

### `record`: a record of work

```json
{"id": "tests", "kind": "record", "how": "python3 -m unittest -v", "out": "saved/test-output.txt", "lines": [1, 9], "date": "2026-03-03"}
```

`how` is the command that was run, or how the thing was observed. Then exactly one of:

- `out`: a file holding the output as printed, optionally cut to `lines`. Save the output with the shell (`<command> > saved/name.txt 2>&1`) and name the file here; retyped output is where wrong figures come from. Windows PowerShell 5 writes UTF-16 with `>`, so there use `<command> 2>&1 | Out-File -Encoding utf8 saved\name.txt`.
- `text`: the output itself, for a line or two.
- `gist`: what was observed, in your words, when there is no output to keep (a look at a rendered page, a remark heard in a call). It is cited whole, without `q`, and the count the build prints lists it as a record in the agent's words.

At most 6000 characters of output. A unit that rests on `out` or `text` gives `q`, which is looked for in the output; words in `how` are not found.

### `commits`: a repository as its commits and state

```json
{"id": "log", "kind": "commits", "path": ".", "count": 12}
```

The build runs `git log` in `root`/`path` and puts the commits on the page: short hash, date, subject. Give `count` (default 12) with an optional `rev` to start from, or a `range` such as `origin/main..HEAD`. At most 300 commits. With neither `rev` nor `range`, the branch name and the number of uncommitted paths are read too, and the number of unpushed commits when the branch has an upstream. A unit gives `q`: a hash of at least seven characters, or whole words from one commit's subject.

## Units

Every text in `content` is a unit: a stretch of text with what it rests on. Titles, labels and table cells are units too.

```json
{"t": "The importer reads both forms.", "from": [{"src": "importer", "q": "for form in (\"%Y-%m-%d\", \"%m/%d/%Y\")"}]}
```

A unit has `t`, `from` and, when it carries reasons, `why`. `from` is a list of at least one basis. A basis is one of:

- `{"src": "<source id>", "q": "<exact words>"}`: the text rests on that source. `q` is required for `said`, for a `record` with output, and for `commits`; optional for `file`; not allowed for `passage` and for a `record` with `gist`. It must occur in the cited part of the source character for character, capitals and quote marks included; only a run of spaces or line breaks may differ, since any such run matches any other. Where `q` starts or ends with an ASCII letter or digit, it has to start or end a word there, so `0 failures` is not found in `10 failures`. The build records where, so a renderer marks the exact words without searching.
- `{"own": "reading"}`: what you take a source to mean. A reading names the source it reads in the same `from`.
- `{"own": "inference"}`: a conclusion of yours. Add the sources it is drawn from in the same `from` when there are any.
- `{"own": "recommendation"}`: what you would do. Its reasons are on the page: a source in the same `from`, or `why`, a list of units of which at least one is not connective, on the unit itself or on the object that holds it.
- `{"own": "connective"}`: a heading, a label or a joining sentence that states nothing a reader could check. It has no other basis.

A source and an own mark are two objects in `from`:

```json
{"t": "Ask finance to run one night's file by hand.", "from": [{"own": "recommendation"}],
 "why": [{"t": "The tests cover the importer in this repository only.", "from": [{"own": "inference"}, {"src": "tests", "q": "test_importer.ParseDay"}]}]}
```

A unit is one sentence or clause, so that each claim points at its own words. A stretch of your own reasoning with nothing in it for a source to carry may be one unit with one own mark.

## Made items

The thing made, shown as itself: a draft, a message to send, a code sample, a diff, a sketch, an image. It carries no basis, because it is the work being judged and not a claim about it. Nothing checks what it says, so a sentence about the work goes in a unit.

```json
{"made": "diff", "file": "saved/importer.diff"}
```

```json
{"made": "code", "lang": "csv", "body": "order,day,total\n1042,2026-03-04,18.50"}
```

```json
{"made": "html", "file": "saved/variant-a.html", "height": 320}
```

`made` is `text`, `code`, `diff`, `html` or `image`. Give `body`, or `file` to have the build read it in (an image file becomes a `data:` URL). `lang` names the language of code; `height` is the height in pixels of an `html` item, from 40 to 2000, which is drawn in a frame of its own.

## Everything else in `content`

- An object with `src` anywhere in the tree is a pointer at a source and is checked like a basis, except that `q` may be left out: `{"type": "quote", "src": "ask"}`, `{"src": "ruling", "q": "B looks right", "item": "b"}`.
- Any other string must be a short name: at most 64 characters from `A–Z a–z 0–9 _ . : / # @ + -`, or an `http(s)` URL with at most 300 characters after `://`. Block types, ids and dates pass; a sentence does not. This keeps sentences in `content` inside units. A source's own fields (`gist`, `short`, `behind`, `title`, `how`, `by`, `where`) and a made item's `body` are not checked this way, and a claim written as one hyphenated word passes; keeping claims out of those places is yours to do.
- Numbers, `true`, `false` and `null` pass.

<a id="what-the-build-prints"></a>
## What the build prints

`build.py <exhibit.json> <out.html>` checks the document and writes the page. `check.py <exhibit.json>` runs the check alone: it reads no renderer, so a renderer's lists of types and keys are not applied, and it writes nothing. Both take `--root DIR` and `--help`. When the page is written, the build exits 0 and prints three lines:

```
51 units: 18 rest on a source, 11 on a source with the agent's own step, 8 are the agent's own, 14 connect.
7 sources cited, 0 not cited and left out; 1 passages not checked against a copy, 0 records in the agent's words. 5 made items.
59749 bytes written to out.html
```

Otherwise it prints every problem, writes nothing and exits 1. Each line names the place, and for a unit the start of its text. The lines met most often:

- `source <id>: …; text that cites <id> was not checked`: the source did not load. A missing file is shown with the full path looked at; a file that is not UTF-8 gets `is not UTF-8 text; save it as UTF-8`. The source is reported once, and units that cite it are not reported, since their words were never compared. Fix the source and build again.
- `「…」 is not in <id>: those characters, as whole words, are not in the cited part`: the usual causes are a changed capital, a straight quote mark for a curly one, a dropped space, an added full stop, and words that sit outside the cited `lines`.
- `no basis: …`: `from` is missing or empty. Name the source, say which own step the text is, or cut the text.
- `text outside a unit: 「…」`: a string in `content` holds a sentence. Write it as a unit, `{"t": "…", "from": […]}`.
- `renderer page does not draw the keys: …`: the default page reads no such key, which is usually a misspelling.
- `the page is … bytes; the limit is 450000`: cite fewer lines, shrink or drop images and `html` items, or split the page.
- `cannot write <out.html>: …`: the document passed and the folder for the page does not exist.

## What a renderer receives

The build replaces `/*__EXHIBIT__*/null` in the renderer with:

```json
{"v": 1, "lang": "en", "built": "2026-03-03",
 "content": { … },
 "sources": {"<id>": { … }},
 "stats": {"units": 51, "sourced": 18, "mixed": 11, "own": 8, "connective": 14, "made": 5,
           "said": 5, "passage": 15, "file": 5, "record": 5, "commits": 0,
           "reading": 4, "inference": 12, "recommendation": 3,
           "sources": 7, "unused": 0, "unchecked": 1, "accounts": 0}}
```

- `content` is the document's tree with every pointer resolved: a basis on text gains `at: [start, end]`, offsets into the source's `text`; a basis on commits gains `commit`, an index into the source's `commits`. A made item's `file` has become `body`.
- `sources` holds only the sources something cites. Each has its fields plus what the build read: `text`, `first` and `last` for a file; `text` for a record; `commits: [{h, d, s}]` and `state: {total, branch, uncommitted, unpushed}` for commits; `checked` for a passage; `origin` for all. `copy`, `out`, `lines`, `count` and `range` are left out, and so is the `path` of a `commits` source.
- `stats` counts units by what they rest on: `sourced` (sources only), `mixed` (a source and a step of the agent's own), `own`, `connective`; then units per source kind and per kind of own step; then `sources` cited and `unused` ones left out, `unchecked` passages and `accounts`, the records in the agent's words. A renderer takes the page's figures about itself from here.

Every `<` in the data is written as `\u003c`, so cited text cannot end the script block that holds it.

## Writing a renderer

A renderer is one HTML file with `/*__EXHIBIT__*/null` in it exactly once. `--renderer` takes a name in `renderers/` (`page`, `plain`) or the path of an `.html` file, taken from the folder the command runs in. The page is opened as a `data:` URL, which has no folder, storage or network of its own, so the build searches the renderer's text for `localStorage`, `fetch(`, `<link `, `src="http`, `href="#` and the like and refuses a match. The search is a reminder to the renderer's author and can be written around.

A renderer may declare what it draws: the block types in `<meta name="exhibit-shapes" content="para quote …">`, and in `<meta name="exhibit-keys" content="title lede …">` the keys it reads in the content tree outside units, made items and pointers. The build then refuses a document that uses another type or key, so a misspelt key such as `text` for `units` is reported before it can build into a page that leaves the text out. The keys are one list for the whole tree: a declared key in a block that does not read it passes. `renderers/plain.html` declares neither and draws any tree: every unit in order with its basis, whatever the block types.
