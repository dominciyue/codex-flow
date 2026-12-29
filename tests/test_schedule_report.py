import re
import unittest
from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
from html.parser import HTMLParser
from unittest.mock import patch

from workbench import capacity, core, schedule_report


class Document(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.elements = []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

    def attrs(self, tag):
        return [attrs for name, attrs in self.elements if name == tag]


class ScheduleReportTests(unittest.TestCase):
    def setUp(self):
        self.plan = core.read_plan(core.DEFAULT)

    def test_every_choice_matches_capacity_and_defaults_to_current(self):
        original = deepcopy(self.plan)
        expected = capacity.analyze(self.plan)
        with patch.object(capacity, "analyze", wraps=capacity.analyze) as analyze:
            text = schedule_report.render(self.plan)
            analyze.assert_called_once_with(self.plan)
        self.assertEqual(self.plan, original)
        self.assertEqual(text, schedule_report.render(self.plan, "en"))
        document = Document(text)
        radios = document.attrs("input")
        self.assertEqual([r["value"] for r in radios], list("123456"))
        self.assertEqual({(r["name"], r["type"]) for r in radios}, {("limit", "radio")})
        self.assertEqual([r["id"] for r in radios], [a["for"] for a in document.attrs("label")])
        self.assertEqual(
            [int(r["value"]) for r in radios if "checked" in r], [expected["current_limit"]]
        )
        self.assertIn(f"Suggested limit {expected['best_limit']}", text)
        self.assertIn(" → ".join(expected["critical_path"]), text)
        self.assertIn("@media print", text)
        self.assertIn("input:focus-visible+label", text)
        panels = re.findall(r'<ol class="([^"]+)">(.*?)</ol>', text)
        for row in expected["scenarios"]:
            n = row["limit"]
            self.assertIn(f"#limit-{n}:checked~.s{n}", text)
            (body,) = [html for names, html in panels if f"s{n}" in names.split()]
            actual = [
                re.findall(r"<code>(.*?)</code>", li)
                for li in re.findall(r"<li>(.*?)</li>", body)
            ]
            self.assertEqual(actual, row["waves"])

    def test_offline_policy_and_private_fields(self):
        plan = self.plan
        plan.update(title="private-plan", goal="private-goal", fingerprint="private-hash")
        plan["events"] = ["private-event"]
        task = plan["tasks"][0]
        task.update(
            title='A\n</style><script>"&链接 https://private.invalid/abc \u202e',
            objective="private-objective",
            reads=["private-read"],
            acceptance=["private-check"],
            status="private-status",
            evidence=["private-proof"],
            unknown="private-extra",
        )
        plan["tasks"][1]["title"] = "长" * 5000 + "private-tail"
        text = schedule_report.render(plan)
        self.assertNotIn("private-", text)
        self.assertNotIn("private.invalid", text)
        self.assertNotIn("\u202e", text)
        self.assertIn("A &lt;/style&gt;&lt;script&gt;&quot;&amp;链接", text)
        self.assertIn("长" * 71 + "…", text)
        self.assertIn("Check task IDs and short titles", text)
        document = Document(text)
        for tag, attrs in document.elements:
            self.assertNotIn(tag, {"script", "form", "iframe", "object", "link", "img", "a"})
            self.assertFalse(any(k.startswith("on") or k in {"src", "href"} for k in attrs))
        (policy,) = [
            a["content"]
            for a in document.attrs("meta")
            if a.get("http-equiv") == "Content-Security-Policy"
        ]
        for directive in ("default-src", "script-src", "form-action", "base-uri"):
            self.assertIn(f"{directive} 'none'", policy)
        (css,) = re.findall("<style>(.*?)</style>", text, re.S)
        digest = b64encode(sha256(css.encode()).digest()).decode()
        self.assertIn(f"style-src 'sha256-{digest}'", policy)
        self.assertNotRegex(css, r"@import|url\(")

    def test_chinese_conflict_pairs_without_paths(self):
        tasks = {t["id"]: t for t in self.plan["tasks"]}
        tasks["plan-test"]["writes"] = ["private-path"]
        tasks["meter-test"]["writes"] = ["private-path/file"]
        text = schedule_report.render(self.plan, "zh")
        self.assertIn('lang="zh-CN"', text)
        self.assertIn("文件冲突对 · 1", text)
        self.assertIn("plan-test</code> ↔ <code>meter-test", text)
        self.assertIn("最长依赖链", text)
        self.assertIn("转发前请检查任务 ID 和短标题", text)
        self.assertNotIn("private-path", text)

    def test_large_serial_plan_shares_rows_and_indexes_titles_once(self):
        self.plan["tasks"] = [
            dict(
                self.plan["tasks"][0],
                id=f"step-{i}",
                title=f"Unique step {i:04}",
                role="verify",
                reads=[],
                writes=[],
                depends_on=[f"step-{i - 1}"] if i else [],
            )
            for i in range(1000)
        ]
        text = schedule_report.render(self.plan)
        self.assertEqual(text.count("<ol "), 1)
        self.assertEqual(text.count("<li>"), 1000)
        self.assertEqual(text.count("Unique step "), 1000)
        self.assertLess(len(text.encode()), 220_000)
        self.assertIn("No file conflicts", text)
        self.assertIn("Suggested limit 1", text)

    def test_invalid_plan_is_rejected(self):
        with self.assertRaises(ValueError):
            schedule_report.render({**self.plan, "max_parallel": 7})
