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
import unittest
import urllib.error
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


OVERLAPS = """() => { const e = [...document.querySelectorAll('.n')], r = e.map(x => x.getBoundingClientRect()), o = [];
  e.forEach((a, i) => e.slice(i + 1).forEach((b, k) => { const p = r[i], q = r[i + 1 + k];
    if (Math.min(p.right, q.right) - Math.max(p.left, q.left) > 1 && Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top) > 1) o.push(a.dataset.id + ' ' + b.dataset.id); }));
  return o; }"""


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
        page.wait_for_function("() => { const m = new DOMMatrix(getComputedStyle(document.getElementById('world')).transform); return m.a === 1 && m.e > 0 && m.f > 0; }")

    def aside(self, page, nid):
        """Drops an idea in the empty room under the statements."""
        b = self.thing(page, "src-ruling").bounding_box()
        self.drag(page, nid, b["x"] + 40, b["y"] + b["height"] + 160)

    def saved(self, page):
        """Waits until the server has everything the page did."""
        page.wait_for_function("() => !Object.keys(localStorage).some(k => k.startsWith('exhibit '))")


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class InTheBrowser(Browser):
    """The list between the person's words and the sources."""

    view = "#trace"

    def test_whole_board_is_in_the_first_view(self):
        page = self.open()
        self.assertTrue(page.evaluate("() => [...document.querySelectorAll('.n')].every(e => { const r = e.getBoundingClientRect(); return r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight; })"))

    def test_nothing_overlaps_when_an_idea_is_open(self):
        page = self.open()
        self.thing(page, "nightly").click()
        self.assertEqual(page.evaluate(OVERLAPS), [])

    def test_statement_an_open_idea_rests_on_stands_beside_it(self):
        page = self.open()
        self.thing(page, "release").click()
        idea, words = self.thing(page, "release").bounding_box(), self.thing(page, "src-ruling").bounding_box()
        self.assertAlmostEqual(idea["y"], words["y"], delta=2)

    def test_open_idea_shows_the_words_it_rests_on(self):
        page = self.open()
        self.thing(page, "nightly").click()
        expect(self.thing(page, "nightly").locator(".q mark").first).to_have_text("don't break the importer finance already runs every night")

    def test_words_quoted_close_together_are_shown_in_one_passage(self):
        self.agent("revise", "form", "--from", "ask", "Pick a format nobody can misread", "--from", "ask", "keep the files sortable", "--why", "Both ask for it.")
        page = self.open()
        self.thing(page, "form").click()
        page.get_by_role("button", name="Take it").click()
        expect(self.thing(page, "form").locator(".q")).to_have_count(1)
        expect(self.thing(page, "form").locator(".q mark")).to_have_text(["Pick a format nobody can misread", "keep the files sortable"])

    def test_column_headings_do_not_stand_over_an_open_page(self):
        page = self.open()
        self.thing(page, "forms").get_by_role("button", name="Open").click()
        expect(page.locator(".live")).to_have_count(1)
        self.assertEqual(page.locator(".col:visible").count(), 0)

    def test_idea_dropped_near_others_takes_its_place_among_them(self):
        page = self.open()
        b = self.thing(page, "form").bounding_box()
        self.drag(page, "nightly", b["x"] + 14, b["y"] + 4)
        expect(page.locator("#undo")).to_be_enabled()
        self.saved(page)
        self.assertEqual(self.node("nightly")["parent"], "next")

    def test_idea_dropped_in_the_open_rests_there_and_covers_nothing(self):
        page = self.open()
        self.aside(page, "nightly")
        expect(self.thing(page, "nightly")).to_contain_class("loose")
        self.assertEqual(page.evaluate(OVERLAPS), [])

    def test_source_is_moved_by_its_words(self):
        page = self.open()
        self.read_at_full_size(page)
        before = [n["id"] for n in self.column("S")]
        words = self.thing(page, before[0]).locator(".txt").bounding_box()
        end = self.thing(page, before[-1]).bounding_box()
        page.mouse.move(words["x"] + 40, words["y"] + 12)
        page.mouse.down()
        page.mouse.move(words["x"] + 40, end["y"] + end["height"] - 10, steps=8)
        page.mouse.up()
        self.saved(page)
        self.assertEqual([n["id"] for n in self.column("S")][-1], before[0])

    def test_drag_given_up_with_escape_changes_nothing(self):
        page = self.open()
        before = self.board()
        b = self.thing(page, "form").bounding_box()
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
        b = self.thing(page, "form").bounding_box()
        page.mouse.dblclick(b["x"] + 40, b["y"] + 12)
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.type("Write the year first")
        page.keyboard.press("Enter")
        self.saved(page)
        self.assertEqual(self.node("form")["key"], "Write the year first")

    def test_idea_given_up_while_writing_is_as_it_was(self):
        page = self.open()
        b = self.thing(page, "form").bounding_box()
        page.mouse.dblclick(b["x"] + 40, b["y"] + 12)
        expect(self.thing(page, "form").locator("[contenteditable]")).not_to_have_count(0)
        page.keyboard.press("Escape")
        expect(self.thing(page, "form").locator("[contenteditable]")).to_have_count(0)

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
        page = self.browser.new_page()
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
        expect(self.thing(page, "form")).to_contain_text("Agree")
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
    """The same ideas, placed by what is asked."""

    view = "#why"

    example = SKILL / "example" / "birthday" / "exhibit.json"

    def ask(self, page, number, view):
        page.keyboard.press(str(number))
        expect(page.locator("#ask-" + view)).to_have_attribute("aria-selected", "true")

    def table(self, page):
        self.ask(page, 3, "where")
        page.get_by_role("button", name="As a table").click()

    def test_options_stand_side_by_side(self):
        page = self.open()
        self.table(page)
        lake, eat = self.thing(page, "lake-ros").bounding_box(), self.thing(page, "eat-ros").bounding_box()
        self.assertAlmostEqual(lake["y"], eat["y"], delta=2)
        self.assertGreater(eat["x"], lake["x"] + lake["width"])

    def test_ideas_the_question_does_not_use_are_one_line_until_opened(self):
        page = self.open()
        self.table(page)
        expect(self.thing(page, "surprise")).to_be_hidden()
        page.get_by_role("button", name="more are not part of this question").click()
        expect(self.thing(page, "surprise")).to_be_visible()

    def test_nothing_overlaps_in_a_picture(self):
        page = self.open()
        self.table(page)
        for number, view in ((3, "where"), (4, "days")):
            with self.subTest(view):
                self.ask(page, number, view)
                self.assertEqual(page.evaluate(OVERLAPS.replace("('.n')", "('.n:not([hidden])')")), [])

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

    def test_open_idea_brings_the_words_it_rests_on(self):
        page = self.open()
        self.table(page)
        expect(self.thing(page, "src-talk")).to_be_hidden()
        self.thing(page, "lake-calm").click()
        expect(self.thing(page, "src-talk")).to_be_visible()

    def test_long_list_shows_the_first_points_until_they_are_opened(self):
        page = self.open()
        expect(self.thing(page, "train")).to_be_hidden()
        self.thing(page, "money").get_by_role("button", name="Unfold 4").click()
        expect(self.thing(page, "train")).to_be_visible()

    def test_number_of_hidden_points_stands_inside_the_card(self):
        page = self.open()
        card, mark = self.thing(page, "money").bounding_box(), self.thing(page, "money").get_by_role("button", name="Unfold 4").bounding_box()
        self.assertLess(mark["x"] + mark["width"], card["x"] + card["width"])

    def test_question_the_agent_adds_appears_beside_the_others(self):
        page = self.open()
        view = self.folder / "view.json"
        view.write_text(json.dumps({"view": {"id": "risk", "title": "What could go wrong", "across": "chance"}, "axes": {"chance": {"title": "How likely", "of": [{"id": "low", "title": "Unlikely"}, {"id": "high", "title": "Likely"}]}},
                                    "at": {"garden": {"chance": "high"}}}), encoding="utf-8")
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

    def test_open_idea_stays_open_under_another_question(self):
        page = self.open()
        self.table(page)
        self.thing(page, "lake-calm").click()
        page.locator("#ask-why").click()
        expect(page.locator(".idea.sel")).to_have_attribute("data-id", "lake-calm")


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class Ways(Browser):
    """A choice: what matters runs together into one sentence, and each option goes on from it."""

    view = "#where"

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

    def test_what_stands_in_no_cell_cannot_be_dropped_in_one(self):
        page = self.open()
        cell = self.thing(page, "home-all").bounding_box()
        for nid in ("lake", "money", "aim"):
            with self.subTest(nid):
                before = self.node(nid).get("at")
                self.drag(page, nid, cell["x"] + 20, cell["y"] + 10)
                self.assertEqual(self.node(nid).get("at"), before)
        self.assertEqual(self.agent("read").stdout.strip(), "nothing new")

    def test_option_is_opened_from_the_table(self):
        page = self.open()
        page.get_by_role("button", name="As a table").click()
        page.get_by_title("Open “Dad's garden”").click()
        expect(self.thing(page, "garden").get_by_role("button", name="Choose it")).to_be_visible()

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

    def test_nothing_overlaps_at_any_width(self):
        url = self.serve()
        for size in ((1440, 900), (820, 900), (390, 844)):
            with self.subTest(size):
                page = self.open(url, size=size)
                self.assertEqual(page.evaluate(OVERLAPS.replace("('.n')", "('.n:not([hidden])')")), [])

    def test_ways_that_run_down_open_at_a_size_to_read_and_can_be_seen_whole(self):
        page = self.open(size=(820, 900))
        self.assertGreaterEqual(int(page.locator("#pct").inner_text().rstrip("%")), 90)
        page.keyboard.press("f")
        page.wait_for_function("() => document.querySelector('[data-id=c400]').getBoundingClientRect().bottom < innerHeight")

    def test_the_words_of_an_open_idea_come_beside_it(self):
        page = self.open()
        self.thing(page, "ros").click()
        expect(self.thing(page, "src-talk").locator("mark.on")).to_have_text("Ros can't do stairs any more")

    def test_table_and_back(self):
        page = self.open()
        page.get_by_role("button", name="As a table").click()
        expect(self.thing(page, "tomout")).to_contain_text("does not hold")
        page.get_by_role("button", name="As ways").click()
        expect(self.thing(page, "aim")).to_be_visible()

    def test_table_leaves_out_what_no_longer_matters(self):
        page = self.open()
        self.thing(page, "money").focus()
        page.keyboard.press("n")
        page.get_by_role("button", name="As a table").click()
        expect(self.thing(page, "tomout")).to_contain_text("does not hold")
        expect(self.thing(page, "lake-cost")).not_to_contain_text("does not hold")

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
    """How the thinking goes on: ideas that grow from one another in any direction."""

    example = SKILL / "example" / "birthday" / "exhibit.json"

    def menu(self, page, nid, item):
        self.thing(page, nid).click(button="right")
        page.get_by_role("menuitem", name=item).click()

    def written(self, text):
        return next(n for n in self.board()["nodes"].values() if n["text"] == text)

    def test_board_opens_on_the_thinking(self):
        page = self.open()
        expect(page.locator("#ask-tree")).to_have_attribute("aria-selected", "true")

    def test_nothing_overlaps_whichever_way_the_tree_grows(self):
        page = self.open()
        for way in ("along a line", "to the right", "to both sides", "downward"):
            with self.subTest(way):
                if way != "along a line":
                    page.mouse.click(8, 300, button="right")
                    page.get_by_role("menuitem", name="Let it grow " + way).click()
                self.assertEqual(page.evaluate(OVERLAPS.replace("('.n')", "('.n:not([hidden])')")), [])

    def test_tree_can_be_read_in_a_narrow_window(self):
        page = self.open(size=(820, 900))
        self.assertGreaterEqual(int(page.locator("#pct").inner_text().rstrip("%")), 60)
        self.assertEqual(page.evaluate(OVERLAPS.replace("('.n')", "('.n:not([hidden])')")), [])
        expect(self.thing(page, "want")).to_be_in_viewport(ratio=.99)

    def test_what_waits_for_the_person_shows_in_a_wide_and_in_a_narrow_window(self):
        url = self.serve()
        for size in ((1440, 900), (1000, 900), (820, 900)):
            with self.subTest(size):
                page = self.open(url, size=size)
                for nid in ("tell", "summer", "garden"):
                    expect(self.thing(page, nid)).to_be_visible()

    def test_main_line_runs_across_in_a_wide_window(self):
        page = self.open()
        root, where = self.thing(page, "G").bounding_box(), self.thing(page, "where").bounding_box()
        self.assertGreater(where["x"], root["x"] + 600)
        self.assertLess(where["y"], root["y"])

    def test_tree_takes_the_shape_of_the_window_when_that_changes(self):
        page = self.open(size=(820, 900))
        expect(self.thing(page, "where")).to_be_in_viewport()
        self.assertLess(self.thing(page, "where").bounding_box()["x"], 200)
        page.set_viewport_size({"width": 2400, "height": 900})
        page.wait_for_function("() => document.querySelector('[data-id=where]').getBoundingClientRect().x > 1000")

    def test_words_beside_an_open_idea_are_not_repeated_in_it(self):
        page = self.open()
        self.thing(page, "four").click()
        expect(self.thing(page, "src-chat")).to_be_visible()
        expect(page.locator(".drop .q")).to_have_count(0)

    def test_open_idea_shows_its_words_where_the_window_has_no_room_beside_it(self):
        page = self.open(size=(820, 900))
        self.thing(page, "four").click()
        expect(page.locator(".drop .q")).to_contain_text("10 people in the chat, 4 answers")

    def test_idea_added_below_another_hangs_there(self):
        page = self.open()
        self.menu(page, "ros", "Add below")
        page.keyboard.type("Could two of us carry her?")
        page.keyboard.press("Enter")
        self.saved(page)
        new = self.written("Could two of us carry her?")
        self.assertEqual((new["parent"], new["side"]), ("ros", "down"))
        self.assertGreater(self.thing(page, new["id"]).bounding_box()["y"], self.thing(page, "ros").bounding_box()["y"])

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
        to = self.thing(page, "eat-cost").bounding_box()
        self.drag(page, "ask", to["x"] + to["width"] + 45, to["y"] + 8)
        self.saved(page)
        self.assertEqual(self.node("ask")["parent"], "eat-cost")

    def test_two_far_ideas_are_joined_from_the_menu(self):
        page = self.open()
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

    def test_folded_branch_says_how_much_is_behind_it(self):
        page = self.open()
        self.menu(page, "want", "Fold 16")
        expect(self.thing(page, "surprise")).to_be_hidden()
        expect(self.thing(page, "want").get_by_role("button", name="Unfold 16")).to_have_text("16")

    def test_number_of_a_folded_branch_stands_clear_whichever_way_the_tree_grows(self):
        page = self.open()
        self.menu(page, "do", re.compile("^Fold"))
        for way in ("along a line", "to the right", "to both sides", "downward"):
            with self.subTest(way):
                if way != "along a line":
                    page.mouse.click(8, 300, button="right")
                    page.get_by_role("menuitem", name="Let it grow " + way).click()
                self.assertEqual(page.evaluate("""() => {
                    const box = e => e.getBoundingClientRect(), all = [...document.querySelectorAll('.n:not([hidden])')];
                    return [...document.querySelectorAll('.n:not([hidden]) > .twist.shut')].filter(m => { const b = box(m);
                        return b.left < 0 || b.top < 0 || b.right > innerWidth || b.bottom > innerHeight || all.some(e => { const o = box(e);
                            return b.left < o.right - 1 && o.left < b.right - 1 && b.top < o.bottom - 1 && o.top < b.bottom - 1; }); }).map(m => m.parentNode.dataset.id); }"""), [])

    def test_open_idea_leaves_the_way_to_it_in_view(self):
        page = self.open()
        self.agent("propose", "fuss", "--title", "Ask him first", "--why", "He said no fuss.", "--against", "It gives the surprise away.")
        child = next(n["id"] for n in self.board()["nodes"].values() if n["key"] == "Ask him first")
        self.thing(page, child).click()
        for nid in ("want", "fuss", child):
            expect(self.thing(page, nid)).not_to_contain_class("dim")
            expect(self.thing(page, nid)).not_to_contain_class("under")

    def test_what_waits_for_the_person_is_not_folded_away(self):
        b = self.board()
        for i in range(120):
            b["nodes"]["more%d" % i] = dict(b["nodes"]["ask"], id="more%d" % i, parent="four", order=10 + i)
        (self.folder / "board.json").write_text(json.dumps(b), encoding="utf-8")
        page = self.open()
        expect(self.thing(page, "more1")).to_be_hidden()
        expect(self.thing(page, "tell")).to_be_visible()

    def test_words_and_sources_beside_an_open_idea_are_in_the_window(self):
        page = self.open()
        self.thing(page, "four").click()
        source = self.thing(page, "src-chat").bounding_box()
        self.assertGreaterEqual(source["x"], 0)
        self.assertLessEqual(source["x"] + source["width"], 1440)

    def test_menu_opens_on_the_focused_idea_from_the_keyboard(self):
        page = self.open()
        self.thing(page, "money").focus()
        page.keyboard.press("Shift+F10")
        expect(page.locator("#menu button").first).to_be_focused()

    def test_selected_text_keeps_the_menu_of_the_browser(self):
        page = self.open()
        self.thing(page, "money").click()
        page.locator(".drop textarea").click(button="right")
        expect(page.locator("#menu")).to_be_hidden()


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

    def test_tap_opens_an_idea(self):
        page = self.phone()
        self.thing(page, "surprise").tap()
        expect(self.thing(page, "surprise").locator(".drop")).to_be_visible()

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
        expect(page.locator(".drop")).to_have_count(0)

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
        return next(json.loads(x[5:]) for x in events if x.startswith(b"data:"))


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
