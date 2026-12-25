import copy
import re
import unittest

from workbench import graph, state


def task(tid, title, *deps):
    return {
        "id": tid,
        "title": title,
        "depends_on": list(deps),
        "role": "verify",
        "objective": "private-objective",
        "reads": ["private-file"],
        "writes": [],
        "acceptance": ["private-criteria"],
    }


def plan_with(*tasks):
    return {
        "title": "private-plan",
        "goal": "private-goal",
        "max_parallel": 2,
        "tasks": list(tasks),
    }


FORMATS = ("mermaid", "markdown", "dot")


class GraphTests(unittest.TestCase):
    def setUp(self):
        # Forward references, reserved words, tied paths and a direct shortcut.
        self.plan = plan_with(
            task("end", "收尾", "style", "class", "graph"),
            task("graph", "Inspect"),
            task("class", "Check", "graph"),
            task("style", "Review", "graph"),
            task("node", "Document", "graph"),
        )
        p = self.plan
        s = state.transition(p, state.initial(p), "graph", "start")
        s = state.transition(p, s, "graph", "finish", "private-note", ["private-evidence"])
        s = state.transition(p, s, "class", "start")
        s = state.transition(p, s, "class", "block", "private-reason")
        self.snapshot = state.transition(p, s, "style", "start")

    def test_actual_status_per_task_and_no_private_fields(self):
        statuses = ("pending", "done", "blocked", "running", "ready")
        before = copy.deepcopy((self.plan, self.snapshot))
        for fmt in FORMATS:
            with self.subTest(fmt=fmt):
                text = graph.render(self.plan, self.snapshot, format=fmt)
                self.assertEqual(text, graph.render(self.plan, self.snapshot, format=fmt))
                self.assertTrue(text.endswith("\n"))
                self.assertNotIn("private-", text)
                self.assertIn("critical path", text)
                for i, (t, status) in enumerate(zip(self.plan["tasks"], statuses, strict=True)):
                    tid, title = t["id"], t["title"]
                    if fmt == "dot":
                        self.assertIn(f'n{i} [label="{tid} · {status}\\n{title}"', text)
                    else:
                        self.assertIn(f'n{i}["{tid} · {status} · {title}"]', text)
                    if fmt == "markdown":
                        self.assertIn(f"- `{tid}` **{status}** · `{title}`", text)
        self.assertEqual((self.plan, self.snapshot), before)

    def test_same_dependencies_and_critical_path_in_each_format(self):
        diagram = graph.render(self.plan, self.snapshot)
        markdown = graph.render(self.plan, self.snapshot, format="markdown")
        dot = graph.render(self.plan, self.snapshot, format="dot")
        self.assertTrue(diagram.startswith("flowchart TD\n"))
        self.assertNotIn("```", diagram)
        self.assertTrue(markdown.startswith(f"```mermaid\n{diagram}```\n"))
        self.assertTrue(dot.startswith("digraph tasks {\n"))
        self.assertTrue(dot.endswith("}\n"))
        expected = [
            ("n3", "n0", False),
            ("n2", "n0", True),
            ("n1", "n0", False),
            ("n1", "n2", True),
            ("n1", "n3", False),
            ("n1", "n4", False),
        ]
        arrows = re.findall(r"^ +(n\d+) (-->|==>) (n\d+)$", diagram, re.MULTILINE)
        self.assertCountEqual([(a, b, op == "==>") for a, op, b in arrows], expected)
        arrows = re.findall(r"^ +(n\d+) -> (n\d+)( \[penwidth=3\])?;$", dot, re.MULTILINE)
        self.assertCountEqual([(a, b, bool(style)) for a, b, style in arrows], expected)

    def test_untrusted_titles_are_plain_single_line_labels(self):
        p = plan_with(
            task("end", '中文\r\n\t标题"] --> x\n```\n%%{init:bad}%% <b>&#quot; \\N\x00\u202e'),
            task("click", 'x"];\n fake -> graph [label="bad', "end"),
            task("long", "长" * 10000 + "secret-tail"),
        )
        s = state.initial(p)
        for fmt in FORMATS:
            with self.subTest(fmt=fmt):
                text = graph.render(p, s, format=fmt)
                self.assertIn("中文 标题", text)
                self.assertNotIn("\x00", text)
                self.assertNotIn("\u202e", text)
                self.assertNotIn("secret-tail", text)
                self.assertIn("长" * 71 + "…", text)
                self.assertNotIn("长" * 72, text)
                self.assertNotIn("\n fake", text)
                if fmt == "dot":
                    self.assertIn(r"标题\"] --> x", text)
                    self.assertIn(r"\\N", text)
                    self.assertIn(r"x\"]; fake -> graph [label=\"bad", text)
                else:
                    self.assertEqual(text.count("```"), 2 if fmt == "markdown" else 0)
                    diagram = text.split("\n```")[0]
                    for token in ('"] --> x', "%%", "<b>", "&#quot;", "\\N"):
                        self.assertNotIn(token, diagram)
                    self.assertEqual(len(re.findall(r'^ +n\d+\["[^"]*"\]$', diagram, re.M)), 3)

    def test_links_removed_before_truncation(self):
        for link in (
            "[docs](hTtPs://private.invalid/path)",
            "//private.invalid/file",
            "ftp://private.invalid",
            "www.private.invalid",
            "mailto:private@example.org",
            "private.invalid/path",
            "java\u200bscript:private()",
            "data:text/plain,private",
            "custom+scheme://private",
            "magnet:?private",
            "https://" + "private" * 100,
        ):
            with self.subTest(link=link):
                p = plan_with(task("link", f"See {link} here"))
                for fmt in FORMATS:
                    text = graph.render(p, state.initial(p), format=fmt)
                    self.assertNotIn("private", text)
                    self.assertNotIn("://", text)
                    self.assertIn("See ", text)
                    self.assertIn(" here", text)

    def test_bad_format_and_mismatched_snapshot(self):
        with self.assertRaisesRegex(ValueError, "format"):
            graph.render(self.plan, self.snapshot, format="html")
        self.plan["tasks"][0]["title"] = "Different plan"
        with self.assertRaises(ValueError):
            graph.render(self.plan, self.snapshot)
