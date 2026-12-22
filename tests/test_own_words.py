"""The comparison of a deliverable with the person's words: what it lists, what it leaves out, what it refuses.

Run from the repository root: python3 -m unittest discover tests
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "review" / "scripts" / "own_words.py"


def typed(text):
    return {"type": "user", "timestamp": "2026-01-05T09:00:00Z", "origin": {"kind": "human"}, "message": {"content": text}}


class OwnWords(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def write(self, name, text):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return str(path)

    def session(self, *entries):
        return self.write("session.jsonl", "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries))

    def run_on(self, *args, stdin=None, env=None):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], input=stdin, capture_output=True, text=True, encoding="utf-8",
                              timeout=30, env={**os.environ, "PYTHONUTF8": "1", **(env or {})})

    def compare(self, said, made, name="page.md"):
        done = self.run_on("--from", self.write("said.txt", said), self.write(name, made))
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def test_lists_a_repeated_stretch_with_its_line_and_the_message(self):
        out = self.compare("现在团队核心都是独立开发者和开源项目贡献者，然后风格更技术一点", "# 关于\n\n我们都是独立开发者和开源项目贡献者。")
        self.assertIn("page.md:3", out)
        self.assertIn("in the deliverable: 都是独立开发者和开源项目贡献者", out)
        self.assertIn("现在团队核心", out)

    def test_lists_four_english_words_whatever_their_case(self):
        self.assertIn("Room To Breathe Everywhere", self.compare("i want room to breathe everywhere please", "Room To Breathe Everywhere"))

    def test_leaves_out_a_short_term(self):
        self.assertIn("0 repeated stretches", self.compare("给独立开发者看的", "独立开发者的工具"))

    def test_leaves_out_a_version_number(self):
        self.assertIn("0 repeated stretches", self.compare("看看 awase 0.3.0 吧", "awase 0.3.0"))

    def test_leaves_out_an_address_both_name(self):
        address = "https://example.com/one/two/three/four/five"
        self.assertIn("0 repeated stretches", self.compare("照着 " + address, "See " + address))

    def test_sees_through_punctuation_and_tags(self):
        self.assertIn("1 repeated stretch,", self.compare("把做东西的过程拍给你看", '<h1>把做东西，<br class="wide">的过程拍给你看</h1>', "page.html"))

    def test_reads_the_text_of_an_image(self):
        self.assertIn("1 repeated stretch,", self.compare("一艘活的小船停在海边", '<img src="a.png" alt="一艘活的小船停在海边">', "page.html"))

    def test_reads_what_the_person_wrote_as_an_answer_and_not_the_option_they_picked(self):
        session = self.session({"type": "user", "toolUseResult": {
            "questions": [{"options": [{"label": "Keep the current colloquial tone"}]}],
            "answers": {"Tone?": "Keep the current colloquial tone", "Who?": ["核心都是独立开发者和贡献者"]}}, "message": {"content": []}})
        out = self.run_on("--from", session, self.write("page.md", "Keep the current colloquial tone\n核心都是独立开发者和贡献者")).stdout
        self.assertIn("核心都是独立开发者和贡献者", out)
        self.assertNotIn("in the deliverable: Keep", out)

    def test_reads_a_message_typed_while_the_agent_was_working(self):
        session = self.session({"type": "attachment", "attachment": {"type": "queued_command", "origin": {"kind": "human"}, "prompt": "把做东西的过程拍给你看"}})
        self.assertIn("1 repeated stretch,", self.run_on("--from", session, self.write("page.md", "把做东西的过程拍给你看")).stdout)

    def test_leaves_out_what_the_host_and_other_agents_wrote(self):
        session = self.session(typed("好的 <system-reminder>把做东西的过程拍给你看</system-reminder>"),
                               {**typed("把做东西的过程拍给你看"), "origin": {"kind": "peer"}})
        self.assertIn("0 repeated stretches", self.run_on("--from", session, self.write("page.md", "把做东西的过程拍给你看")).stdout)

    def test_reads_a_session_without_origin_marks(self):
        plain = {"type": "user", "message": {"content": "把做东西的过程拍给你看"}}
        self.assertIn("1 repeated stretch,", self.run_on("--from", self.session(plain), self.write("page.md", "把做东西的过程拍给你看")).stdout)

    def test_reads_a_session_that_is_still_being_written(self):
        session = self.session(typed("把做东西的过程拍给你看"))
        with open(session, "a", encoding="utf-8") as f:
            f.write('{"type": "user", "mess')
        self.assertIn("1 repeated stretch,", self.run_on("--from", session, self.write("page.md", "把做东西的过程拍给你看")).stdout)

    def test_finds_the_session_it_runs_in(self):
        self.write("projects/some-project/abc.jsonl", json.dumps(typed("把做东西的过程拍给你看"), ensure_ascii=False) + "\n")
        done = self.run_on("-", stdin="把做东西的过程拍给你看", env={"CLAUDE_CONFIG_DIR": str(self.dir), "CLAUDE_CODE_SESSION_ID": "abc"})
        self.assertIn("1 repeated stretch,", done.stdout, done.stderr)

    def test_refuses_a_source_that_holds_no_words_of_the_person(self):
        done = self.run_on("--from", self.session({"type": "system"}), self.write("page.md", "text"))
        self.assertEqual(done.returncode, 2)
        self.assertIn("found nothing the person wrote", done.stderr)

    def test_refuses_a_deliverable_that_is_not_text(self):
        (self.dir / "page.docx").write_bytes(b"PK\x03\x04\xff\xfe")
        done = self.run_on("--from", self.write("said.txt", "把做东西的过程拍给你看"), str(self.dir / "page.docx"))
        self.assertEqual(done.returncode, 2)
        self.assertIn("convert it to text", done.stderr)


if __name__ == "__main__":
    unittest.main()
