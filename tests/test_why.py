"""docs/why.md quotes the entry skill rule by rule; this holds the two together.

Run from the repository root: python3 -m unittest discover tests
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = (ROOT / "skills" / "awase" / "SKILL.md").read_text(encoding="utf-8").split("\n---\n", 1)[1]
WHY = (ROOT / "docs" / "why.md").read_text(encoding="utf-8")
RULE = re.compile(r"((?:^>.*\n)+)\n- Why: (.+)\n- From: (.+)\n- Tested: (.+)\n", re.M)


def words(text):
    return " ".join(text.split())


class Why(unittest.TestCase):
    maxDiff = None

    def test_quotes_every_rule_of_the_skill_word_for_word(self):
        quoted = " ".join(re.sub(r"^> ?", "", m.group(1), flags=re.M) for m in RULE.finditer(WHY))
        rules = re.sub(r"^## .+$", "", SKILL, flags=re.M)
        self.assertEqual(words(quoted), words(rules))

    def test_keeps_the_sections_of_the_skill(self):
        sections = re.findall(r"^## (.+)$", WHY, re.M)
        self.assertEqual(sections, ["Opening"] + re.findall(r"^## (.+)$", SKILL, re.M))

    def test_gives_every_quoted_rule_a_reason_a_source_and_a_test(self):
        self.assertEqual(len(RULE.findall(WHY)), len(re.findall(r"(?:^>.*\n)+", WHY, re.M)))

    def test_states_how_many_rules_it_holds(self):
        self.assertIn(f"{len(RULE.findall(WHY))} rules:", WHY)


if __name__ == "__main__":
    unittest.main()
