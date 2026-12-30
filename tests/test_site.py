import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import build_site
from workbench import __version__, core, nextstep, planner, state


class DemoSiteTests(unittest.TestCase):
    def test_reopening_one_check_keeps_independent_approvals(self):
        for lang in ("en", "zh"):
            html = build_site.homepage(lang)
            before, after = json.loads(re.search(r'id="case-states">(.*?)</script>', html)[1])
            ids = re.findall(r'data-review="([a-z0-9-]+)"', html)
            self.assertEqual(before, dict.fromkeys(ids, "done"))
            self.assertEqual(
                after,
                {
                    "source-1": "ready",
                    "tests": "done",
                    "config": "done",
                    "synthesis": "pending",
                },
            )
            self.assertIn("/docs/review-case.md", html)

    def test_both_public_examples_reproduce_all_twelve_schedules(self):
        for lang in ("en", "zh"):
            html = build_site.render(lang)
            self.assertIn(f"codex_flow_workbench-{__version__}-py3-none-any.whl", html)
            data = re.search(r'id="fixtures">(.*?)</script>', html)[1]
            samples = json.loads(data)
            self.assertEqual(len(samples), 2)
            for scenario, expected in zip(samples, ([8, 5, 4, 4, 4, 4], [8, 5, 5, 5, 5, 5])):
                rows = scenario["report"]["scenarios"]
                self.assertEqual([r["wave_count"] for r in rows], expected)
                for row in rows:
                    plan = {**scenario["plan"], "max_parallel": row["limit"]}
                    self.assertEqual(row["waves"], planner.waves(plan))
                    snapshot = state.initial(plan)
                    batch = nextstep.suggest(plan, snapshot)["batch"]
                    self.assertEqual(row["waves"][0], batch)
                    for tid in batch:
                        self.assertEqual(
                            scenario["briefs"][tid], core.task_prompt(plan, snapshot, tid)
                        )
            self.assertEqual(samples[0]["report"]["conflicts"], [])
            self.assertEqual(samples[1]["report"]["conflicts"], [["plan-test", "meter-test"]])

    def test_standalone_pages_do_not_fetch_assets_or_use_project_data(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch(
                "workbench.core.project_plan",
                side_effect=AssertionError("unexpected project lookup"),
            ),
        ):
            root = Path(temp)
            build_site.build(root)
            for filename in (
                "index.html",
                "zh/index.html",
                "demo/index.html",
                "zh/demo/index.html",
            ):
                html = (root / filename).read_text(encoding="utf-8")
                self.assertNotIn("<script src=", html)
                self.assertNotIn("fetch(", html)
                self.assertNotIn("sessionStorage", html)
                self.assertEqual(html.count("localStorage.setItem("), 1)
                self.assertIn("codex-flow-theme", html)
                self.assertIn('name="description"', html)
                self.assertIn('property="og:image"', html)
                self.assertIn('id="workflow"', html)
                self.assertIn('id="fixtures"', html)
                self.assertIn('id="batch"', html)
                self.assertIn(f'href="{build_site.REPO}/discussions/1"', html)
                suffix = " --lang zh" if filename.startswith("zh/") else ""
                self.assertIn(f"<code>codex-flow brief --changed{suffix}</code>", html)
                self.assertIn("codex-flow brief --batch --plan flow-demo.json", html)
                self.assertIn("Manrope Project Authors", html)
                if "demo/" in filename:
                    self.assertIn("flow-demo.json", html)
                    self.assertIn('id="home" href="../"', html)
                    self.assertNotIn('<section class="hero">', html)
                else:
                    self.assertIn('href="./demo/"', html)
                    self.assertIn('href="#workflow"', html)
                    self.assertIn('<section class="hero">', html)
                    self.assertIn("location.replace", html)
                canonical = build_site.URL + filename.removesuffix("index.html")
                self.assertIn(f'rel="canonical" href="{canonical}"', html)
                self.assertIn(f"<loc>{canonical}</loc>", (root / "sitemap.xml").read_text())
            for lang in ("en", "zh-CN"):
                html = (root / f"schedule.{lang}.html").read_text(encoding="utf-8")
                self.assertIn(f'<html lang="{lang}">', html)
                self.assertNotIn("<script", html)
                self.assertIn('id="limit-6"', html)

    def test_literal_script_end_cannot_break_the_json_block(self):
        with patch.object(build_site, "demo", return_value=["</script><script>oops()"]):
            html = build_site.render("en")
            self.assertNotIn("</script><script>oops()", html)
            self.assertEqual(
                json.loads(re.search(r'id="fixtures">(.*?)</script>', html)[1]),
                ["</script><script>oops()"],
            )
