"""The exhibit build: what it accepts, what it refuses, and what reaches the page.

Run from the repository root: python3 -m unittest discover tests
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "skills" / "exhibit"
BUILD = SKILL / "scripts" / "build.py"
EXAMPLE = SKILL / "example" / "exhibit.json"

SAID = {"id": "ask", "kind": "said", "text": "Keep the files sortable and do not break the importer."}
LABEL = {"t": "Dates", "from": [{"own": "connective"}]}


def on_said(text, q):
    return {"t": text, "from": [{"src": "ask", "q": q}]}


class Folder:
    """A temporary folder holding one exhibit document and the files it names."""

    def __init__(self, case):
        tmp = tempfile.TemporaryDirectory()
        case.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.out = self.path / "out.html"

    def write(self, name, text):
        (self.path / name).write_text(text, encoding="utf-8")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.path), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"] + list(args),
                       check=True, capture_output=True, timeout=30)

    def build(self, sources, content, *args):
        self.write("exhibit.json", json.dumps({"sources": sources, "content": content}))
        return run(self.path / "exhibit.json", self.out, "--renderer", "plain", *args)

    def data(self):
        html = self.out.read_text(encoding="utf-8")
        return json.loads(re.search(r"window\.EXHIBIT=(.*?);</script>", html, re.S).group(1))


def run(document, out, *args):
    return subprocess.run([sys.executable, "-B", str(BUILD), str(document), str(out)] + list(args), capture_output=True, text=True, timeout=60)


class Accepts(unittest.TestCase):
    def test_example_builds_with_the_page_renderer(self):
        f = Folder(self)
        r = run(EXAMPLE, f.out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("window.EXHIBIT={", f.out.read_text(encoding="utf-8"))

    def test_same_document_builds_with_another_renderer(self):
        f = Folder(self)
        r = run(EXAMPLE, f.out, "--renderer", "plain")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_renderer_can_be_a_file_outside_the_skill(self):
        f = Folder(self)
        f.write("mine.html", "<script>window.EXHIBIT=/*__EXHIBIT__*/null;</script>")
        r = f.build([SAID], [on_said("The files stay sortable.", "Keep the files sortable")], "--renderer", str(f.path / "mine.html"))
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_quoted_words_are_located_for_the_renderer(self):
        f = Folder(self)
        f.build([SAID], [on_said("The files stay sortable.", "Keep the files sortable")])
        self.assertEqual(f.data()["content"][0]["from"][0]["at"], [0, 23])

    def test_line_breaks_in_the_source_do_not_hide_quoted_words(self):
        f = Folder(self)
        said = {"id": "ask", "kind": "said", "text": "Keep the files\nsortable."}
        r = f.build([said], [on_said("The files stay sortable.", "the files sortable")])
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_cited_lines_of_a_file_reach_the_page(self):
        f = Folder(self)
        f.write("notes.txt", "one\ntwo\nthree\n")
        source = {"id": "notes", "kind": "file", "path": "notes.txt", "lines": [2, 3]}
        f.build([source], [{"t": "The second line says two.", "from": [{"src": "notes", "q": "two"}]}])
        self.assertEqual(f.data()["sources"]["notes"]["text"], "two\nthree")

    def test_commits_are_read_from_the_repository(self):
        f = Folder(self)
        f.git("init", "-q")
        f.write("a.txt", "a")
        f.git("add", "a.txt")
        f.git("commit", "-q", "-m", "feat: add the first file")
        source = {"id": "log", "kind": "commits"}
        f.build([source], [{"t": "The first file went in.", "from": [{"src": "log", "q": "add the first file"}]}])
        self.assertEqual(f.data()["sources"]["log"]["commits"][0]["s"], "feat: add the first file")

    def test_recommendation_may_take_its_reasons_from_the_block_it_is_in(self):
        f = Folder(self)
        block = {"what": [{"t": "Use the ISO form.", "from": [{"own": "recommendation"}]}], "why": [on_said("The files stay sortable.", "Keep the files sortable")]}
        r = f.build([SAID], [block])
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_unreadable_source_is_the_only_problem_reported_for_it(self):
        f = Folder(self)
        source = {"id": "notes", "kind": "file", "path": "missing.txt", "lines": [1, 1]}
        r = f.build([source], [{"t": "It says one.", "from": [{"src": "notes", "q": "one"}]}])
        self.assertIn("1 problem, nothing written", r.stdout)

    def test_markup_in_cited_text_cannot_end_the_page_data(self):
        f = Folder(self)
        said = {"id": "ask", "kind": "said", "text": "Why does <!--<script> break the page?"}
        f.build([said], [on_said("A comment that opens a script breaks it.", "<!--<script>")])
        self.assertNotIn("<!--<script>", f.out.read_text(encoding="utf-8"))

    def test_source_nothing_cites_stays_off_the_page(self):
        f = Folder(self)
        private = {"id": "aside", "kind": "said", "text": "Something said in passing."}
        f.build([SAID, private], [on_said("The files stay sortable.", "Keep the files sortable")])
        self.assertNotIn("aside", f.data()["sources"])

    def test_saved_copy_of_a_published_text_stays_off_the_page(self):
        f = Folder(self)
        f.write("copy.txt", "A date is written year first so that text order is time order.")
        source = {"id": "p", "kind": "passage", "by": "A Body", "url": "https://example.com/p", "gist": "Year-first dates sort as text.", "find": "text order is time order", "copy": "copy.txt"}
        f.build([source], [{"t": "Year-first dates sort as text.", "from": [{"src": "p"}]}])
        self.assertNotIn("A date is written year first", f.out.read_text(encoding="utf-8"))

    def test_key_found_in_the_saved_copy_marks_the_passage_checked(self):
        f = Folder(self)
        f.write("copy.txt", "A date is written year first so that text order is time order.")
        source = {"id": "p", "kind": "passage", "by": "A Body", "url": "https://example.com/p", "gist": "Year-first dates sort as text.", "find": "text order is time order", "copy": "copy.txt"}
        f.build([source], [{"t": "Year-first dates sort as text.", "from": [{"src": "p"}]}])
        self.assertTrue(f.data()["sources"]["p"]["checked"])


class Refuses(unittest.TestCase):
    def refused(self, result, folder, words):
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(words, result.stdout)
        self.assertFalse(folder.out.exists())

    def test_sentence_with_no_basis(self):
        f = Folder(self)
        r = f.build([SAID], [on_said("The files stay sortable.", "Keep the files sortable"), {"t": "Everyone prefers this format."}])
        self.refused(r, f, "no basis")

    def test_sentence_with_an_empty_basis(self):
        f = Folder(self)
        r = f.build([SAID], [{"t": "Everyone prefers this format.", "from": []}])
        self.refused(r, f, "no basis")

    def test_words_the_person_did_not_say(self):
        f = Folder(self)
        r = f.build([SAID], [on_said("The files stay sortable.", "Keep the files tidy")])
        self.refused(r, f, "is not in ask")

    def test_words_outside_the_cited_lines(self):
        f = Folder(self)
        f.write("notes.txt", "one\ntwo\nthree\n")
        source = {"id": "notes", "kind": "file", "path": "notes.txt", "lines": [1, 1]}
        r = f.build([source], [{"t": "It says three.", "from": [{"src": "notes", "q": "three"}]}])
        self.refused(r, f, "is not in notes")

    def test_words_missing_from_recorded_output(self):
        f = Folder(self)
        source = {"id": "run", "kind": "record", "how": "make test", "text": "Ran 4 tests\nFAILED (failures=1)"}
        r = f.build([source], [{"t": "The tests pass.", "from": [{"src": "run", "q": "OK"}]}])
        self.refused(r, f, "is not in run")

    def test_subject_of_no_commit(self):
        f = Folder(self)
        f.git("init", "-q")
        f.write("a.txt", "a")
        f.git("add", "a.txt")
        f.git("commit", "-q", "-m", "feat: add the first file")
        r = f.build([{"id": "log", "kind": "commits"}], [{"t": "The bug is fixed.", "from": [{"src": "log", "q": "fix the bug"}]}])
        self.refused(r, f, "matches no commit")

    def test_source_that_does_not_exist(self):
        f = Folder(self)
        r = f.build([SAID], [{"t": "The files stay sortable.", "from": [{"src": "memo", "q": "sortable"}]}])
        self.refused(r, f, "names no source")

    def test_text_outside_a_unit(self):
        f = Folder(self)
        r = f.build([SAID], {"heading": "Why this format is the best one", "body": [LABEL]})
        self.refused(r, f, "text outside a unit")

    def test_recommendation_without_reasons(self):
        f = Folder(self)
        r = f.build([SAID], [{"t": "Use the ISO form.", "from": [{"own": "recommendation"}]}])
        self.refused(r, f, "shows its reasons")

    def test_reading_that_names_no_source(self):
        f = Folder(self)
        r = f.build([SAID], [{"t": "They mean the nightly run.", "from": [{"own": "reading"}]}])
        self.refused(r, f, "names the source it reads")

    def test_key_that_is_not_in_the_saved_copy(self):
        f = Folder(self)
        f.write("copy.txt", "A date is written year first.")
        source = {"id": "p", "kind": "passage", "by": "A Body", "url": "https://example.com/p", "gist": "Year-first dates sort as text.", "find": "month first", "copy": "copy.txt"}
        r = f.build([source], [{"t": "Year-first dates sort as text.", "from": [{"src": "p"}]}])
        self.refused(r, f, "is not in copy.txt")

    def test_paraphrase_that_reprints_the_source(self):
        f = Folder(self)
        line = "Because the largest unit comes first and every field has a fixed width, sorting works."
        f.write("copy.txt", line)
        source = {"id": "p", "kind": "passage", "by": "A Body", "url": "https://example.com/p", "gist": line, "copy": "copy.txt"}
        r = f.build([source], [{"t": "Year-first dates sort as text.", "from": [{"src": "p"}]}])
        self.refused(r, f, "paraphrase it")

    def test_page_over_the_size_limit(self):
        f = Folder(self)
        r = f.build([SAID], [on_said("The files stay sortable.", "Keep the files sortable")], "--limit", "500")
        self.refused(r, f, "the limit is 500")

    def test_block_the_renderer_does_not_draw(self):
        f = Folder(self)
        f.write("exhibit.json", json.dumps({"sources": [SAID], "content": {"title": [LABEL], "sections": [{"id": "s", "title": [LABEL], "blocks": [{"type": "mindmap", "units": [LABEL]}]}]}}))
        r = run(f.path / "exhibit.json", f.out)
        self.refused(r, f, "does not draw the block types: mindmap")

    def test_key_the_renderer_does_not_read(self):
        f = Folder(self)
        f.write("exhibit.json", json.dumps({"sources": [SAID], "content": {"title": [LABEL], "sections": [{"id": "s", "title": [LABEL], "blocks": [{"type": "para", "text": [LABEL]}]}]}}))
        r = run(f.path / "exhibit.json", f.out)
        self.refused(r, f, "does not draw the keys: text")

    def test_quote_that_is_only_part_of_a_word_or_number(self):
        f = Folder(self)
        source = {"id": "run", "kind": "record", "how": "make test", "text": "Ran 12 tests\n10 failures"}
        r = f.build([source], [{"t": "No test failed.", "from": [{"src": "run", "q": "0 failures"}]}])
        self.refused(r, f, "is not in run")

    def test_key_too_short_to_mark_one_place(self):
        f = Folder(self)
        f.write("copy.txt", "A date is written year first.")
        source = {"id": "p", "kind": "passage", "by": "A Body", "url": "https://example.com/p", "gist": "Year-first dates sort as text.", "find": "a", "copy": "copy.txt"}
        r = f.build([source], [{"t": "Year-first dates sort as text.", "from": [{"src": "p"}]}])
        self.refused(r, f, "find is 1 characters")

    def test_recommendation_whose_only_reason_is_a_label(self):
        f = Folder(self)
        r = f.build([SAID], [{"t": "Use the ISO form.", "from": [{"own": "recommendation"}], "why": [LABEL]}])
        self.refused(r, f, "shows its reasons")

    def test_line_number_past_the_last_line(self):
        f = Folder(self)
        f.write("notes.txt", "one\ntwo\n")
        source = {"id": "notes", "kind": "file", "path": "notes.txt", "lines": [3, 3]}
        r = f.build([source], [{"t": "There is a third line.", "from": [{"src": "notes"}]}])
        self.refused(r, f, "within the 2 lines")

    def test_output_folder_that_does_not_exist(self):
        f = Folder(self)
        f.out = f.path / "missing" / "out.html"
        r = f.build([SAID], [on_said("The files stay sortable.", "Keep the files sortable")])
        self.refused(r, f, "cannot write")

    def test_renderer_that_needs_storage(self):
        f = Folder(self)
        f.write("mine.html", "<script>window.EXHIBIT=/*__EXHIBIT__*/null;localStorage.x=1;</script>")
        r = f.build([SAID], [on_said("The files stay sortable.", "Keep the files sortable")], "--renderer", str(f.path / "mine.html"))
        self.refused(r, f, "uses localStorage")


if __name__ == "__main__":
    unittest.main()
