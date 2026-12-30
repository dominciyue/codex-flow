import copy
from html.parser import HTMLParser
import unittest

from workbench import core, htmlreport, state


class Page(HTMLParser):
    """Inspect the resulting elements, including anything injected by input."""

    def __init__(self, source):
        super().__init__()
        self.tags = []
        self.ids = []
        self.links = []
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        for name, value in attrs:
            if name == "id":
                self.ids.append(value)
            if name == "href":
                self.links.append(value)


class HtmlReportTests(unittest.TestCase):
    def setUp(self):
        self.plan = core.read_plan(core.DEFAULT)
        self.display = core.read_plan(core.DEMO_EN)
        self.snapshot = state.initial(self.plan)

    def apply(self, *args):
        self.snapshot = state.transition(self.plan, self.snapshot, *args)

    def english(self):
        return htmlreport.render(self.plan, self.snapshot, "en", display=self.display)

    def test_demo_translation_keeps_original_state_and_schedule(self):
        self.apply("map", "start")
        self.apply("map", "finish", "Verified", ["workbench/planner.py:12"])
        self.apply("sources", "start")
        self.apply("sources", "block", "缺少来源")
        self.apply("sample", "start")
        self.display["max_parallel"] = 1
        self.display["tasks"].reverse()
        for task in self.display["tasks"]:
            task["depends_on"] = []
            task["writes"] = ["overlap"]
        inputs = (self.plan, self.snapshot, self.display)
        before = copy.deepcopy(inputs)
        html = self.english()
        self.assertEqual(html, self.english())
        self.assertEqual(inputs, before)
        self.assertTrue(html.endswith("\n"))
        for text in (
            '<html lang="en">',
            self.display["title"],
            "Revision 5",
            "1/8",
            "Parallel limit · 6",
            "Waiting for Verify usage totals",
            "workbench/planner.py:12",
            "缺少来源",
            "Blocked",
            "In progress",
            "Test the scheduler",
            "Acceptance criteria",
        ):
            self.assertIn(text, html)
        self.assertNotIn(self.plan["title"], html)
        batch = html.split('<section id="next">')[1].split("</section>")[0]
        self.assertEqual(Page(batch).links, ["#task-4"])
        zh = htmlreport.render(self.plan, self.snapshot)
        for text in (
            'lang="zh-CN"',
            "交接记录",
            "等待 核对统计口径",
            "阻塞与进行中",
            "已完成与证据",
        ):
            self.assertIn(text, zh)

    def test_static_page_has_only_resolvable_fragment_links(self):
        html = self.english()
        self.assertIn("default-src 'none'", html)
        self.assertIn("@media print", html)
        self.assertIn("No events yet.", html)
        page = Page(html)
        self.assertEqual(len(set(page.ids)), len(page.ids))
        self.assertIn("#history", page.links)
        self.assertIn("#top", page.links)
        for link in page.links:
            self.assertTrue(link.startswith("#"))
            self.assertIn(link[1:], page.ids)
        self.assertIn(("details", {"id": "history"}), page.tags)
        for tag, attrs in page.tags:
            self.assertNotIn(tag, ("script", "link", "img", "iframe", "form", "object", "base"))
            self.assertNotIn("src", attrs)
            self.assertFalse(any(k.startswith("on") for k in attrs))

    def test_untrusted_text_and_extensions_never_create_markup(self):
        payload = """</title><script>alert("x")</script><img src=x onerror='x'>&#60;"""
        self.plan["title"] = self.plan["goal"] = payload
        task = self.plan["tasks"][0]
        task.update(title=payload, objective=payload, acceptance=[payload])
        self.plan["custom"] = task["custom"] = "private-extension"
        self.snapshot = state.initial(self.plan)
        self.apply("map", "start")
        self.apply("map", "finish", payload, [payload, "javascript:alert(1)"])
        self.snapshot["history"][0]["at"] = payload
        self.snapshot["history"][0]["extra"] = "private-extension"
        self.snapshot["tasks"]["map"]["custom"] = "private-extension"
        self.snapshot["custom"] = "private-extension"
        html = htmlreport.render(self.plan, self.snapshot)
        self.assertIn("&lt;/title&gt;&lt;script&gt;alert(&quot;x&quot;)", html)
        self.assertIn("&#x27;x&#x27;&gt;&amp;#60;", html)
        self.assertNotIn("<script", html)
        self.assertNotIn("<img", html)
        self.assertNotIn("private-extension", html)
        self.assertNotIn(self.snapshot["plan_fingerprint"], html)
        self.assertNotIn(task["reads"][0], html)
        self.assertTrue(all(link.startswith("#") for link in Page(html).links))

    def test_absolute_paths_removed_including_history_and_display(self):
        self.display["title"] = "From /Users/hidden-name/notes.txt"
        self.display["tasks"][1]["acceptance"] = [r"See \\hidden-host\share\x.txt"]
        self.apply("map", "start")
        self.apply(
            "map",
            "finish",
            r"Log C:\Hidden Folder\hidden-file.log",
            [
                "file:///tmp/hidden-uri.txt",
                "测试：/home/hidden-account/log",
                "workbench/core.py:42",
                "python -m unittest tests.test_state",
            ],
        )
        self.apply("map", "reopen", "See D:/hidden-folder/a.txt")
        html = self.english()
        self.assertNotIn("hidden-", html)
        self.assertNotIn("Hidden Folder", html)
        self.assertIn("workbench/core.py:42", html)
        self.assertIn("python -m unittest tests.test_state", html)
        self.assertIn("Downstream reset", html)
        self.assertIn("plan-test", html.split("<details")[1])
        self.assertNotIn("workbench/core.py:42", html.split("<details")[0])

    def test_superseded_findings_stay_in_history_after_a_second_review(self):
        self.apply("map", "start")
        self.apply("map", "finish", "first review", ["old-map:1"])
        self.apply("plan-test", "start")
        self.apply("plan-test", "finish", "first tests", ["旧记录\n<b>old-test:2</b>"])
        self.apply("map", "reopen", "new implementation")
        self.apply("map", "start")
        self.apply("map", "finish", "second review", ["new-map:3"])
        before = copy.deepcopy(self.snapshot)
        self.assertEqual(core.dashboard(self.plan, self.snapshot)["superseded_reviews"], [1, 3])
        for language, label in (("en", "Superseded"), ("zh", "已失效")):
            with self.subTest(language=language):
                html = htmlreport.render(self.plan, self.snapshot, language)
                current, history = html.split('<details id="history">')
                self.assertIn("new-map:3", current)
                self.assertNotIn("old-map:1", current)
                self.assertNotIn("old-test:2", current)
                self.assertEqual(history.count(label), 2)
                self.assertIn("旧记录\n&lt;b&gt;old-test:2&lt;/b&gt;", history)
                self.assertIn("old-map:1", history)
                markdown = core.report(self.plan, self.snapshot, language)
                self.assertEqual(markdown.count(label), 2)
                hint = (
                    "Prior evidence in HTML history · 1"
                    if language == "en"
                    else "此前的 1 条证据"
                )
                self.assertEqual(markdown.count(hint), 2)
                self.assertIn("new-map:3", markdown)
                self.assertNotIn("old-map:1", markdown)
                self.assertNotIn("old-test:2", markdown)
        self.assertEqual(self.snapshot, before)

    def test_retry_keeps_the_objective_and_labels_the_previous_blocker(self):
        task = next(item for item in self.plan["tasks"] if item["id"] == "map")
        self.apply("map", "start")
        self.apply("map", "block", "waiting for the source")
        for action, label in (
            (None, "Blocker"),
            ("retry", "Previous note"),
            ("start", "Previous note"),
        ):
            if action:
                self.apply("map", action)
            for report in (
                htmlreport.render(self.plan, self.snapshot, "en").split("<details")[0],
                core.report(self.plan, self.snapshot, "en").split("## History")[0],
            ):
                with self.subTest(action=action, format=report[:5]):
                    self.assertIn(task["objective"], report)
                    self.assertIn("waiting for the source", report)
                    self.assertIn(label, report)

    def test_capacity_file_conflicts_and_completion(self):
        plan = self.display
        plan["max_parallel"] = 1
        self.plan = plan
        self.snapshot = state.initial(plan)
        self.apply("map", "start")
        html = htmlreport.render(plan, self.snapshot)
        self.assertIn("Parallel capacity reached", html)
        self.assertIn("No tasks can start right now.", html)
        plan["max_parallel"] = 2
        plan["tasks"][0].update(role="build", writes=["workbench/usage.py"])
        self.snapshot = state.initial(plan)
        self.apply("map", "start")
        html = htmlreport.render(plan, self.snapshot)
        self.assertIn("File conflict with Map task dependencies", html)
        plan["tasks"] = plan["tasks"][:1]
        self.snapshot = state.initial(plan)
        self.apply("map", "start")
        self.apply("map", "finish", "Passed", ["exit 0"])
        html = htmlreport.render(plan, self.snapshot)
        self.assertIn("All tasks are complete.", html)
        self.assertIn("100%", html)
        for report in (html, core.report(plan, self.snapshot)):
            self.assertIn("Acceptance criteria", report)
            self.assertIn(plan["tasks"][0]["acceptance"][0], report)
            self.assertIn("exit 0", report)

    def test_snapshot_must_match_original_even_with_display(self):
        with self.assertRaises(ValueError):
            htmlreport.render(self.display, self.snapshot, "zh", display=self.plan)

    def test_legacy_events_and_untrusted_translation(self):
        self.apply("sample", "start")
        self.apply("sample", "finish", "Checked", ["usage.py:5"])
        for event in self.snapshot["history"]:
            del event["reset"], event["evidence"]
        self.display["goal"] = "Line 1\r\nLine 2\x00\u202e"
        task = self.display["tasks"][0]
        task["title"] = '<a href="#done">misleading</a>'
        task["objective"] = "Local copy https://untrusted.invalid/bad\nRead this too"
        task["acceptance"] = ["<style>body{display:none}</style>"]
        html = self.english()
        self.assertIn("Line 1\nLine 2</p>", html)
        self.assertIn("Waiting for &lt;a href=&quot;#done&quot;", html)
        self.assertIn("Local copy […]\nRead this too", html)
        self.assertIn("&lt;style&gt;body{display:none}&lt;/style&gt;", html)
        self.assertEqual(html.count("<style>"), 1)
        self.assertEqual(html.count("usage.py:5"), 1)
        self.assertIn("Checked", html.split("<details")[1])
