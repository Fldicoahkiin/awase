"""The exhibit build: what it accepts, what it refuses, and what reaches the board.

Run from the repository root: python3 -m unittest discover tests
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "skills" / "exhibit"
BUILD = SKILL / "scripts" / "build.py"
EXAMPLE = SKILL / "example" / "exhibit.json"

WHEN = {"when": {"title": "When", "of": [{"id": "monday", "title": "Monday"}, {"id": "sunday", "title": "Sunday"}]}}
SAID = {"id": "ask", "kind": "said", "text": "Keep the files sortable and do not break the importer.", "date": "2026-03-02"}


def idea(*basis, **fields):
    return dict({"id": "one", "title": "Keep files sortable", "from": list(basis)}, **fields)


def words(q, src="ask"):
    return {"src": src, "q": q}


class Folder:
    """A temporary folder holding one exhibit document and the files it names."""

    def __init__(self, case):
        tmp = tempfile.TemporaryDirectory()
        case.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.out = self.path / "board"

    def write(self, name, text):
        (self.path / name).write_text(text, encoding="utf-8")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.path), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"] + list(args),
                       check=True, capture_output=True, timeout=30)

    def build(self, sources, *ideas, **more):
        doc = dict({"title": "Dates", "sources": sources, "groups": [{"id": "all", "title": "All", "ideas": list(ideas)}]}, **more)
        self.write("exhibit.json", json.dumps(doc))
        return run(self.path / "exhibit.json", self.out)

    def board(self):
        return json.loads((self.out / "board.json").read_text(encoding="utf-8"))

    def nodes(self):
        return self.board()["nodes"]


def run(document, out):
    return subprocess.run([sys.executable, "-B", str(BUILD), str(document), str(out)], capture_output=True, text=True, timeout=60)


class Accepts(unittest.TestCase):
    def built(self, f, *args, **more):
        r = f.build(*args, **more)
        self.assertEqual(r.returncode, 0, r.stdout)
        return f.nodes()

    def test_example_builds(self):
        f = Folder(self)
        r = run(EXAMPLE, f.out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue((f.out / f.nodes()["forms"]["file"]).is_file())

    def test_quoted_words_are_located_in_their_source(self):
        nodes = self.built(Folder(self), [SAID], idea(words("files sortable")))
        q = nodes["one"]["quotes"][0]
        self.assertEqual(SAID["text"][q["at"][0]:q["at"][1]], "files sortable")

    def test_line_breaks_in_the_source_do_not_hide_quoted_words(self):
        nodes = self.built(Folder(self), [dict(SAID, text="Keep the files\nsortable.")], idea(words("files sortable")))
        self.assertEqual(nodes["one"]["quotes"][0]["words"], "files\nsortable")

    def test_statements_stand_apart_from_the_other_sources(self):
        f = Folder(self)
        f.write("a.py", "one\ntwo\nthree\n")
        nodes = self.built(f, [SAID, {"id": "code", "kind": "file", "path": "a.py", "lines": [2, 3]}], idea(words("files sortable"), words("two", "code")))
        self.assertEqual((nodes["src-ask"]["parent"], nodes["src-code"]["parent"]), ("S", "W"))

    def test_only_the_cited_lines_of_a_file_reach_the_board(self):
        f = Folder(self)
        f.write("a.py", "one\ntwo\nthree\nfour\n")
        nodes = self.built(f, [{"id": "code", "kind": "file", "path": "a.py", "lines": [2, 3]}], idea(words("two", "code")))
        self.assertEqual(nodes["src-code"]["text"], "two\nthree")

    def test_commit_is_found_by_the_words_of_its_subject(self):
        f = Folder(self)
        f.git("init", "-q")
        f.write("a.txt", "a")
        f.git("add", ".")
        f.git("commit", "-q", "-m", "feat: read both forms")
        nodes = self.built(f, [{"id": "log", "kind": "commits"}], idea(words("read both forms", "log")))
        self.assertIn("feat: read both forms", nodes["one"]["quotes"][0]["words"])

    def test_source_nothing_cites_stays_off_the_board(self):
        nodes = self.built(Folder(self), [SAID, {"id": "secret", "kind": "said", "text": "Between us only."}], idea(words("files sortable")))
        self.assertNotIn("src-secret", nodes)

    def test_saved_copy_of_a_published_text_stays_off_the_board(self):
        f = Folder(self)
        f.write("copy.txt", "The day comes last, after the month. Nobody asked for the rest of this page.")
        self.built(f, [{"id": "page", "kind": "passage", "by": "A. Writer", "url": "https://example.com/a", "gist": "Puts the day at the end.", "find": "day comes last", "copy": "copy.txt"}], idea({"src": "page"}))
        self.assertNotIn("Nobody asked", (f.out / "board.json").read_text(encoding="utf-8"))

    def test_phrase_found_in_the_saved_copy_marks_the_passage_checked(self):
        f = Folder(self)
        f.write("copy.txt", "The day comes\nlast, after the month.")
        nodes = self.built(f, [{"id": "page", "kind": "passage", "by": "A. Writer", "url": "https://example.com/a", "gist": "Puts the day at the end.", "find": "day comes last", "copy": "copy.txt"}], idea({"src": "page"}))
        self.assertTrue(nodes["src-page"]["checked"])

    def test_page_is_tied_to_the_ideas_it_shows_and_misses(self):
        f = Folder(self)
        f.write("a.html", "<h1>A</h1>")
        r = f.build([SAID], idea(words("files sortable")), idea(words("the importer"), id="two"), pages=[{"id": "a", "title": "A", "about": "One way.", "file": "a.html", "shows": ["one"], "misses": ["two"]}])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual({(x["a"], x["rel"]) for x in f.board()["links"]}, {("one", "has"), ("two", "lacks")})


class Refuses(unittest.TestCase):
    def refused(self, says, *args, folder=None, **more):
        f = folder or Folder(self)
        r = f.build(*args, **more)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(says, r.stdout)
        self.assertFalse((f.out / "board.json").exists())
        return r

    def test_idea_with_no_basis(self):
        self.refused("no basis", [SAID], {"id": "one", "title": "Sortable"})

    def test_words_the_person_did_not_say(self):
        self.refused("is not in ask", [SAID], idea(words("sort the files")))

    def test_words_that_are_only_part_of_a_word(self):
        self.refused("is not in ask", [SAID], idea(words("import")))

    def test_words_outside_the_cited_lines(self):
        f = Folder(self)
        f.write("a.py", "one\ntwo\nthree\n")
        self.refused("is not in code", [{"id": "code", "kind": "file", "path": "a.py", "lines": [2, 3]}], idea(words("one", "code")), folder=f)

    def test_words_missing_from_recorded_output(self):
        self.refused("is not in run", [{"id": "run", "kind": "record", "how": "make test", "text": "10 failures"}], idea(words("0 failures", "run")))

    def test_subject_of_no_commit(self):
        f = Folder(self)
        f.git("init", "-q")
        f.git("commit", "-q", "--allow-empty", "-m", "feat: read both forms")
        self.refused("matches no commit", [{"id": "log", "kind": "commits"}], idea(words("write both forms", "log")), folder=f)

    def test_source_that_does_not_exist(self):
        self.refused("names no source", [SAID], idea(words("files sortable", "other")))

    def test_unreadable_source_is_the_only_problem_reported_for_it(self):
        r = self.refused("cannot read gone.txt", [{"id": "run", "kind": "record", "how": "make test", "out": "gone.txt"}], idea(words("ok", "run")))
        self.assertIn("1 problem", r.stdout)

    def test_proposal_without_the_case_against_it(self):
        self.refused("the strongest case against it", [SAID], idea({"own": "recommendation"}, proposed=True, why="Fewer files."))

    def test_reading_that_names_no_source(self):
        self.refused("a reading names the source it reads", [SAID], idea({"own": "reading"}))

    def test_misspelt_field(self):
        self.refused("has no field txt", [SAID], idea(words("files sortable"), txt="more"))

    def test_title_too_long_to_read_from_far_away(self):
        self.refused("the title has 41 characters", [SAID], idea(words("files sortable"), title="x" * 41))

    def test_id_used_twice(self):
        self.refused("id one is used twice", [SAID], idea(words("files sortable")), idea(words("the importer")))

    def test_phrase_that_is_not_in_the_saved_copy(self):
        f = Folder(self)
        f.write("copy.txt", "The day comes last.")
        self.refused("is not in copy.txt", [{"id": "page", "kind": "passage", "by": "A", "url": "https://example.com/a", "gist": "Day first.", "find": "day comes first", "copy": "copy.txt"}], idea({"src": "page"}), folder=f)

    def test_paraphrase_that_reprints_the_source(self):
        f = Folder(self)
        text = "The profile fixes one order, year then month then day, with a fixed width for each of them."
        f.write("copy.txt", text)
        self.refused("paraphrase it", [{"id": "page", "kind": "passage", "by": "A", "url": "https://example.com/a", "gist": text, "copy": "copy.txt"}], idea({"src": "page"}), folder=f)

    def test_place_on_an_axis_that_does_not_exist(self):
        self.refused("at names no axis: 'who'", [SAID], idea(words("Keep the files sortable"), at={"who": "me"}))

    def test_value_that_is_not_on_the_axis(self):
        self.refused("'tuesday' is not on the axis when, which has monday, sunday", [SAID], idea(words("Keep the files sortable"), at={"when": "tuesday"}), axes=WHEN)

    def test_question_that_names_no_axis(self):
        self.refused("names no axis: 'who'", [SAID], idea(words("Keep the files sortable")), axes=WHEN, views=[{"id": "days", "title": "Who does what", "across": "who"}])

    def choice(self, says, *ideas):
        axes = dict(WHEN, must={"title": "Must", "of": [{"id": "files", "title": "Files stay"}, {"id": "import", "title": "Import runs"}]})
        aim = idea(words("Keep the files sortable"), id="aim")
        self.refused(says, [SAID], aim, *ideas, axes=axes, views=[{"id": "which", "title": "Which day", "across": "when", "down": "must", "ways": {"aim": "aim"}}])

    def test_choice_in_which_something_that_matters_comes_from_nowhere(self):
        self.choice("nothing says where 'import' on the axis must comes from", idea(words("files sortable"), at={"must": "files"}))

    def test_choice_with_an_option_no_idea_stands_for(self):
        self.choice("no idea stands for the option 'sunday'", idea(words("files sortable"), at={"must": "files"}), idea(words("the importer"), id="two", at={"must": "import"}),
                    idea({"own": "inference"}, id="mon", at={"when": "monday"}))

    def test_choice_in_which_a_cell_does_not_say_whether_the_option_holds(self):
        self.choice("idea late does not say whether monday holds there", idea(words("files sortable"), at={"must": "files"}), idea(words("the importer"), id="two", at={"must": "import"}),
                    idea({"own": "inference"}, id="late", at={"when": "monday", "must": "files"}))

    def test_link_to_no_idea(self):
        self.refused("to names no idea: 'two'", [SAID], idea(words("Keep the files sortable")), links=[{"from": "one", "to": "two"}])

    def test_page_that_is_not_there(self):
        self.refused("no file at", [SAID], idea(words("files sortable")), pages=[{"id": "a", "title": "A", "about": "One way.", "file": "gone.html"}])

    def test_page_that_lays_out_no_group(self):
        f = Folder(self)
        f.write("a.html", "<h1>A</h1>")
        self.refused("names no group", [SAID], idea(words("files sortable")), folder=f, pages=[{"id": "a", "title": "A", "about": "One way.", "file": "a.html", "group": "two"}])

    def test_page_tied_to_no_idea(self):
        f = Folder(self)
        f.write("a.html", "<h1>A</h1>")
        self.refused("names no idea", [SAID], idea(words("files sortable")), folder=f, pages=[{"id": "a", "title": "A", "about": "One way.", "file": "a.html", "shows": ["two"]}])

    def test_board_the_person_has_worked_on(self):
        f = Folder(self)
        f.build([SAID], idea(words("files sortable")))
        b = f.board()
        b["log"].append({"rev": 2, "at": "03-02 10:00", "by": "you", "say": "“Keep files sortable”: agree"})
        f.write("board/board.json", json.dumps(b))
        r = f.build([SAID], idea(words("the importer")))
        self.assertEqual((r.returncode, f.board()), (1, b))



class Introduction(unittest.TestCase):
    """The board that introduces exhibit, in docs/introduction: it cites the guide by line, and is kept as a file to download."""

    folder = SKILL.parent.parent / "docs" / "introduction"

    def holds(self, document, download):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([sys.executable, "-B", str(BUILD), str(self.folder / document), tmp + "/board"], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            built = json.loads(Path(tmp, "board", "board.json").read_text(encoding="utf-8"))["nodes"]
        kept = (self.folder / download).read_text(encoding="utf-8")
        self.assertEqual([n["key"] for n in built.values() if json.dumps(n["key"], ensure_ascii=False)[1:-1] not in kept], [])
        self.assertEqual([n["text"] for n in built.values() if json.dumps(n["text"], ensure_ascii=False)[1:-1] not in kept], [])

    def test_english_board_cites_what_stands_there_and_the_download_says_the_same(self):
        self.holds("en.json", "exhibit.html")

    def test_chinese_board_cites_what_stands_there_and_the_download_says_the_same(self):
        self.holds("zh.json", "exhibit.zh.html")

if __name__ == "__main__":
    unittest.main()
