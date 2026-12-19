"""The default page in a browser: how a folded statement opens and closes.

Runs when Playwright and its Chromium are installed, and is skipped otherwise.
Run from the repository root: python3 -m unittest discover tests
"""
import base64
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


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class FoldedStatement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        out = Path(tmp.name) / "example.html"
        subprocess.run([sys.executable, "-B", str(SKILL / "scripts" / "build.py"), str(SKILL / "example" / "exhibit.json"), str(out)], check=True, capture_output=True, timeout=60)
        # The desktop app's file pane opens a local page as a data: URL, so the test does too.
        cls.url = "data:text/html;charset=utf-8;base64," + base64.b64encode(out.read_bytes()).decode("ascii")
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        try:
            cls.browser = playwright.chromium.launch()
        except Error as e:
            raise unittest.SkipTest("Chromium for Playwright is not installed: %s" % e)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        """A wide page with the statement behind "Which form does the export write?" pinned open and folded."""
        self.page = self.browser.new_page(viewport={"width": 1440, "height": 900})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.page.goto(self.url)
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


if __name__ == "__main__":
    unittest.main()
