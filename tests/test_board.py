"""A board in use: the agent's commands, what the server lets through, and what a person does in the browser.

The browser tests run when Playwright and its Chromium are installed, and are skipped otherwise.
Run from the repository root: python3 -m unittest discover tests
"""
import base64
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    from playwright.sync_api import Error, expect, sync_playwright
except ImportError:
    sync_playwright = None

SKILL = Path(__file__).resolve().parent.parent / "skills" / "exhibit"
SCRIPT = SKILL / "scripts" / "board.py"
HANDOVER = {"ops": [], "say": "please look at what I changed", "by": "you", "waiting": True}


def agree(idea):
    return {"ops": [{"op": "set", "id": idea, "fields": {"verdict": "agree"}}], "say": "“%s”: agree" % idea, "by": "you"}


class Case(unittest.TestCase):
    """Each test works on a board of its own, built from the example."""

    example = SKILL / "example" / "exhibit.json"

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.built = Path(tmp.name) / "board"
        os.environ["EXHIBIT_HOME"] = str(Path(tmp.name) / "home")  # the list of this machine's boards stays out of it
        subprocess.run([sys.executable, "-B", str(SKILL / "scripts" / "build.py"), str(cls.example), str(cls.built)], check=True, capture_output=True, timeout=120)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "board"
        shutil.copytree(self.built, self.folder)

    def serve(self, command="serve", port="0"):
        server = subprocess.Popen([sys.executable, "-B", str(SCRIPT), command, str(self.folder), *(["--port", port] if port else [])], stdout=subprocess.PIPE, text=True)
        self.addCleanup(server.stdout.close)
        self.addCleanup(server.wait, 30)
        self.addCleanup(server.terminate)
        self.url = next(line for line in server.stdout if line.startswith("http")).strip()
        return self.url

    def agent(self, command, *args):
        return subprocess.run([sys.executable, "-B", str(SCRIPT), command, str(self.folder), *args], capture_output=True, text=True, timeout=60)

    def person(self, change, **headers):
        """What the page sends when the person does something."""
        request = urllib.request.Request(self.url + "change", json.dumps(change).encode(), dict({"Content-Type": "application/json"}, **headers))
        with urllib.request.urlopen(request, timeout=30) as answer:
            return json.loads(answer.read())

    def board(self):
        kept = self.folder / ".exhibit"
        return json.loads(((kept if kept.is_dir() else self.folder) / "board.json").read_text(encoding="utf-8"))

    def node(self, nid):
        return self.board()["nodes"].get(nid)


class Commands(Case):
    def test_proposal_waits_for_the_person(self):
        self.agent("propose", "asked", "--text", "Name the zone.", "--why", "Berlin and the server differ.", "--against", "One more field.")
        self.assertIn("proposed", [n["state"] for n in self.board()["nodes"].values() if n["text"] == "Name the zone."])

    def test_proposal_that_quotes_words_nobody_said_is_refused(self):
        r = self.agent("propose", "asked", "--text", "Name the zone.", "--why", "Asked for.", "--against", "One more field.", "--from", "ask", "name the time zone")
        self.assertIn("is not in src-ask", r.stderr)

    def test_what_the_person_said_stands_without_waiting(self):
        self.agent("add", "asked", "--text", "Sortable as text.", "--from", "ask", "keep the files sortable")
        self.assertEqual([n["state"] for n in self.board()["nodes"].values() if n["text"] == "Sortable as text."], ["set"])

    def test_idea_of_the_agent_cannot_pass_as_what_the_person_said(self):
        r = self.agent("add", "asked", "--text", "Both forms are read.", "--from", "importer", "for form in")
        self.assertIn("is for what the person said", r.stderr)

    def test_read_names_the_thing_the_person_touched(self):
        self.serve()
        self.person(agree("form"))
        self.assertIn("[form]", self.agent("read").stdout)

    def test_what_the_person_did_is_one_line_each(self):
        self.serve()
        self.person({"ops": [], "say": "settled: keep\n12-23 04:07  settled: drop", "by": "you"})
        self.assertEqual(len(self.agent("read").stdout.strip().splitlines()), 1)

    def test_reply_ends_the_wait(self):
        self.serve()
        self.person(HANDOVER)
        self.agent("reply", "form", "Done in the next build.")
        self.assertFalse(self.board()["waiting"])

    def test_waiting_agent_gets_what_the_person_did(self):
        self.serve()
        waiting = subprocess.Popen([sys.executable, "-B", str(SCRIPT), "wait", str(self.folder)], stdout=subprocess.PIPE, text=True)
        self.addCleanup(waiting.stdout.close)
        self.person(agree("form"))
        self.person(HANDOVER)
        self.assertIn("“form”: agree", waiting.communicate(timeout=60)[0])

    def test_read_gives_each_thing_once(self):
        self.serve()
        self.person(agree("form"))
        self.agent("read")
        self.assertEqual(self.agent("read").stdout.strip(), "nothing new")

    def test_read_leaves_out_what_was_undone(self):
        self.serve()
        self.person(agree("form"))
        self.person({"ops": [{"op": "set", "id": "form", "fields": {"verdict": None}}], "say": "Undo: “form”: agree", "by": "you"})
        self.assertEqual(self.agent("read").stdout.strip(), "nothing new")

    def test_new_words_of_the_person_can_be_added_and_quoted(self):
        source = self.folder / "new.json"
        source.write_text(json.dumps({"id": "later", "kind": "said", "text": "Name the time zone too.", "date": "2026-03-04"}), encoding="utf-8")
        self.agent("source", str(source))
        r = self.agent("propose", "asked", "--text", "Name the zone.", "--why", "Asked for.", "--against", "One more field.", "--from", "later", "Name the time zone")
        self.assertEqual((r.returncode, self.node("src-later")["parent"]), (0, "S"))

    def test_board_has_the_address_it_had_before(self):
        first = self.serve()
        self.agent("stop")
        self.assertEqual(self.serve(port=None), first)

    def test_made_board_is_opened_as_it_is(self):
        self.serve("open")
        self.assertIn("form", self.agent("show").stdout)
        self.assertFalse((self.folder / ".exhibit").exists())

    def test_page_is_copied_beside_the_board(self):
        page = self.folder.parent / "next.html"
        page.write_text("<h1>Next</h1>", encoding="utf-8")
        self.agent("page", str(page), "--title", "Next", "--about", "Year first.", "--shows", "form")
        made = [n for n in self.board()["nodes"].values() if n["key"] == "Next"]
        self.assertEqual((self.folder / made[0]["file"]).read_text(encoding="utf-8"), "<h1>Next</h1>")

    def test_second_server_for_a_board_points_at_the_first(self):
        self.serve()
        self.assertIn("already open at " + self.url, self.agent("serve").stdout)

    def test_exported_file_leaves_out_where_the_board_was_built(self):
        self.agent("export", str(self.folder.parent / "one.html"))
        self.assertNotIn(str(SKILL.parent), (self.folder.parent / "one.html").read_text(encoding="utf-8"))


    def test_board_that_names_a_file_outside_its_folder_is_not_exported(self):
        (self.folder.parent / "private.json").write_text("{}", encoding="utf-8")
        b = self.board()
        b["nodes"]["forms"]["file"] = "works/../../private.json"
        (self.folder / "board.json").write_text(json.dumps(b), encoding="utf-8")
        self.agent("export", str(self.folder.parent / "one.html"))
        self.assertFalse((self.folder.parent / "one.html").exists())


    def test_question_about_an_idea_that_is_not_there_is_refused(self):
        view = self.folder / "view.json"
        view.write_text(json.dumps({"view": {"id": "risk", "title": "Risk", "across": "chance"}, "axes": {"chance": {"title": "Chance", "of": [{"id": "low", "title": "Low"}, {"id": "high", "title": "High"}]}}, "at": {"nobody": {"chance": "low"}}}), encoding="utf-8")
        self.assertIn("names no idea on the board", self.agent("view", str(view)).stdout)


class Server(Case):
    def status(self, path, **headers):
        try:
            with urllib.request.urlopen(urllib.request.Request(self.url + path, headers=headers), timeout=30) as answer:
                return answer.status
        except urllib.error.HTTPError as e:
            e.close()
            return e.code

    def test_page_of_another_site_cannot_change_the_board(self):
        self.serve()
        with self.assertRaises(urllib.error.HTTPError) as refused:
            self.person(agree("form"), Origin="https://example.com")
        refused.exception.close()
        self.assertEqual(refused.exception.code, 403)

    def test_page_in_a_frame_cannot_change_the_board(self):
        self.serve()
        with self.assertRaises(urllib.error.HTTPError) as refused:
            self.person(agree("form"), Origin="null")
        refused.exception.close()
        self.assertEqual(refused.exception.code, 403)

    def test_name_that_points_at_this_machine_from_elsewhere_is_refused(self):
        self.serve()
        self.assertEqual(self.status("", Host="example.com"), 403)

    def test_files_outside_the_works_folder_are_not_served(self):
        self.serve()
        self.assertEqual(self.status("works/%2e%2e/board.json"), 404)


OVERLAPS = """() => { const e = [...document.querySelectorAll('.n:not([hidden])')], r = e.map(x => x.getBoundingClientRect()), o = [];
  e.forEach((a, i) => e.slice(i + 1).forEach((b, k) => { const p = r[i], q = r[i + 1 + k];
    if (Math.min(p.right, q.right) - Math.max(p.left, q.left) > 1 && Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top) > 1) o.push(a.dataset.id + ' ' + b.dataset.id); }));
  return o; }"""


# Words that a line runs over or behind: each line is walked along in small steps and held against every line of text.
STRUCK = """() => { const z = new DOMMatrix(getComputedStyle(document.getElementById('world')).transform).a, words = [], hit = new Set();
  document.querySelectorAll('.n:not([hidden]), .sign, .lab.word').forEach(e => { const all = document.createTreeWalker(e, NodeFilter.SHOW_TEXT); for (let t = all.nextNode(); t; t = all.nextNode()) { const r = document.createRange(); r.selectNodeContents(t);
    if (t.data.trim()) for (const q of r.getClientRects()) if (q.width > 2) words.push([q.left + 1, q.top + 4 * z, q.right - 1, q.bottom - 4 * z, t.data.slice(0, 20)]); } });
  document.querySelectorAll('#over path[data-way]').forEach(p => { const m = p.getScreenCTM(), n = p.getTotalLength();
    for (let j = 0; j <= n; j += 5) { const q = p.getPointAtLength(j), x = q.x * m.a + m.e, y = q.y * m.d + m.f; words.forEach(r => { if (x > r[0] && x < r[2] && y > r[1] && y < r[3]) hit.add(p.dataset.way + ' over ' + r[4]); }); } });
  return [...hit]; }"""


class Browser(Case):
    """A board opened in a browser."""

    view = ""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        try:
            cls.browser = playwright.chromium.launch()
        except Error as e:
            raise unittest.SkipTest("Chromium for Playwright is not installed: %s" % e)
        cls.addClassCleanup(cls.browser.close)

    def open(self, url=None, reduced_motion="reduce", size=(1440, 900), **device):
        page = self.browser.new_page(viewport={"width": size[0], "height": size[1]}, reduced_motion=reduced_motion, **device)
        self.addCleanup(page.close)
        page.set_default_timeout(20000)
        page.goto((url or self.serve()) + self.view)
        page.wait_for_selector(".idea, .work")
        return page

    def thing(self, page, nid):
        return page.locator('.n[data-id="%s"]' % nid)

    def drag(self, page, nid, x, y):
        b = self.thing(page, nid).bounding_box()
        page.mouse.move(b["x"] + 14, b["y"] + 7)
        page.mouse.down()
        page.mouse.move(x, y, steps=6)
        page.mouse.up()

    def column(self, parent):
        return sorted((n for n in self.board()["nodes"].values() if n["parent"] == parent and not n.get("off")), key=lambda n: n["order"])

    def read_at_full_size(self, page):
        """Brings the top left of the board into view at 100%."""
        page.locator("#pct").click()
        page.mouse.move(700, 450)
        page.mouse.wheel(-3000, -3000)
        page.wait_for_function("() => new DOMMatrix(getComputedStyle(document.getElementById('world')).transform).a === 1")

    def aside(self, page, nid):
        """Drops an idea in the open, below everything."""
        page.locator("#fit").click()
        self.drag(page, nid, 1250, 600)

    def saved(self, page):
        """Waits until the server has everything the page did."""
        page.wait_for_function("() => !Object.keys(localStorage).some(k => k.startsWith('exhibit '))")


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class InTheBrowser(Browser):
    """Everything at once: the words and sources in a zone of their own, and what was made of them."""

    def test_everything_is_on_the_board_without_opening_anything(self):
        page = self.open()
        board = self.board()["nodes"]
        for nid, n in board.items():
            if n["kind"] in ("idea", "source", "group", "page"):
                with self.subTest(nid):
                    expect(self.thing(page, nid)).to_be_visible()
        expect(self.thing(page, "src-ask")).to_contain_text(board["src-ask"]["text"])
        expect(self.thing(page, "warn")).to_contain_text(board["warn"]["why"])
        expect(self.thing(page, "warn")).to_contain_text(board["warn"]["against"])

    def test_board_opens_at_the_size_for_reading_where_the_words_end_and_the_ideas_begin(self):
        url = self.serve()
        for size in ((1440, 900), (820, 900), (390, 844)):
            with self.subTest(size):
                page = self.open(url, size=size)
                self.assertGreaterEqual(page.evaluate("() => new DOMMatrix(getComputedStyle(document.getElementById('world')).transform).a"), .94)
                expect(self.thing(page, "one-way")).to_be_in_viewport()

    def test_whole_board_can_be_seen_at_once(self):
        page = self.open()
        page.keyboard.press("f")
        self.assertTrue(page.evaluate("() => [...document.querySelectorAll('.n:not([hidden])')].every(e => { const r = e.getBoundingClientRect(); return r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight; })"))

    def test_picking_out_an_idea_moves_and_covers_nothing(self):
        page = self.open()
        where = "() => [...document.querySelectorAll('.n:not([hidden])')].map(e => { const r = e.getBoundingClientRect(); return [e.dataset.id, Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; })"
        before = page.evaluate(where)
        self.thing(page, "one-way").click()
        expect(page.locator("#dock")).to_be_visible()
        self.assertEqual(page.evaluate(where), before)
        self.assertEqual(page.evaluate(OVERLAPS), [])

    def test_words_and_the_idea_that_rests_on_them_have_the_same_number(self):
        page = self.open()
        number = self.thing(page, "release").locator(".ref").first.inner_text()
        words = page.locator('.said mark[data-no="%s"]' % number)
        expect(words).to_have_text(next(q["words"] for q in self.node("release")["quotes"]))

    def test_picked_out_idea_marks_the_words_it_rests_on(self):
        page = self.open()
        self.thing(page, "one-way").click()
        expect(page.locator("mark.on")).to_have_text(["Pick a format nobody can misread"])

    def test_number_leads_to_the_words(self):
        page = self.open(size=(820, 900))
        self.thing(page, "one-way").locator(".ref").first.click()
        expect(page.locator("mark.on").first).to_be_in_viewport(ratio=.99)

    def test_line_picked_out_can_be_changed_from_the_bar(self):
        page = self.open()
        self.agent("add", "form", "--title", "Year first", "--from", "ruling", "Year first looks right")
        new = next(n["id"] for n in self.board()["nodes"].values() if n["key"] == "Year first")
        page.keyboard.press("f")
        self.thing(page, new).click(button="right")
        page.get_by_role("menuitem", name="Join it to something").click()
        self.thing(page, "sorts").click()
        self.saved(page)
        page.evaluate("id => document.querySelector(`.hit[data-l='${id}']`).dispatchEvent(new MouseEvent('click', {bubbles: true}))", new + "-sorts")
        page.locator("#dock").get_by_role("button", name="but").click()
        self.saved(page)
        self.assertEqual([x["rel"] for x in self.board()["links"] if x["id"] == new + "-sorts"], ["but"])

    def test_column_headings_do_not_stand_over_an_open_page(self):
        page = self.open()
        self.thing(page, "forms").get_by_role("button", name="Open").click()
        expect(page.locator(".live")).to_have_count(1)
        self.assertEqual(page.locator(".col:visible").count(), 0)

    def test_idea_dropped_near_others_takes_its_place_among_them(self):
        page = self.open()
        page.keyboard.press("f")
        b = self.thing(page, "form").bounding_box()
        self.drag(page, "nightly", b["x"] + 14, b["y"])
        expect(page.locator("#undo")).to_be_enabled()
        self.saved(page)
        self.assertEqual(self.node("nightly")["parent"], "next")

    def test_side_on_which_an_idea_is_dropped_says_what_it_does(self):
        url = self.serve()
        for side, joins in (("right", "so"), ("left", "because"), ("below", "but")):
            with self.subTest(side):
                page = self.open(url)
                page.keyboard.press("f")
                b, z = self.thing(page, "form").bounding_box(), page.evaluate("() => new DOMMatrix(getComputedStyle(document.getElementById('world')).transform).a")
                at = {"right": (b["x"] + b["width"] + 62 * z, b["y"]), "left": (b["x"] - 176 * z, b["y"]), "below": (b["x"] + 28 * z, b["y"] + b["height"] + 40 * z)}[side]
                self.drag(page, "sorts", at[0] + 14, at[1] + 7)
                self.saved(page)
                self.assertEqual((self.node("sorts")["parent"], self.node("sorts").get("rel")), ("form", joins))
                page.keyboard.press("ControlOrMeta+z")
                self.saved(page)

    def test_idea_dropped_in_the_open_rests_there_and_covers_nothing(self):
        page = self.open()
        self.aside(page, "nightly")
        expect(self.thing(page, "nightly")).to_contain_class("loose")
        self.assertEqual(page.evaluate(OVERLAPS), [])

    def test_browser_finds_words_anywhere_on_the_board(self):
        page = self.open(size=(820, 900))
        page.evaluate("() => document.querySelector('[data-id=warn]').scrollIntoView()")
        expect(self.thing(page, "warn")).to_be_in_viewport()

    def test_drag_given_up_with_escape_changes_nothing(self):
        page = self.open()
        before = self.board()
        b = self.thing(page, "one-way").bounding_box()
        page.mouse.move(b["x"] + 14, b["y"] + 7)
        page.mouse.down()
        page.mouse.move(b["x"] + 14, b["y"] + 200, steps=6)
        page.keyboard.press("Escape")
        page.mouse.up()
        expect(page.locator(".idea.sel")).to_have_count(0)
        self.saved(page)
        self.assertEqual(self.board(), before)

    def test_group_is_moved_with_its_ideas_by_its_heading(self):
        page = self.open()
        page.keyboard.press("f")
        before = [n["id"] for n in self.column("G")]
        ideas = [n["id"] for n in self.column(before[0])]
        end = self.thing(page, before[-1]).bounding_box()
        self.drag(page, before[0], end["x"] + 14, end["y"] + 200)
        self.saved(page)
        self.assertEqual([n["id"] for n in self.column("G")][-1], before[0])
        self.assertEqual([n["id"] for n in self.column(before[0])], ideas)

    def test_board_let_go_in_motion_runs_on(self):
        page = self.open(reduced_motion="no-preference")
        self.read_at_full_size(page)
        spot = page.evaluate("() => { for (let x = 200; x < 1200; x += 20) for (let y = 500; y < 760; y += 20) if (document.elementFromPoint(x, y).id === 'view') return [x, y]; }")
        where = "() => new DOMMatrix(getComputedStyle(document.getElementById('world')).transform).e"
        page.clock.install(time=0)
        page.clock.pause_at(1000)
        page.mouse.move(*spot)
        page.mouse.down()
        for i in range(1, 7):
            page.mouse.move(spot[0] - i * 20, spot[1])
            page.clock.run_for(16)
        page.mouse.up()
        let_go = page.evaluate(where)
        page.clock.run_for(400)
        self.assertLess(page.evaluate(where), let_go - 5)

    def test_idea_set_aside_can_be_put_back_where_it_came_from(self):
        page = self.open()
        self.aside(page, "nightly")
        self.thing(page, "nightly").click()
        page.get_by_role("button", name="Back to “What the date has to do”").click()
        self.saved(page)
        self.assertEqual(self.node("nightly")["parent"], "asked")

    def test_undo_brings_back_an_idea_with_its_lines(self):
        page = self.open()
        before = self.board()["links"]
        self.thing(page, "sorts").click()
        page.get_by_role("button", name="Take off").click()
        page.locator("#undo").click()
        expect(self.thing(page, "sorts")).to_be_visible()
        self.saved(page)
        self.assertCountEqual([x["id"] for x in self.board()["links"]], [x["id"] for x in before])

    def test_double_click_opens_title_and_text_for_writing(self):
        page = self.open()
        b = self.thing(page, "one-way").bounding_box()
        page.mouse.dblclick(b["x"] + 40, b["y"] + 12)
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.type("Write the year first")
        page.keyboard.press("Enter")
        self.saved(page)
        self.assertEqual(self.node("one-way")["key"], "Write the year first")

    def test_idea_given_up_while_writing_is_as_it_was(self):
        page = self.open()
        b = self.thing(page, "one-way").bounding_box()
        page.mouse.dblclick(b["x"] + 40, b["y"] + 12)
        expect(self.thing(page, "one-way").locator("[contenteditable]")).not_to_have_count(0)
        page.keyboard.press("Escape")
        expect(self.thing(page, "one-way").locator("[contenteditable]")).to_have_count(0)

    def test_words_picked_from_a_statement_become_an_idea_that_points_at_them(self):
        page = self.open()
        self.thing(page, "src-ruling").click()
        page.evaluate("() => { const t = document.querySelector('[data-id=src-ruling] mark').firstChild, r = document.createRange(); r.setStart(t, 0); r.setEnd(t, 10); getSelection().removeAllRanges(); getSelection().addRange(r); }")
        page.locator("#take").click()
        expect(page.locator(".idea.sel")).to_contain_text("Year first")
        self.saved(page)
        self.assertEqual([n["quotes"][0]["words"] for n in self.board()["nodes"].values() if n["kind"] == "idea" and n["by"] == "you"], ["Year first"])

    def test_answer_appears_where_the_question_was_asked(self):
        page = self.open()
        self.thing(page, "form").click()
        page.get_by_label("Say something to the agent").fill("From which release?")
        page.keyboard.press("Enter")
        self.saved(page)
        self.agent("reply", "form", "From the next one.")
        expect(self.thing(page, "form")).to_contain_text("From the next one.")

    def test_line_half_typed_stays_when_the_agent_changes_the_board(self):
        page = self.open()
        self.thing(page, "form").click()
        page.get_by_label("Say something to the agent").fill("Wait, I mean")
        self.agent("propose", "form", "--title", "Name the zone", "--text", "Add it.", "--why", "Offices differ.", "--against", "One more field.")
        expect(page.get_by_text("Name the zone").first).to_be_visible()
        expect(page.get_by_label("Say something to the agent")).to_have_value("Wait, I mean")

    def test_other_wording_from_the_agent_replaces_mine_when_i_take_it(self):
        page = self.open()
        self.agent("revise", "form", "--title", "Write year, month, day", "--why", "Says the order.")
        self.thing(page, "form").click()
        page.get_by_role("button", name="Take it").click()
        self.saved(page)
        self.assertEqual(self.node("form")["key"], "Write year, month, day")

    def test_other_basis_from_the_agent_replaces_the_old_one_and_my_no(self):
        page = self.open()
        self.thing(page, "one-way").click()
        page.get_by_role("button", name="No", exact=True).click()
        self.saved(page)
        self.agent("revise", "one-way", "--text", "Berlin misread it.", "--from", "ask", "the Berlin office reads that as the third of April", "--why", "That is all you know.")
        page.get_by_role("button", name="Take it").click()
        self.saved(page)
        idea = self.node("one-way")
        self.assertEqual(([q["src"] for q in idea["quotes"]], idea.get("verdict"), idea.get("own")), (["src-ask"], None, None))

    def test_board_is_back_when_a_page_is_closed(self):
        page = self.open()
        self.thing(page, "forms").get_by_role("button", name="Open").click()
        expect(page.locator(".live")).to_have_count(1)
        page.keyboard.press("Escape")
        expect(self.thing(page, "one-way")).to_be_visible()
        expect(self.thing(page, "S")).to_be_visible()

    def test_agent_looking_at_the_board_leaves_no_trace(self):
        self.serve()
        self.agent("reply", "form", "Done.")
        before = self.board()
        page = self.open(self.url + "?look")
        self.thing(page, "form").click()
        page.get_by_role("button", name="Agree", exact=True).click()
        self.saved(page)
        self.assertEqual(self.board(), before)

    def test_page_opens_in_place_and_closes_with_escape_from_inside(self):
        page = self.open()
        self.thing(page, "forms").get_by_role("button", name="Open").click()
        page.frame_locator(".live iframe").get_by_role("button", name="Sort as text").click()
        page.keyboard.press("Escape")
        expect(page.locator(".live")).to_have_count(0)

    def put_page(self, body, *args):
        """A page of the agent's on the board. Returns its id."""
        file = self.folder.parent / "choice.html"
        file.write_text(body, encoding="utf-8")
        self.agent("page", str(file), "--title", "Pick a form", "--about", "One choice.", *args)
        return next(n["id"] for n in self.board()["nodes"].values() if n["key"] == "Pick a form")

    def test_what_is_settled_in_a_page_comes_back_to_the_board_and_to_the_page(self):
        self.serve()
        nid = self.put_page("""<button onclick="parent.postMessage({board:'choice',text:'Year first',data:{form:'iso'}},'*')">Year first</button><p></p>
<script>addEventListener("message",function(e){document.querySelector("p").textContent="was "+e.data.data.form});parent.postMessage({board:"ready"},"*")</script>""")
        page = self.open(self.url)
        self.thing(page, nid).get_by_role("button", name="Open").click()
        page.frame_locator('[data-id="%s"] iframe' % nid).get_by_role("button", name="Year first").click()
        expect(page.locator("#tell")).to_contain_text("Year first")
        page.get_by_role("button", name="Hand this to the agent").click()
        expect(self.thing(page, nid).locator(".result")).to_contain_text("Year first")
        self.saved(page)
        self.assertIn("settled in “Pick a form”: Year first", self.agent("read").stdout)
        again = self.open(self.url)
        expect(again.frame_locator('[data-id="%s"] iframe' % nid).get_by_text("was iso")).to_be_attached()

    def test_page_cannot_settle_anything_by_itself(self):
        self.serve()
        nid = self.put_page("""<script>parent.postMessage({board:"choice",text:"I agree"},"*")</script>""")
        page = self.open(self.url)
        self.thing(page, nid).get_by_role("button", name="Open").click()
        expect(page.locator("#tell")).to_contain_text("I agree")
        page.get_by_role("button", name="Close it").click()
        self.saved(page)
        self.assertIsNone(self.node(nid).get("result"))

    def test_words_to_hand_over_hold_still_under_the_pointer(self):
        self.serve()
        nid = self.put_page("""<script>parent.postMessage({board:"choice",text:"Keep it"},"*");addEventListener("message",function(){});function swap(){parent.postMessage({board:"choice",text:"Drop it"},"*")}</script>""")
        page = self.open(self.url)
        self.thing(page, nid).get_by_role("button", name="Open").click()
        page.get_by_role("button", name="Hand this to the agent").hover()
        inside = next(f for f in page.frames if nid in f.url)
        inside.evaluate("swap()")
        inside.evaluate("() => new Promise(requestAnimationFrame)")
        page.get_by_role("button", name="Hand this to the agent").click()
        self.saved(page)
        self.assertEqual(self.node(nid)["result"]["text"], "Keep it")

    def test_page_cannot_leave_for_another_address(self):
        self.serve()
        self.put_page("""<script>location.href="http://127.0.0.1:9/"</script>""")
        page = self.browser.new_page(viewport={"width": 1440, "height": 900})
        self.addCleanup(page.close)
        with page.expect_console_message(lambda m: "frame-src" in m.text, timeout=20000):
            page.goto(self.url)

    def test_heading_opens_the_page_that_lays_out_its_group(self):
        self.serve()
        nid = self.put_page("<p>One choice</p>", "--group", "asked")
        page = self.open(self.url)
        self.thing(page, "asked").get_by_role("button", name="Open “Pick a form”").click()
        expect(page.locator(".work.live")).to_have_attribute("data-id", nid)

    def test_board_in_chinese_speaks_chinese(self):
        b = self.board()
        b["lang"] = "zh"
        (self.folder / "board.json").write_text(json.dumps(b), encoding="utf-8")
        expect(self.open().locator("#handover")).to_have_text("让 agent 看一眼")

    def test_exported_file_gives_the_changes_as_text(self):
        out = self.folder.parent / "one.html"
        self.agent("export", str(out))
        page = self.open("data:text/html;charset=utf-8;base64," + base64.b64encode(out.read_bytes()).decode("ascii"))
        self.thing(page, "form").click()
        page.get_by_role("button", name="Agree", exact=True).click()
        page.get_by_role("button", name="Copy my changes").click()
        expect(page.locator("#copybox textarea")).to_have_value("“Write 2026-03-04”: agree")

    def test_exported_file_holds_its_pages(self):
        out = self.folder.parent / "one.html"
        self.agent("export", str(out))
        page = self.open("data:text/html;charset=utf-8;base64," + base64.b64encode(out.read_bytes()).decode("ascii"))
        expect(page.frame_locator(".work iframe").get_by_role("button", name="Sort as text")).to_be_attached()

    def test_change_made_without_a_connection_is_handed_in_when_it_is_back(self):
        page = self.open()
        page.context.set_offline(True)
        self.thing(page, "form").click()
        page.keyboard.press("y")
        expect(page.locator("#state")).to_contain_text("1 changes wait here")
        page.context.set_offline(False)
        expect(page.locator("#state")).not_to_contain_text("Not connected")
        self.saved(page)
        self.assertEqual(self.node("form")["verdict"], "agree")

    def test_change_made_without_a_connection_survives_closing_the_page(self):
        page = self.open()
        page.route("**/change", lambda route: route.abort())
        self.thing(page, "form").click()
        page.keyboard.press("y")
        expect(page.locator("#state")).to_contain_text("wait here")
        page.unroute("**/change")
        page.reload()
        expect(self.thing(page, "form")).to_contain_text("✓")
        expect(page.locator("#state")).not_to_contain_text("Not connected")
        self.saved(page)
        self.assertEqual(self.node("form")["verdict"], "agree")

    def test_what_was_undone_can_be_done_again(self):
        page = self.open()
        self.thing(page, "form").click()
        page.keyboard.press("y")
        page.keyboard.press("ControlOrMeta+z")
        page.keyboard.press("ControlOrMeta+Shift+z")
        self.saved(page)
        self.assertEqual(self.node("form")["verdict"], "agree")

    def test_idea_is_found_by_its_words(self):
        page = self.open()
        page.keyboard.press("/")
        page.keyboard.type("falls back")
        page.keyboard.press("Enter")
        expect(page.locator(".idea.sel")).to_have_attribute("data-id", "nightly")

    def test_walk_goes_from_the_first_idea_to_the_next(self):
        page = self.open()
        page.keyboard.press("w")
        expect(page.locator(".idea.sel")).to_have_attribute("data-id", "one-way")
        page.keyboard.press("Space")
        expect(page.locator(".idea.sel")).to_have_attribute("data-id", "sorts")

    def test_idea_taken_off_comes_back_from_the_bar(self):
        page = self.open()
        self.thing(page, "form").click()
        page.keyboard.press("Backspace")
        page.locator("#tell").get_by_role("button", name="Undo").click()
        expect(self.thing(page, "form")).to_be_visible()


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class AnotherQuestion(Browser):
    """A question that cuts across the groups: the same ideas, placed by what is asked."""

    view = "#where"

    example = SKILL / "example" / "birthday" / "exhibit.json"

    def setUp(self):
        super().setUp()
        b = self.board()  # with the lake house in another group, no group answers the question by itself
        b["nodes"]["lake"]["parent"] = "fixed"
        (self.folder / "board.json").write_text(json.dumps(b), encoding="utf-8")

    def ask(self, page, number, view):
        page.keyboard.press(str(number))
        expect(page.locator("#ask-" + view)).to_have_attribute("aria-selected", "true")

    def table(self, page):
        self.ask(page, 2, "where")
        page.get_by_role("button", name="As a table").click()

    def test_options_stand_side_by_side(self):
        page = self.open()
        self.table(page)
        lake, eat = self.thing(page, "lake-ros").bounding_box(), self.thing(page, "eat-ros").bounding_box()
        self.assertAlmostEqual(lake["y"], eat["y"], delta=2)
        self.assertGreater(eat["x"], lake["x"] + lake["width"])

    def test_ideas_the_question_does_not_use_stand_below_it(self):
        page = self.open()
        self.table(page)
        expect(self.thing(page, "surprise")).to_be_visible()
        self.assertGreater(self.thing(page, "surprise").bounding_box()["y"], self.thing(page, "eat-cost").bounding_box()["y"])

    def test_nothing_overlaps_in_a_picture(self):
        page = self.open()
        self.assertEqual(page.evaluate(OVERLAPS), [])
        self.table(page)
        self.assertEqual(page.evaluate(OVERLAPS), [])

    def test_card_dropped_in_another_cell_takes_its_value(self):
        page = self.open()
        self.table(page)
        to = self.thing(page, "home-cost").bounding_box()
        self.drag(page, "eat-ros", to["x"] + 40, to["y"] + 10)
        self.saved(page)
        self.assertEqual(self.node("eat-ros")["at"], {"place": "home", "care": "cost"})

    def test_card_is_moved_to_the_next_column_from_the_keyboard(self):
        page = self.open()
        self.table(page)
        self.thing(page, "lake-ros").focus()
        page.keyboard.press("Alt+ArrowRight")
        self.saved(page)
        self.assertEqual(self.node("lake-ros")["at"]["place"], "eat")

    def test_agent_reads_where_a_card_went(self):
        page = self.open()
        self.table(page)
        self.thing(page, "lake-ros").focus()
        page.keyboard.press("Alt+ArrowRight")
        self.saved(page)
        self.assertIn("moved “14 steps, no ramp” from “Lake house”, “Aunt Ros gets in” to “Restaurant in town”, “Aunt Ros gets in”", self.agent("read").stdout)

    def test_words_and_sources_stand_beside_every_question(self):
        page = self.open()
        self.table(page)
        expect(self.thing(page, "src-talk")).to_be_visible()
        expect(self.thing(page, "src-lake")).to_be_visible()

    def test_question_the_agent_adds_appears_beside_the_others(self):
        page = self.open()
        view = self.folder / "view.json"
        view.write_text(json.dumps({"view": {"id": "risk", "title": "What could go wrong", "across": "chance"}, "axes": {"chance": {"title": "How likely", "of": [{"id": "low", "title": "Unlikely"}, {"id": "high", "title": "Likely"}]}},
                                    "at": {"garden": {"chance": "high"}, "train": {"chance": "low"}, "surprise": {"chance": "high"}}}), encoding="utf-8")
        self.agent("view", str(view))
        page.locator("#tell").get_by_role("button", name="Go").click()
        expect(page.locator("#ask-risk")).to_have_attribute("aria-selected", "true")
        expect(self.thing(page, "garden")).to_be_visible()

    def test_question_typed_on_the_board_reaches_the_agent(self):
        page = self.open()
        page.keyboard.press("/")
        page.keyboard.type("what could go wrong")
        page.keyboard.press("Enter")
        self.saved(page)
        self.assertIn("laid out for the question: what could go wrong", self.agent("read").stdout)

    def test_idea_picked_out_stays_so_under_another_question(self):
        page = self.open()
        self.table(page)
        self.thing(page, "lake-calm").click()
        page.locator("#ask-tree").click()
        expect(page.locator(".idea.sel")).to_have_attribute("data-id", "lake-calm")



@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class Ways(Browser):
    """A choice, drawn in the area of its group: each option runs through everything that matters."""

    example = SKILL / "example" / "birthday" / "exhibit.json"

    def says(self, page, option, words):
        expect(self.thing(page, option)).to_have_attribute("aria-description", words)

    def test_option_says_where_it_does_not_hold(self):
        page = self.open()
        self.says(page, "lake", "does not hold: Everyone can come, Aunt Ros gets in, What it costs; holds: No fuss")

    def test_person_changes_what_holds(self):
        page = self.open()
        self.thing(page, "rush").click()
        page.get_by_role("button", name="holds", exact=True).click()
        self.says(page, "eat", "holds: Everyone can come, No fuss, Aunt Ros gets in, What it costs")
        self.saved(page)
        self.assertIn("“Eat and go”: holds", self.agent("read").stdout)

    def test_idea_the_person_says_no_to_does_not_count(self):
        page = self.open()
        self.thing(page, "rush").focus()
        page.keyboard.press("n")
        self.says(page, "eat", "not known yet: No fuss; holds: Everyone can come, Aunt Ros gets in, What it costs")

    def test_what_matters_falls_away_when_the_person_says_no_to_where_it_comes_from(self):
        page = self.open()
        self.thing(page, "money").focus()
        page.keyboard.press("n")
        self.says(page, "lake", "does not hold: Everyone can come, Aunt Ros gets in; holds: No fuss")

    def test_empty_cell_is_not_known_and_can_be_filled(self):
        page = self.open()
        self.thing(page, "s-home").focus()
        page.keyboard.press("Delete")
        self.says(page, "garden", "not known yet: Aunt Ros gets in; holds: Everyone can come, No fuss, What it costs")
        page.get_by_role("button", name="not looked at").click()
        page.keyboard.type("One low step")
        page.keyboard.press("Enter")
        self.saved(page)
        self.assertEqual(next(n for n in self.board()["nodes"].values() if n["text"] == "One low step")["at"], {"place": "home", "care": "ros"})

    def test_kept_option_is_the_chosen_one(self):
        page = self.open()
        self.thing(page, "garden").focus()
        page.keyboard.press("y")
        self.saved(page)
        self.assertEqual((self.node("garden")["state"], self.node("garden")["verdict"]), ("set", "agree"))
        self.assertIn("chose “Dad's garden”", self.agent("read").stdout)

    def test_choosing_another_option_lets_go_of_the_first(self):
        page = self.open()
        for option in ("eat", "garden"):
            self.thing(page, option).focus()
            page.keyboard.press("y")
        self.saved(page)
        self.assertEqual((self.node("eat").get("verdict"), self.node("garden")["verdict"]), (None, "agree"))
        page.keyboard.press("ControlOrMeta+z")
        expect(self.thing(page, "eat")).to_contain_text("✓")

    def test_option_cannot_be_dropped_in_a_cell(self):
        page = self.open()
        page.keyboard.press("f")
        cell, before = self.thing(page, "home-all").bounding_box(), self.node("lake")["at"]
        self.drag(page, "lake", cell["x"] + 20, cell["y"] + 5)
        self.saved(page)
        self.assertEqual(self.node("lake")["at"], before)

    def test_line_of_an_option_goes_on_to_what_it_leads_to(self):
        page = self.open()
        rain, cost = self.thing(page, "rain").bounding_box(), self.thing(page, "home-cost").bounding_box()
        self.assertGreater(rain["x"], cost["x"] + cost["width"])

    def test_suggestion_about_an_option_stands_below_it(self):
        b = self.board()
        b["nodes"]["summer"]["at"] = {"place": "lake"}
        (self.folder / "board.json").write_text(json.dumps(b), encoding="utf-8")
        page = self.open()
        lake, summer = self.thing(page, "lake").bounding_box(), self.thing(page, "summer").bounding_box()
        self.assertGreaterEqual(summer["y"], lake["y"] + lake["height"])

    def test_waiting_idea_that_is_not_in_the_ways_shows_at_the_first_press(self):
        url = self.serve()
        for size in ((1440, 900), (390, 844)):
            with self.subTest(size):
                page = self.open(url, size=size)
                page.keyboard.press("j")
                page.keyboard.press("j")
                expect(self.thing(page, "summer")).to_be_visible()
                expect(self.thing(page, "summer")).to_contain_class("sel")

    def test_bars_do_not_cover_one_another_on_a_phone(self):
        page = self.open(size=(390, 844))
        self.thing(page, "money").focus()
        page.keyboard.press("n")
        tools, top = page.locator("#tools").bounding_box(), page.locator("#top").bounding_box()
        self.assertLessEqual(tools["x"] + tools["width"], top["x"])

    def test_idea_moved_to_another_cell_no_longer_says_whether_it_holds(self):
        page = self.open()
        self.thing(page, "eat-ros").focus()
        page.keyboard.press("Alt+ArrowRight")
        self.saved(page)
        self.assertEqual((self.node("eat-ros")["at"]["care"], self.node("eat-ros").get("holds")), ("cost", None))

    def test_idea_dropped_in_a_cell_stands_there(self):
        page = self.open()
        page.keyboard.press("f")
        cell = self.thing(page, "home-all").bounding_box()
        self.drag(page, "ask", cell["x"] + 20, cell["y"] + 5)
        self.saved(page)
        self.assertEqual(self.node("ask")["at"], {"place": "home", "care": "all"})

    def test_nothing_overlaps_at_any_width(self):
        url = self.serve()
        for size in ((1440, 900), (820, 900), (390, 844)):
            with self.subTest(size):
                page = self.open(url, size=size)
                self.assertEqual(page.evaluate(OVERLAPS), [])

    def test_what_matters_is_tied_to_the_idea_it_comes_from(self):
        page = self.open()
        self.thing(page, "ros").click()
        expect(self.thing(page, "src-talk").locator("mark.on")).to_have_text("Ros can't do stairs any more")

    def test_table_and_back(self):
        page = self.open()
        lake = self.thing(page, "lake")
        self.thing(page, "where").click(button="right")
        page.get_by_role("menuitem", name="As a table").click()
        self.assertLess(self.thing(page, "lake").bounding_box()["y"], self.thing(page, "lake-all").bounding_box()["y"])
        self.assertAlmostEqual(lake.bounding_box()["x"], self.thing(page, "lake-all").bounding_box()["x"], delta=12)
        self.thing(page, "where").click(button="right")
        page.get_by_role("menuitem", name="As ways").click()
        self.assertGreater(self.thing(page, "lake-all").bounding_box()["x"], lake.bounding_box()["x"] + 60)

    def test_agent_says_what_holds_now(self):
        page = self.open()
        self.thing(page, "money").focus()
        page.keyboard.press("Delete")
        self.thing(page, "eat-ros").focus()
        page.keyboard.press("Alt+ArrowRight")
        self.saved(page)
        news = self.folder / "news.json"
        news.write_text(json.dumps({"view": "where", "holds": {"s-home": "yes"}}), encoding="utf-8")
        self.agent("view", str(news))
        self.says(page, "garden", "holds: Everyone can come, No fuss, Aunt Ros gets in, What it costs")
        self.assertIn("brought “Where to have it” up to date", self.board()["log"][-1]["say"])


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class Tree(Browser):
    """The thinking: where an idea stands follows from what it does to the one it goes on from."""

    example = SKILL / "example" / "birthday" / "exhibit.json"

    def menu(self, page, nid, item):
        self.thing(page, nid).click(button="right")
        page.get_by_role("menuitem", name=item).click()

    def written(self, text):
        return next(n for n in self.board()["nodes"].values() if n["text"] == text)

    def box(self, page, nid):
        return self.thing(page, nid).bounding_box()

    def test_each_idea_stands_where_what_it_does_puts_it(self):
        page = self.open()
        self.assertGreater(self.box(page, "ten")["x"], self.box(page, "all")["x"], "what follows is to the right")
        self.assertLess(self.box(page, "free")["x"], self.box(page, "all")["x"], "what carries it is to the left")
        self.assertGreater(self.box(page, "four")["y"], self.box(page, "free")["y"], "what speaks against it is below")
        self.assertAlmostEqual(self.box(page, "nospeech")["x"], self.box(page, "leave")["x"], delta=1, msg="what belongs to it is a list")

    def lit(self, page):
        return set(page.evaluate("() => [...document.querySelectorAll('.lit')].map(e => e.dataset.id)"))

    def test_picked_out_idea_shows_its_chain_from_the_words_to_the_question(self):
        page = self.open()
        self.thing(page, "free").click()
        self.assertLessEqual({"src-talk", "free", "all", "ten", "want"}, self.lit(page), "what it rests on and all that follows from it")
        self.assertLessEqual({"four", "notsmall"}, self.lit(page), "what speaks against it and against what follows")
        self.assertFalse({"surprise", "ask", "money"} & self.lit(page), "what only stands beside it")

    def test_chain_shows_the_question_at_which_it_begins(self):
        page = self.open()
        self.thing(page, "hide").click()
        self.assertLessEqual({"surprise", "want", "fuss", "dadsaid"}, self.lit(page))
        self.assertNotIn("all", self.lit(page))

    def test_chain_holds_while_the_pointer_and_the_board_move(self):
        page = self.open()
        lines = "() => [...document.querySelectorAll('#over path[data-held]')].map(p => p.dataset.held).sort()"
        self.thing(page, "free").click()
        lit, held = self.lit(page), page.evaluate(lines)
        self.assertIn("t|free", held)
        self.thing(page, "money").hover()
        page.wait_for_function("() => document.querySelector('#over path[data-way=\"q|money|0\"]')")  # the pointer adds the lines of what it rests on
        page.mouse.wheel(60, 80)
        self.assertEqual((self.lit(page), page.evaluate(lines)), (lit, held))
        page.keyboard.press("Escape")
        self.assertEqual((self.lit(page), page.evaluate(lines)), (set(), []))

    def test_picked_out_line_shows_what_leads_to_it_and_what_follows(self):
        page = self.open()
        page.keyboard.press("f")
        page.evaluate("() => document.querySelector('.hit[data-l$=\"aim\"][data-l^=\"all\"]').dispatchEvent(new MouseEvent('click', {bubbles: true}))")
        self.assertLessEqual({"free", "all", "aim", "want"}, self.lit(page))
        self.assertNotIn("ten", self.lit(page))
        page.keyboard.press("Escape")
        self.assertEqual(self.lit(page), set())

    def test_no_line_runs_through_words(self):
        page = self.open()
        self.assertEqual(page.evaluate(STRUCK), [])
        for k, nid in enumerate(("all", "tomout", "album", "s-home", "want")):
            with self.subTest(nid):
                self.thing(page, nid).dispatch_event("click", {"clientX": 40 * k})
                self.assertEqual(page.evaluate(STRUCK), [])
                page.keyboard.press("Escape")

    def test_whole_chain_comes_into_the_window_and_back(self):
        page = self.open(size=(1000, 800))
        self.thing(page, "ten").click()
        where = "() => document.getElementById('world').style.transform"
        before = page.evaluate(where)
        page.keyboard.press("c")
        for nid in self.lit(page) - {"src-talk", "src-chat"}:
            expect(self.thing(page, nid)).to_be_in_viewport(ratio=.99)
        page.keyboard.press("c")
        self.assertEqual(page.evaluate(where), before)

    def test_other_word_puts_an_idea_on_the_other_side(self):
        page = self.open()
        self.thing(page, "ten").click(button="right")
        page.get_by_role("menuitem", name="To the one it goes on from because").click()
        self.saved(page)
        self.assertEqual(self.node("ten")["rel"], "because")
        self.assertLess(self.box(page, "ten")["x"], self.box(page, "all")["x"])

    def test_board_without_words_is_not_given_any_by_dragging(self):
        b = self.board()
        for n in b["nodes"].values():
            n.pop("rel", None)
        (self.folder / "board.json").write_text(json.dumps(b), encoding="utf-8")
        page = self.open()
        self.thing(page, "ros").click(button="right")
        page.get_by_role("menuitem", name="Add ←").click()
        page.keyboard.type("Ask her")
        page.keyboard.press("Enter")
        page.keyboard.press("Escape")
        page.keyboard.press("f")
        to, z = self.thing(page, "steps").bounding_box(), page.evaluate("() => new DOMMatrix(getComputedStyle(document.getElementById('world')).transform).a")
        self.drag(page, "ask", to["x"] + to["width"] + 62 * z + 14, to["y"] + 7)
        self.saved(page)
        self.assertEqual((self.node("ask")["parent"], self.written("Ask her")["side"]), ("steps", "left"))
        self.assertEqual([n["id"] for n in self.board()["nodes"].values() if n.get("rel")], [])

    def test_idea_in_a_group_follows_the_one_before_it(self):
        b = self.board()
        b["nodes"]["surprise"]["rel"] = "but"
        (self.folder / "board.json").write_text(json.dumps(b), encoding="utf-8")
        page = self.open()
        self.assertGreater(self.box(page, "surprise")["y"], self.box(page, "all")["y"])
        self.assertAlmostEqual(self.box(page, "surprise")["x"], self.box(page, "all")["x"], delta=40)

    def test_question_with_axes_is_drawn_in_the_area_of_its_group(self):
        page = self.open()
        expect(page.locator("#asks button")).to_have_count(0)
        ask, tell = self.box(page, "d-ask"), self.box(page, "d-tell")
        self.assertAlmostEqual(ask["y"], tell["y"], delta=2)
        self.assertGreater(tell["x"], ask["x"] + ask["width"])

    def test_nothing_overlaps_whatever_the_ideas_do(self):
        joins = ["so", "because", "but", "or", "and", None]
        for turn in range(3):
            with self.subTest(turn):
                self.folder = self.folder.parent / ("turn%d" % turn)
                shutil.copytree(self.built, self.folder)
                b = self.board()
                for k, n in enumerate(sorted((n for n in b["nodes"].values() if n["kind"] == "idea"), key=lambda n: n["id"])):
                    n["rel"] = joins[(k * 5 + turn * k) % 6]
                (self.folder / "board.json").write_text(json.dumps(b), encoding="utf-8")
                self.assertEqual(self.open().evaluate(OVERLAPS), [])

    def test_idea_added_against_another_faces_it_from_below(self):
        page = self.open()
        self.menu(page, "ros", "Add but")
        page.keyboard.type("Could two of us carry her?")
        page.keyboard.press("Enter")
        self.saved(page)
        new = self.written("Could two of us carry her?")
        self.assertEqual((new["parent"], new["rel"]), ("ros", "but"))
        self.assertGreater(self.box(page, new["id"])["y"], self.box(page, "ros")["y"])

    def test_tab_goes_on_from_an_idea(self):
        page = self.open()
        self.thing(page, "money").focus()
        page.keyboard.press("Tab")
        page.keyboard.type("Share the cost")
        page.keyboard.press("Enter")
        self.saved(page)
        self.assertEqual(self.written("Share the cost")["parent"], "money")

    def test_branch_dropped_at_the_end_of_an_idea_goes_on_from_it(self):
        page = self.open()
        page.keyboard.press("f")
        to, z = self.thing(page, "steps").bounding_box(), page.evaluate("() => new DOMMatrix(getComputedStyle(document.getElementById('world')).transform).a")
        self.drag(page, "ask", to["x"] + to["width"] + 62 * z + 14, to["y"] + 7)
        self.saved(page)
        self.assertEqual((self.node("ask")["parent"], self.node("ask")["rel"]), ("steps", "so"))

    def test_two_far_ideas_are_joined_from_the_menu(self):
        page = self.open()
        page.keyboard.press("f")
        self.menu(page, "money", "Join it to something")
        self.thing(page, "eat-cost").click()
        self.saved(page)
        self.assertIn(("money", "eat-cost"), [(x["a"], x["b"]) for x in self.board()["links"]])

    def test_agent_is_asked_to_think_on_from_an_idea(self):
        page = self.open()
        self.menu(page, "fuss", "Ask the agent go on")
        self.saved(page)
        self.assertIn("asks you to think on from “That is a fuss”  [fuss]", self.agent("read").stdout)

    def test_outline_pasted_under_an_idea_becomes_its_branch(self):
        page = self.open()
        self.thing(page, "money").focus()
        page.evaluate("() => { const d = new DataTransfer(); d.setData('text/plain', '- one\\n  - two\\n- three'); document.activeElement.dispatchEvent(new ClipboardEvent('paste', {clipboardData: d, bubbles: true, cancelable: true})); }")
        self.saved(page)
        self.assertEqual((self.written("one")["parent"], self.written("two")["parent"]), ("money", self.written("one")["id"]))

    def test_menu_opens_on_the_focused_idea_from_the_keyboard(self):
        page = self.open()
        self.thing(page, "money").focus()
        page.keyboard.press("Shift+F10")
        expect(page.locator("#menu button").first).to_be_focused()

    def test_selected_text_keeps_the_menu_of_the_browser(self):
        page = self.open()
        self.thing(page, "money").click()
        page.locator("#dock textarea").click(button="right")
        expect(page.locator("#menu")).to_be_hidden()


class Row(Case):
    """Two boards in one folder, open at one address."""

    def setUp(self):
        super().setUp()
        self.top = self.folder.parent / "set"
        self.one, self.two = (self.top / n / "board" for n in ("first", "second"))
        for f, title in ((self.one, "First"), (self.two, "Second")):
            shutil.copytree(self.built, f)
            b = json.loads((f / "board.json").read_text(encoding="utf-8"))
            b["title"] = title
            (f / "board.json").write_text(json.dumps(b), encoding="utf-8")

    def serve(self, folder=None):
        folder = folder or self.top
        server = subprocess.Popen([sys.executable, "-B", str(SCRIPT), "serve", str(folder), "--port", "0"], stdout=subprocess.PIPE, text=True)
        self.addCleanup(server.stdout.close)
        self.addCleanup(server.wait, 30)
        self.addCleanup(server.terminate)
        url = server.stdout.readline().strip()
        for _ in range(2 if folder == self.top else 0):
            server.stdout.readline()
        return url

    def run_(self, *args):
        return subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, args)], capture_output=True, text=True, timeout=60)

    def post(self, url, value):
        with urllib.request.urlopen(urllib.request.Request(url, json.dumps(value).encode(), {"Content-Type": "application/json"}), timeout=20) as r:
            return json.loads(r.read())

    def get(self, url):
        with urllib.request.urlopen(url, timeout=20) as r:
            return json.loads(r.read())

    def kept(self, folder):
        return json.loads((folder / "board.json").read_text(encoding="utf-8"))

    def row(self, url):
        return [b["name"] for b in self.get(url + "first/board")["boards"]]

    def change(self, folder, nodes, without=()):
        """Changes a board before it is opened."""
        b = self.kept(folder)
        b["nodes"] = {k: dict(n, **nodes.get(k, {})) for k, n in b["nodes"].items() if k not in without}
        b["nodes"].update({k: dict({"id": k, "kind": "idea", "text": "", "by": "agent", "state": "set", "quotes": [], "why": "", "talk": []}, **n) for k, n in nodes.items() if k not in b["nodes"]})
        b["links"] = [x for x in b["links"] if x["a"] in b["nodes"] and x["b"] in b["nodes"]]
        (folder / "board.json").write_text(json.dumps(b), encoding="utf-8")

    def eventually(self, what, seconds=20):
        end = threading.Event()
        for _ in range(seconds * 10):
            if what():
                return
            end.wait(.1)
        self.fail("it did not happen")


class Together(Row):
    """What one server does for several boards."""

    def test_change_on_one_board_stays_on_that_board(self):
        url = self.serve()
        before = self.kept(self.two)
        self.post(url + "first/change", agree("one-way"))
        self.assertEqual(self.kept(self.one)["nodes"]["one-way"]["verdict"], "agree")
        self.assertEqual(self.kept(self.two), before)

    def test_command_reaches_the_board_it_names(self):
        self.serve()
        self.assertEqual(self.run_("reply", self.two, "one-way", "Yes").returncode, 0)
        self.assertEqual([len(self.kept(f)["nodes"]["one-way"]["talk"]) for f in (self.one, self.two)], [len(self.kept(self.built)["nodes"]["one-way"]["talk"]), len(self.kept(self.built)["nodes"]["one-way"]["talk"]) + 1])

    def test_one_listener_hears_every_board_and_says_which(self):
        url = self.serve()
        waiting = subprocess.Popen([sys.executable, "-B", str(SCRIPT), "wait", str(self.top)], stdout=subprocess.PIPE, text=True)
        self.addCleanup(waiting.kill)
        self.eventually(lambda: self.get(url + "second/board")["agent"])
        self.post(url + "second/change", dict(agree("one-way"), waiting=True))
        said = waiting.communicate(timeout=30)[0]
        self.assertIn("Second\n  %s" % self.two.resolve(), said)
        self.assertNotIn("First", said)
        self.assertIn("agree  [one-way]", said)

    def test_board_built_later_joins_the_row(self):
        url = self.serve()
        with urllib.request.urlopen(url + "first/events", timeout=20):
            shutil.copytree(self.built, self.top / "third" / "board")
            self.eventually(lambda: self.row(url) == ["first", "second", "third"])

    def test_board_built_while_nobody_looked_is_there_when_its_address_is_opened(self):
        url = self.serve()
        shutil.copytree(self.built, self.top / "预算 表" / "board")
        self.assertEqual(self.get(url + urllib.parse.quote("预算-表") + "/board")["here"], "预算-表")

    def test_board_that_was_open_by_itself_moves_to_the_common_address(self):
        alone = self.serve(self.one)
        url = self.serve()
        self.assertEqual(self.get(url + "first/board")["title"], "First")
        with self.assertRaises(OSError):
            urllib.request.urlopen(alone, timeout=5)
        self.assertIn(url + "first/", self.run_("serve", self.one).stdout)

    def test_copy_stands_next_to_the_board_it_came_from(self):
        url = self.serve()
        made = self.post(url + ".new", {"from": "first"})
        self.assertEqual(made["url"], "/first-2/")
        self.assertEqual(self.row(url), ["first", "first-2", "second"])
        self.assertEqual(self.kept(self.top / "first-2" / "board")["nodes"], self.kept(self.one)["nodes"])

    def test_links_do_not_bring_files_from_elsewhere_onto_a_board(self):
        secret = self.top.parent / "secret.html"
        secret.write_text("private", encoding="utf-8")
        (self.one / "works").mkdir(exist_ok=True)
        os.symlink(secret, self.one / "works" / "link.html")
        shutil.copytree(self.built, self.top.parent / "elsewhere")
        (self.top / "third").mkdir()
        os.symlink(self.top.parent / "elsewhere", self.top / "third" / "board")
        url = self.serve()
        self.post(url + ".new", {"from": "first"})
        self.assertFalse((self.top / "first-2" / "board" / "works" / "link.html").exists())
        self.assertEqual(self.row(url), ["first", "first-2", "second"])

    def test_order_and_boards_put_away_outlive_the_server(self):
        url = self.serve()
        self.post(url + ".row", {"name": "second", "to": 0})
        self.post(url + ".row", {"name": "first", "away": True})
        self.assertEqual(self.run_("stop", self.top).stdout.strip(), "stopped")
        row = self.get(self.serve() + "first/board")["boards"]
        self.assertEqual([(b["name"], b["away"]) for b in row], [("second", False), ("first", True)])

    def test_last_board_in_the_row_cannot_be_put_away(self):
        url = self.serve()
        self.post(url + ".row", {"name": "first", "away": True})
        with self.assertRaises(urllib.error.HTTPError):
            self.post(url + ".row", {"name": "second", "away": True})

    def test_command_for_one_board_refuses_a_folder_of_several(self):
        r = self.run_("reply", self.top, "one-way", "Yes")
        self.assertEqual(r.returncode, 1)
        self.assertIn(str(self.two.resolve()), r.stderr)

    def test_another_site_cannot_pass_as_the_agent(self):
        url = self.serve()
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(url + "first/events?agent", timeout=20)
        self.assertEqual(e.exception.code, 403)

    def test_another_site_cannot_open_boards(self):
        url = self.serve()
        r = urllib.request.Request(url + ".new", b"{}", {"Content-Type": "application/json", "Origin": "http://example.com"})
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(r, timeout=20)
        self.assertEqual(e.exception.code, 403)


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class Agent(Browser):
    """What the person sees of the agent, from handing over to the answer."""

    def listen(self):
        w = subprocess.Popen([sys.executable, "-B", str(SCRIPT), "wait", str(self.folder)], stdout=subprocess.PIPE, text=True)
        self.addCleanup(w.stdout.close)
        self.addCleanup(w.wait, 30)
        self.addCleanup(w.kill)
        return w

    def do(self, command, *args):
        subprocess.run([sys.executable, "-B", str(SCRIPT), command, str(self.folder), *args], check=True, capture_output=True, timeout=60)

    def refuse(self, page, nid, words):
        """Says no to an idea and why, which hands it over."""
        self.thing(page, nid).click()
        page.keyboard.press("n")
        page.keyboard.type(words)
        page.keyboard.press("Enter")

    def round(self, page, nid):
        return self.thing(page, nid).locator(".got")

    def test_round_is_followed_from_hand_over_to_answer(self):
        page = self.open()
        state = page.locator("#state")
        waiting = self.listen()
        expect(state).to_have_text("The agent is listening")
        self.thing(page, "one-way").click()
        page.keyboard.press("y")
        expect(self.round(page, "one-way")).to_have_attribute("data-s", "kept")
        page.locator("#handover").click()
        waiting.wait(30)
        expect(state).to_have_text("The agent reads it")
        expect(self.round(page, "one-way")).to_have_attribute("data-s", "read")
        self.do("doing", "Asking Anna", "--on", "one-way")
        expect(state).to_have_text("The agent: Asking Anna")
        expect(self.thing(page, "one-way")).to_have_class(re.compile("at-work"))
        self.do("reply", "one-way", "She agrees")
        expect(self.round(page, "one-way")).to_have_count(0)
        self.listen()
        expect(state).to_have_text("The agent is done and listens")
        expect(page.locator("#tell")).to_contain_text("The agent is done: 1 answered on")

    def test_agent_that_began_to_listen_while_the_page_loaded_is_shown(self):
        url, page = self.serve(), self.browser.new_page()
        self.addCleanup(page.close)

        def late(route):
            """The page has been drawn and does not hear anything yet."""
            self.listen()
            deadline = time.monotonic() + 20
            while '"agent": true' not in urllib.request.urlopen(url, timeout=20).read().decode("utf-8") and time.monotonic() < deadline:
                time.sleep(0.05)
            route.continue_()

        page.route("**/events", late, times=1)
        page.goto(url)
        expect(page.locator("#state")).to_have_text("The agent is listening")

    def test_words_that_were_read_and_not_answered_say_so(self):
        page = self.open()
        waiting = self.listen()
        expect(page.locator("#state")).to_have_text("The agent is listening")
        self.refuse(page, "one-way", "Not like this")
        waiting.wait(30)
        self.do("seen")
        self.listen()
        expect(self.round(page, "one-way")).to_have_attribute("data-s", "silent")
        expect(self.thing(page, "one-way")).to_contain_text("read, no answer")

    def test_hand_over_that_nobody_reads_says_so(self):
        page = self.open()
        self.refuse(page, "one-way", "Not like this")
        expect(page.locator("#state")).to_have_text("Noted; no agent is here")
        expect(self.round(page, "one-way")).to_have_attribute("data-s", "given")

    def test_agent_that_fell_silent_is_not_said_to_be_at_work(self):
        b = self.board()
        b["works"] = {"at": int(time.time()) - 1300, "did": "got", "on": "", "what": ""}
        (self.folder / "board.json").write_text(json.dumps(b), encoding="utf-8")
        page = self.open()
        expect(page.locator("#state")).to_have_text("No sign of the agent for 21 min")

    def test_answer_ends_the_round_where_nobody_listens(self):
        b = self.board()
        b["works"] = {"at": int(time.time()) - 1300, "did": "reply", "on": "one-way", "what": ""}
        (self.folder / "board.json").write_text(json.dumps(b), encoding="utf-8")
        page = self.open()
        expect(page.locator("#state")).to_have_text("The agent changed “%s” 21 min ago" % b["nodes"]["one-way"]["key"])
        expect(self.thing(page, "one-way")).not_to_have_class(re.compile("at-work"))

    def test_hand_over_that_needs_no_answer_ends_the_round(self):
        page = self.open()
        self.refuse(page, "one-way", "Not like this")
        self.do("read")
        expect(page.locator("#state")).to_have_text("The agent reads it")
        self.do("seen")
        expect(page.locator("#tell")).to_contain_text("The agent is done")
        expect(page.locator("#state")).to_have_text("Changes are kept")

    def test_what_has_passed_is_listed_and_leads_to_its_place(self):
        page = self.open()
        self.do("reply", "one-way", "She agrees")
        page.locator("#state").click()
        page.locator("#since button", has_text="replied on").click()
        expect(self.thing(page, "one-way")).to_have_class(re.compile(r"\bsel\b"))


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class Switching(Row, Browser):
    """The row of boards, and going from one to another."""

    example = SKILL / "example" / "birthday" / "exhibit.json"

    def open(self, **k):
        page = self.browser.new_page(viewport={"width": k.pop("width", 1440), "height": 900}, reduced_motion="reduce")
        self.addCleanup(page.close)
        page.set_default_timeout(20000)
        page.goto(self.serve() + "first/")
        page.wait_for_selector(".leaf")
        return page

    def unroll(self, page):
        if page.locator("#which").get_attribute("aria-expanded") != "true":
            page.locator("#which").click()

    def tab(self, page, title):
        self.unroll(page)
        return page.locator("#boards .r:not(.away) a", has_text=title)

    def go(self, page, title, name):
        self.tab(page, title).click()
        page.wait_for_url("**/%s/" % name)
        page.wait_for_selector(".leaf")

    camera = "() => document.getElementById('world').style.transform"

    def test_board_is_found_where_it_was_left(self):
        plan = self.top / "plan.md"
        plan.write_text("- Trip\n  - Tickets\n    - Book early\n  - Food\n    - Nuts", encoding="utf-8")
        self.run_("outline", plan, self.top / "trip" / "board")
        page = self.open()
        opened = page.evaluate(self.camera)
        page.mouse.move(700, 450)
        page.mouse.wheel(180, 240)
        page.wait_for_function("t => (%s)() !== t" % self.camera, arg=opened)
        self.thing(page, "hide").click()
        left = page.evaluate(self.camera)
        self.go(page, "Trip", "trip")
        self.assertNotEqual(page.evaluate(self.camera), left)
        self.go(page, "First", "first")
        self.assertEqual(page.evaluate(self.camera), left)
        expect(self.thing(page, "hide")).to_have_class(re.compile(r"\bsel\b"))

    def test_next_version_opens_at_the_same_idea(self):
        page = self.open()
        self.thing(page, "hide").click()
        before = self.thing(page, "hide").bounding_box()
        self.go(page, "Second", "second")
        after = self.thing(page, "hide").bounding_box()
        self.assertAlmostEqual(before["x"], after["x"], delta=2)
        self.assertAlmostEqual(before["y"], after["y"], delta=2)

    def test_undo_belongs_to_the_board_it_was_done_on(self):
        page = self.open()
        self.thing(page, "money").click()
        page.keyboard.press("y")
        self.go(page, "Second", "second")
        expect(page.locator("#undo")).to_be_disabled()
        self.go(page, "First", "first")
        page.locator("#undo").evaluate("b => b.click()")
        self.eventually(lambda: not self.kept(self.one)["nodes"]["money"].get("verdict"))

    def test_row_says_how_much_waits_on_the_other_boards(self):
        page = self.open()
        waits = sum(1 for n in self.kept(self.two)["nodes"].values() if n["state"] == "proposed")
        expect(self.tab(page, "Second").locator("i")).to_have_text(str(waits))
        self.run_("reply", self.two, "money", "Done")
        expect(self.tab(page, "Second").locator("i")).to_have_text(str(waits + 1))

    def test_new_board_is_named_and_written_on(self):
        page = self.open()
        self.unroll(page)
        page.get_by_role("button", name="Open another board").click()
        page.wait_for_url("**/board-1/")
        page.locator("#head input").fill("Guests")
        page.keyboard.press("Enter")
        expect(page.locator(".root .key")).to_have_text("Guests")
        page.mouse.dblclick(900, 700)
        page.keyboard.type("Ask Anna")
        page.keyboard.press("Enter")
        self.eventually(lambda: any("Ask Anna" in (n["key"] + n["text"]) for n in self.kept(self.top / "board-1" / "board")["nodes"].values()))

    def test_only_looking_opens_no_board_and_moves_none(self):
        page = self.open()
        page.goto(page.url + "?look")
        page.wait_for_selector(".leaf")
        self.tab(page, "Second").click(button="right")
        expect(page.locator("#boards button")).to_have_count(0)
        expect(page.locator("#menu")).to_be_hidden()
        page.keyboard.press("/")
        page.locator("#find input").fill("board")
        expect(page.locator("#found button", has_text="Second")).to_have_count(1)
        self.assertEqual([b for b in page.locator("#found button").all_inner_texts() if "another board" in b or "away" in b], [])

    def test_brackets_go_to_the_board_beside(self):
        page = self.open()
        page.keyboard.press("]")
        page.wait_for_url("**/second/")
        page.wait_for_selector(".leaf")
        page.keyboard.press("[")
        page.wait_for_url("**/first/")

    def test_list_stays_while_going_from_board_to_board_and_rolls_up_on_the_board(self):
        page = self.open()
        self.go(page, "Second", "second")
        expect(page.locator("#boards")).to_be_visible()
        self.go(page, "First", "first")
        page.mouse.click(900, 820)
        expect(page.locator("#boards")).to_be_hidden()
        page.reload()
        expect(page.locator("#which")).to_have_attribute("aria-expanded", "false")

    def test_list_is_used_from_the_keyboard(self):
        page = self.open()
        page.keyboard.press("b")
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        page.wait_for_url("**/second/")
        expect(self.tab(page, "Second")).to_be_focused()
        page.keyboard.press("Escape")
        expect(page.locator("#boards")).to_be_hidden()

    def test_board_dragged_in_the_list_stands_where_it_is_let_go(self):
        page = self.open()
        expect(self.tab(page, "Second").locator("small")).to_have_text("the same as this one")
        a, b = self.tab(page, "First").bounding_box(), self.tab(page, "Second").bounding_box()
        page.mouse.move(a["x"] + 40, a["y"] + 12)
        page.mouse.down()
        page.mouse.move(a["x"] + 40, b["y"] + b["height"], steps=6)
        page.mouse.up()
        self.eventually(lambda: self.row(page.url.replace("first/", "")) == ["second", "first"])
        self.assertTrue(page.url.endswith("/first/"))

    def test_bracket_pressed_twice_goes_two_boards_on(self):
        shutil.copytree(self.built, self.top / "third" / "board")
        page = self.open()
        page.evaluate("() => ['', ''].forEach(() => dispatchEvent(new KeyboardEvent('keydown', {key: ']', bubbles: true})))")
        expect(page).to_have_url(re.compile("/third/$"))

    def test_another_version_says_what_differs_and_goes_there(self):
        self.change(self.two, {"money": {"key": "No money left"}}, without=("album",))
        page = self.open()
        expect(self.tab(page, "Second").locator("small")).to_have_text("against this one: 1 fewer, 1 changed")
        self.go(page, "Second", "second")
        expect(page.locator("#tell")).to_contain_text("Against “First”: 1 fewer, 1 changed")
        page.locator("#tell").get_by_role("button", name="Go").click()
        expect(self.thing(page, "money")).to_have_class(re.compile(r"\bsel\b"))

    def test_ideas_that_move_between_versions_end_where_they_belong(self):
        self.change(self.two, {"x%d" % k: {"parent": "all", "order": 20 + k, "key": "Another %d" % k} for k in range(4)})
        places = "() => Object.fromEntries([...document.querySelectorAll('.leaf:not([hidden])')].map(e => [e.dataset.id, e.style.transform]))"
        still = self.open()
        page = self.browser.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="no-preference")
        self.addCleanup(page.close)
        page.goto(still.url)
        self.go(still, "Second", "second")
        self.go(page, "Second", "second")
        page.wait_for_function("w => JSON.stringify((%s)()) === w" % places, arg=still.evaluate("() => JSON.stringify((%s)())" % places))

    def test_click_at_once_after_going_to_a_board_is_heard(self):
        page = self.browser.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="no-preference")
        self.addCleanup(page.close)
        page.add_init_script("addEventListener('pagereveal', e => e.viewTransition && e.viewTransition.ready.then(() => document.getAnimations().forEach(a => a.pause())))")
        page.goto(self.serve() + "first/")
        at = self.thing(page, "free").bounding_box()
        page.keyboard.press("]")
        page.wait_for_url("**/second/")
        page.mouse.click(at["x"] + 14, at["y"] + 7)
        expect(self.thing(page, "free")).to_have_class(re.compile(r"\bsel\b"))

    def test_board_put_away_comes_back_through_find(self):
        page = self.open()
        self.tab(page, "Second").click(button="right")
        page.get_by_role("menuitem", name="Put it away").click()
        expect(self.tab(page, "Second")).to_have_count(0)
        page.keyboard.press("/")
        page.locator("#find input").fill("Second")
        page.locator("#found button", has_text="Second").first.click()
        page.wait_for_url("**/second/")
        expect(self.tab(page, "Second")).to_have_count(1)


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class Touch(Browser):
    """A phone in the hand, and a trackpad under Safari."""

    example = SKILL / "example" / "birthday" / "exhibit.json"

    def phone(self):
        return self.open(size=(390, 844), has_touch=True, is_mobile=True)

    def finger(self, page, nid, dx=0, dy=0, rest=0):
        """A finger comes down on an idea, rests there, moves and lets go."""
        b = self.thing(page, nid).bounding_box()
        x, y, screen = b["x"] + 20, b["y"] + 10, page.context.new_cdp_session(page)
        screen.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
        if rest:
            page.wait_for_selector(".lift")
        for k in range(1, 5):
            if dx or dy:
                screen.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x + dx * k / 4, "y": y + dy * k / 4}]})
        screen.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})

    def test_tap_picks_out_an_idea(self):
        page = self.phone()
        self.thing(page, "surprise").tap()
        expect(self.thing(page, "surprise")).to_contain_class("sel")
        expect(page.locator("#dock")).to_be_visible()

    def test_finger_that_slides_over_an_idea_moves_the_board(self):
        page = self.phone()
        before = self.thing(page, "surprise").bounding_box()["x"]
        self.finger(page, "surprise", dx=-60)
        page.wait_for_function("x => document.querySelector('[data-id=surprise]').getBoundingClientRect().x < x - 20", arg=before)
        self.assertEqual(self.agent("read").stdout.strip(), "nothing new")

    def test_finger_that_rests_on_an_idea_brings_its_menu(self):
        page = self.phone()
        self.finger(page, "surprise", rest=1)
        expect(page.locator("#menu")).to_be_visible()
        expect(page.locator("#dock")).to_be_hidden()

    def test_idea_that_a_finger_picked_up_goes_where_it_is_let_go(self):
        page = self.phone()
        self.finger(page, "surprise", dx=40, dy=330, rest=1)
        self.saved(page)
        self.assertIn("“It is a surprise”", self.agent("read").stdout)
        expect(self.thing(page, "surprise")).to_be_visible()
        expect(page.locator("#menu")).to_be_hidden()

    def test_pinch_on_a_trackpad_zooms_in_safari(self):
        page = self.open()
        zoom = "() => new DOMMatrix(getComputedStyle(document.getElementById('world')).transform).a"
        before = page.evaluate(zoom)
        page.evaluate("""() => ["gesturestart", "gesturechange", "gestureend"].forEach((t, i) => document.getElementById("view").dispatchEvent(
            Object.assign(new Event(t, {bubbles: true, cancelable: true}), {scale: i ? 1.5 : 1, clientX: 700, clientY: 450})))""")
        page.wait_for_function("z => Math.abs((%s)() / z - 1.5) < .001" % zoom, arg=before)


class Outline(Case):
    """A mind map or an outline taken over as a board."""

    def make(self, name, data):
        file, out = self.folder.parent / name, self.folder.parent / "map"
        file.write_bytes(data)
        r = subprocess.run([sys.executable, "-B", str(SCRIPT), "outline", str(file), str(out)], capture_output=True, text=True, timeout=60)
        return r, json.loads((out / "board.json").read_text(encoding="utf-8")) if (out / "board.json").is_file() else None

    def xmind(self, **sheet):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as z:
            z.writestr("content.json", json.dumps([sheet]))
        return data.getvalue()

    def deep(self, levels):
        t = {"id": "end", "title": "end"}
        for i in range(levels):
            t = {"id": "t%d" % i, "title": "level %d" % i, "children": {"attached": [t]}}
        return t

    def test_mind_map_keeps_its_depth_its_jumps_and_how_it_grows(self):
        root = self.deep(9)
        root["structureClass"] = "org.xmind.ui.fishbone.leftHeaded"
        r, b = self.make("a.xmind", self.xmind(rootTopic=root, relationships=[{"end1Id": "end", "end2Id": "t3"}]))
        self.assertEqual((r.returncode, len([n for n in b["nodes"].values() if n["kind"] == "idea"]), len(b["links"]), b["views"][0]["grow"]), (0, 8, 1, "spine"))

    def test_indented_text_becomes_branches(self):
        _, b = self.make("a.md", "# Trip\n- When\n  - May\n- Where\n".encode())
        n = {x["key"] or x["text"]: x for x in b["nodes"].values()}
        self.assertEqual((b["title"], n["When"]["kind"], n["May"]["parent"]), ("Trip", "group", n["When"]["id"]))

    def test_mind_map_packed_in_an_unusual_way_is_refused(self):
        for way in (zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA):
            with self.subTest(way):
                data = io.BytesIO()
                with zipfile.ZipFile(data, "w", way) as z:
                    z.writestr("content.json", json.dumps([{"rootTopic": self.deep(2)}]))
                r, b = self.make("a.xmind", data.getvalue())
                self.assertIn("packed in a way XMind does not use", r.stderr)
                self.assertIsNone(b)

    def test_file_that_is_no_mind_map_is_refused(self):
        r, b = self.make("a.xmind", b"not a zip")
        self.assertIn("cannot be read as a mind map", r.stderr)
        self.assertIsNone(b)


HEAD = '<!doctype html><title>%s</title>'


class Folder(Case):
    """A folder of pages as a board."""

    def setUp(self):
        super().setUp()
        self.folder = self.folder.parent / "pages"
        (self.folder / "list").mkdir(parents=True)
        self.write("list/1-before.html", HEAD % "Before" + "<p>Some words here</p>")
        self.write("list/2-after.html", HEAD % "After" + '<meta name="canvas-parent" content="1-before.html"><meta name="canvas-width" content="390"><p>Fewer</p>')
        self.write("notes.md", "# What changed\n\nThe **list**.\n")

    def write(self, name, text):
        (self.folder / name).write_text(text, encoding="utf-8")

    def page(self, path):
        return next((n for n in self.board()["nodes"].values() if n.get("path") == path), None)

    def get(self, path):
        with urllib.request.urlopen(self.url + path, timeout=30) as answer:
            return answer.read().decode("utf-8")

    def follow(self):
        """Looks at the board once, as a page does, so that the server takes in what changed in the folder."""
        events = urllib.request.urlopen(self.url + "events", timeout=30)
        self.addCleanup(events.close)
        told = (json.loads(x[5:]) for x in events if x.startswith(b"data:"))
        return next(x for x in told if "agent" not in x)  # the first says whether an agent listens


class FolderOfPages(Folder):
    def test_page_made_from_another_stands_one_step_on(self):
        self.serve("open")
        before, after = self.page("list/1-before.html"), self.page("list/2-after.html")
        self.assertEqual((before["at"]["row"], before["at"]["step"], after["at"]["step"]), (after["at"]["row"], "s0", "s1"))

    def test_page_says_how_wide_it_is(self):
        self.serve("open")
        self.assertEqual(self.page("list/2-after.html")["size"], [390, 800])

    def test_markdown_is_a_page(self):
        self.serve("open")
        self.assertIn("<b>list</b>", self.get("files/notes.md"))

    def test_script_in_markdown_is_only_text(self):
        self.write("notes.md", "<script>alert(1)</script> [x](javascript:alert(1))")
        self.serve("open")
        text = self.get("files/notes.md")
        self.assertNotIn("<script>alert", text)
        self.assertNotIn('href="javascript:', text)

    def test_picture_used_by_a_page_is_part_of_it(self):
        (self.folder / "list" / "dot.png").write_bytes(b"x")
        self.write("list/1-before.html", HEAD % "Before" + '<img src="dot.png">')
        self.serve("open")
        self.assertIsNone(self.page("list/dot.png"))

    def test_saved_file_is_taken_in_and_the_version_before_is_kept(self):
        self.serve("open")
        self.write("notes.md", "# Changed again, and longer\n")
        self.follow()
        self.assertIn("What changed", self.get(self.page("notes.md")["versions"][0]["file"]))

    def test_page_with_a_choice_stays_when_its_file_is_gone(self):
        self.serve("open")
        self.person({"ops": [{"op": "set", "id": self.page("notes.md")["id"], "fields": {"verdict": "adopt"}}], "by": "you"})
        (self.folder / "notes.md").unlink()
        self.follow()
        self.assertTrue(self.page("notes.md")["gone"])

    def test_choices_made_in_html_canvas_are_taken_over(self):
        (self.folder / ".html-canvas").mkdir()
        self.write(".html-canvas/state.json", json.dumps({"version": 1, "frames": {"list/2-after.html": {"status": "adopt", "notes": [{"id": "n", "x": 0.2, "y": 0.4, "text": "too grey"}]}}}))
        self.serve("open")
        after = self.page("list/2-after.html")
        self.assertEqual((after["verdict"], after["pins"][0]["text"]), ("adopt", "too grey"))

    def test_answer_stands_under_the_note(self):
        self.serve("open")
        nid = self.page("notes.md")["id"]
        self.person({"ops": [{"op": "set", "id": nid, "fields": {"pins": [{"x": 0, "y": 0, "text": "which list?"}]}}], "by": "you"})
        self.agent("reply", nid, "The one on the left.", "--note", "1")
        self.assertEqual(self.page("notes.md")["pins"][0]["talk"], [{"by": "agent", "text": "The one on the left."}])

    def test_page_is_answered_by_its_path(self):
        self.serve("open")
        self.person({"ops": [{"op": "set", "id": self.page("notes.md")["id"], "fields": {"pins": [{"x": 0, "y": 0, "text": "which list?"}]}}], "by": "you"})
        self.agent("reply", "notes.md", "The left one.")
        self.assertEqual(self.page("notes.md")["pins"][0]["talk"][0]["text"], "The left one.")

    def test_show_names_pages_by_path_with_what_was_chosen(self):
        self.serve("open")
        self.person({"ops": [{"op": "set", "id": self.page("notes.md")["id"], "fields": {"verdict": "reject"}}], "by": "you"})
        self.assertRegex(self.agent("show").stdout, r"notes\.md\n.*\(reject\)")

    def test_exported_document_has_its_pictures_inside(self):
        (self.folder / "dot.png").write_bytes(b"dot")
        self.write("notes.md", "# Notes\n\n![a dot](dot.png)\n")
        self.serve("open")
        out = self.folder.parent / "one.html"
        self.agent("export", str(out))
        self.assertIn("data:image/png;base64," + base64.b64encode(b"dot").decode(), out.read_text(encoding="utf-8"))

    def test_file_behind_a_link_out_of_the_folder_is_not_shown(self):
        (self.folder.parent / "private.html").write_text("secret", encoding="utf-8")
        (self.folder / "link.html").symlink_to(self.folder.parent / "private.html")
        self.serve("open")
        with self.assertRaises(urllib.error.HTTPError) as refused:
            self.get("files/link.html")
        refused.exception.close()
        self.assertEqual(refused.exception.code, 404)

    def test_board_kept_behind_a_link_is_refused(self):
        (self.folder / ".exhibit").symlink_to(self.folder.parent)
        self.assertIn("is a link", self.agent("open").stderr)

    def test_board_that_came_with_its_folder_says_so(self):
        self.serve("open")
        b = self.board()
        b["made"] = "elsewhere"
        (self.folder / ".exhibit" / "board.json").write_text(json.dumps(b), encoding="utf-8")
        self.assertIn("was not made on this machine", self.agent("read").stdout)


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class FolderInTheBrowser(Folder, Browser):
    def see(self, page, title):
        page.locator(".work", has=page.locator(".key", has_text=title)).get_by_role("button", name="Open").click()
        expect(page.locator("#viewer")).to_contain_text(title)

    def test_page_is_adopted_with_a_key(self):
        page = self.open(self.serve("open"))
        self.see(page, "After")
        page.keyboard.press("a")
        self.saved(page)
        self.assertEqual(self.page("list/2-after.html")["verdict"], "adopt")

    def test_page_before_is_shown_in_the_same_place(self):
        self.write("list/2-after.html", HEAD % "After" + '<meta name="canvas-parent" content="list/1-before.html">')
        page = self.open(self.serve("open"))
        self.see(page, "After")
        after = page.locator(".live .shot").bounding_box()
        page.keyboard.press("c")
        expect(page.locator("#viewer b")).to_have_text("Before")
        before = page.locator(".live .shot").bounding_box()
        for side in after:
            self.assertAlmostEqual(before[side], after[side], delta=1.5)

    def test_form_in_a_page_works(self):
        self.write("form.html", HEAD % "Form" + '<form onsubmit="event.preventDefault();document.title=1;this.outerHTML=\'<p>Saved</p>\'"><button>Save</button></form>')
        page = self.open(self.serve("open"))
        self.see(page, "Form")
        page.frame_locator(".live iframe").get_by_role("button", name="Save").click()
        expect(page.frame_locator(".live iframe").get_by_text("Saved")).to_be_visible()

    def test_page_too_small_to_see_holds_still_until_it_is_opened(self):
        for i in range(12):
            self.write("list/%02d.html" % (i + 10), HEAD % ("Page %d" % i))
        self.write("a.html", HEAD % "Clock" + "<p>0</p><script>var n=0;(function f(){document.querySelector('p').textContent=++n;requestAnimationFrame(f)})()</script>")
        page = self.open(self.serve("open"))
        count = "() => new Promise(r => { const p = document.querySelector('p'), a = +p.textContent; setTimeout(() => r(+p.textContent - a), 400); })"
        inside = page.locator(".work", has=page.locator(".key", has_text="Clock")).frame_locator("iframe").locator("body")
        expect(inside.locator("p")).not_to_have_text("0")
        page.wait_for_function("() => document.querySelector('#world').className === 'far'")
        page.wait_for_function("() => [...document.querySelectorAll('.wait')].every(e => e.hidden)")
        self.assertEqual(inside.evaluate(count), 0)
        self.see(page, "Clock")
        self.assertGreater(inside.evaluate(count), 3)

    def test_page_of_the_board_cannot_be_framed_by_another_site(self):
        frame = ('<iframe src="%sfiles/notes.md"></iframe>' % self.serve("open")).encode()

        class Other(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(frame)

            def log_message(self, *args):
                pass
        other = ThreadingHTTPServer(("127.0.0.1", 0), Other)
        threading.Thread(target=other.serve_forever, daemon=True).start()
        self.addCleanup(other.server_close)
        self.addCleanup(other.shutdown)
        page = self.browser.new_page()
        self.addCleanup(page.close)
        with page.expect_console_message(lambda m: "frame-ancestors" in m.text, timeout=20000):
            page.goto("http://127.0.0.1:%d/" % other.server_address[1])

    def test_arrow_goes_to_the_next_page(self):
        page = self.open(self.serve("open"))
        self.see(page, "Before")
        page.keyboard.press("ArrowRight")
        expect(page.locator("#viewer b")).to_have_text("After")

    def test_note_is_pinned_to_the_words_picked_in_a_page(self):
        page = self.open(self.serve("open"))
        self.see(page, "Before")
        page.frame_locator(".live iframe").locator("p").dblclick()
        page.get_by_role("button", name="Note on these words").click()
        page.keyboard.type("which ones?")
        page.keyboard.press("Enter")
        self.saved(page)
        self.assertRegex(self.page("list/1-before.html")["pins"][0]["words"], r"^\w+$")

    def test_file_saved_while_the_board_is_open_appears(self):
        page = self.open(self.serve("open"))
        self.write("new.html", HEAD % "Fresh one")
        expect(page.locator(".work .key", has_text="Fresh one")).to_be_visible()

    def test_empty_folder_says_what_to_do(self):
        for f in list(self.folder.rglob("*.*")):
            f.unlink()
        page = self.browser.new_page()
        self.addCleanup(page.close)
        page.goto(self.serve("open"))
        expect(page.locator("#empty")).to_contain_text("drop one here")


if __name__ == "__main__":
    unittest.main()
