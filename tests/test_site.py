import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import build_site
from workbench import __version__, core, nextstep, planner, state, walkthrough


class DemoSiteTests(unittest.TestCase):
    def test_reopening_one_check_keeps_independent_approvals(self):
        for lang in ("en", "zh"):
            html = build_site.homepage(lang)
            case = json.loads(re.search(r'id="case-states">(.*?)</script>', html)[1])
            self.assertEqual(case, walkthrough.example(lang))
            before, after = (case[k]["statuses"] for k in ("accepted", "reopened"))
            self.assertEqual(before, dict.fromkeys(case["titles"], "done"))
            self.assertEqual(len(before), 4)
            self.assertLess(html.index('id="case"'), html.index('id="workflow"'))
            self.assertIn('class="primary" href="#case"', html)
            self.assertEqual(case["commit"][:7], "7e95c03")
            self.assertNotIn("brief", case["accepted"])
            verify = case["verify"]
            reason = verify["finding"]["decision"]["reason"]
            self.assertIn(reason, verify["html"])
            self.assertIn(reason, verify["brief"])
            self.assertIn("workbench/__main__.py:33-45", verify["brief"])
            revised = case["verifyReopened"]
            self.assertEqual(revised["finding"], case["reopened"]["finding"])
            self.assertIn(reason, revised["html"])
            self.assertNotIn(reason, revised["brief"])
            self.assertNotIn("__main__.py", revised["brief"])
            self.assertIn("tests/test_first_run.py:183-224", revised["brief"])
            for stage, count in (("accepted", 4), ("reopened", 2)):
                report = case[stage]["html"]
                self.assertIn(f"<strong>{count}/4</strong>", report)
                self.assertIn("workbench/__main__.py:33-45", report)
                self.assertIn("tests/test_first_run.py:183-224", report)
                issue = case[stage]["finding"]
                self.assertEqual(issue["verdict"], "skip" if count == 4 else "verify")
                self.assertEqual(len(issue["sources"]), 3 if count == 4 else 2)
                self.assertEqual(bool(issue["decision"]), count == 4)
                # Reopen invalidates two completions, one assessment and one decision.
                self.assertEqual(
                    report.count('class="badge superseded"'), 0 if count == 4 else 4
                )
                self.assertNotIn("<script", report)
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
                self.assertIn(f'href="{build_site.REPO}/discussions/3"', html)
                self.assertIn(f"/download/v{__version__}/codex-flow-skill.zip", html)
                self.assertIn(f"/blob/v{__version__}/docs/click-review.md", html)
                self.assertIn('id="skill-prompt">$codex-flow ', html)
                self.assertIn('id="copy-trial" disabled', html)
                self.assertIn('id="trial-detail"', html)
                self.assertIn('id="project-feedback" href="#trial"', html)
                self.assertIn(
                    'id="trial-summary" for="trial-host trial-outcome trial-detail trial-time"',
                    html,
                )
                self.assertNotIn("/discussions/3?", html)
                self.assertNotIn("<form", html)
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
