import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import build_site
from workbench import __version__, planner


class DemoSiteTests(unittest.TestCase):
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
            for filename in ("index.html", "zh/index.html"):
                html = (root / filename).read_text(encoding="utf-8")
                self.assertNotIn("<script src=", html)
                self.assertNotIn("fetch(", html)
                self.assertNotIn("localStorage", html)
                self.assertIn('name="description"', html)
                self.assertIn('property="og:image"', html)
                self.assertIn("flow-demo.json", html)

    def test_literal_script_end_cannot_break_the_json_block(self):
        with patch.object(build_site, "demo", return_value=["</script><script>oops()"]):
            html = build_site.render("en")
            self.assertNotIn("</script><script>oops()", html)
            self.assertEqual(
                json.loads(re.search(r'id="fixtures">(.*?)</script>', html)[1]),
                ["</script><script>oops()"],
            )
