"""The board in docs/introduction cites this repository by line; this holds the words to their lines.

Run from the repository root: python3 -m unittest discover tests
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def bases(ideas):
    for idea in ideas:
        yield from idea["from"]
        yield from bases(idea.get("ideas", []))


class Introduction(unittest.TestCase):
    def assertCited(self, name):
        document = json.loads((ROOT / "docs" / "introduction" / name).read_text(encoding="utf-8"))
        cited = {}
        for s in document["sources"]:
            if s["kind"] == "file":
                first, last = s["lines"] if isinstance(s["lines"], list) else (s["lines"], s["lines"])
                cited[s["id"]] = "\n".join((ROOT / s["path"]).read_text(encoding="utf-8").splitlines()[first - 1:last])
        quotes = [(b["src"], b["q"]) for g in document["groups"] for b in bases(g["ideas"]) if b.get("src") in cited]
        self.assertEqual([q for q in quotes if q[1] not in cited[q[0]]], [])

    def test_english_board_cites_what_stands_there(self):
        self.assertCited("en.json")

    def test_chinese_board_cites_what_stands_there(self):
        self.assertCited("zh.json")


if __name__ == "__main__":
    unittest.main()
