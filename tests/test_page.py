"""The default page in a browser: what the first view holds, and how a basis and a whole statement open.

Runs when Playwright and its Chromium are installed, and is skipped otherwise.
Run from the repository root: python3 -m unittest discover tests
"""
import base64
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    from playwright.sync_api import Error, sync_playwright
except ImportError:
    sync_playwright = None

SKILL = Path(__file__).resolve().parent.parent / "skills" / "exhibit"
FOLDED = "() => document.querySelector('.s.open p.said').textContent.startsWith('\u2026')"
WHOLE = "() => document.querySelector('.s.open p.said').textContent.startsWith('Our export')"
BASIS_HEIGHTS = "() => [...document.querySelectorAll('.s')].map(e => e.getBoundingClientRect().height)"
LONG = " ".join("Sentence %d of a long message about the export file." % n for n in range(1, 13))


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class Page(unittest.TestCase):
    """A built page opened as a data: URL, as the desktop app's file pane opens a local page."""

    @classmethod
    def document(cls, folder):
        return SKILL / "example" / "exhibit.json"

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        out = Path(tmp.name) / "page.html"
        subprocess.run([sys.executable, "-B", str(SKILL / "scripts" / "build.py"), str(cls.document(Path(tmp.name))), str(out)], check=True, capture_output=True, timeout=60)
        cls.url = "data:text/html;charset=utf-8;base64," + base64.b64encode(out.read_bytes()).decode("ascii")
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        try:
            cls.browser = playwright.chromium.launch()
        except Error as e:
            raise unittest.SkipTest("Chromium for Playwright is not installed: %s" % e)
        cls.addClassCleanup(cls.browser.close)

    def open(self, width=1440):
        page = self.browser.new_page(viewport={"width": width, "height": 900})
        self.addCleanup(page.close)
        page.set_default_timeout(5000)
        page.goto(self.url)
        page.wait_for_selector(".u")
        return page


class FirstView(Page):
    def test_no_basis_is_open_before_the_reader_touches_anything(self):
        page = self.open()
        self.assertEqual(page.locator(".s.open").count(), 0)

    def test_each_source_rests_as_one_line_beside_the_text(self):
        page = self.open()
        heights = page.evaluate(BASIS_HEIGHTS)
        self.assertLess(max(heights), 1.5 * min(heights))

    def test_narrow_screen_keeps_every_basis_folded_away(self):
        page = self.open(420)
        self.assertEqual(max(page.evaluate(BASIS_HEIGHTS)), 0)

    def test_pointing_at_a_claim_opens_its_basis_around_the_cited_words(self):
        page = self.open()
        page.get_by_text("Which form does the export write?").hover()
        page.wait_for_function(FOLDED)
        self.assertEqual(page.locator(".s.open mark").inner_text(), "Pick a format")


class FoldedStatement(Page):
    def setUp(self):
        """A wide page with the statement behind "Which form does the export write?" pinned open and folded."""
        self.page = self.open()
        self.page.get_by_text("Which form does the export write?").click()
        self.page.wait_for_function(FOLDED)
        self.statement = self.page.locator(".s.open p.said")

    def test_click_on_the_statement_shows_the_whole_of_it(self):
        self.statement.click()
        self.page.wait_for_function(WHOLE)

    def test_second_click_on_the_statement_folds_it_again(self):
        self.statement.click()
        self.page.wait_for_function(WHOLE)
        self.statement.click()
        self.page.wait_for_function(FOLDED)

    def test_selecting_text_in_the_statement_leaves_it_folded(self):
        box = self.statement.bounding_box()
        self.page.mouse.move(box["x"] + 8, box["y"] + 10)
        self.page.mouse.down()
        self.page.mouse.move(box["x"] + 160, box["y"] + 10, steps=6)
        self.page.mouse.up()
        self.assertTrue(self.page.evaluate("() => String(getSelection()).length > 0"))
        self.assertTrue(self.page.evaluate(FOLDED))

    def test_control_under_the_statement_still_opens_it(self):
        self.page.locator(".s.open button.lk").click()
        self.page.wait_for_function(WHOLE)


class LongQuote(Page):
    @classmethod
    def document(cls, folder):
        label = {"t": "The message", "from": [{"own": "connective"}]}
        doc = {"sources": [{"id": "ask", "kind": "said", "text": LONG}],
               "content": {"title": [label], "sections": [{"id": "s", "title": [label], "blocks": [{"type": "quote", "src": "ask"}]}]}}
        path = folder / "exhibit.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        return path

    def test_long_statement_in_a_quote_block_rests_folded(self):
        page = self.open()
        shown = page.locator("blockquote.said").inner_text()
        self.assertTrue(shown.endswith("\u2026") and len(shown) < len(LONG) / 2, shown)

    def test_click_on_the_quote_shows_the_whole_statement(self):
        page = self.open()
        page.locator("blockquote.said").click()
        page.wait_for_function("n => document.querySelector('blockquote.said').textContent.length === n", arg=len(LONG))


if __name__ == "__main__":
    unittest.main()
