"""Plan-free briefs against real local repositories. No model or network required."""

import json
import shlex
import shutil
import subprocess
import unittest
from contextlib import chdir, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from workbench.__main__ import main


@unittest.skipUnless(shutil.which("git"), "requires Git")
class ChangedReviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.flow = self.root / ".workbench"
        self.git("init", "-q")
        self.git("config", "user.name", "Local reviewer")
        self.git("config", "user.email", "review@example.invalid")
        for name in ["README.md", "src/main.py", "src/keep.py", "src/old.py", "src/gone.py"]:
            self.put(name, f"original {name}")
        self.git("add", ".")
        self.git("-c", "commit.gpgsign=false", "commit", "-qm", "initial")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def put(self, name, text="DO_NOT_INCLUDE_FILE_CONTENT"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def cli(self, *args):
        with redirect_stdout(StringIO()) as stream:
            self.assertEqual(main([*args, "--root", str(self.root)]), 0)
        return stream.getvalue()

    def test_first_briefs_are_read_only_and_match_the_saved_batch(self):
        self.put("src/main.py", "staged value")
        self.git("add", "src/main.py")
        self.put("src/main.py")
        self.put("README.md")
        self.put("docs/开发 指南.md")
        self.put("tests/test_main.py")
        index = self.root / ".git/index"
        before = index.read_bytes()
        with (
            patch("workbench.core.read_plan") as read,
            patch("workbench.state.load") as load,
            patch("workbench.dispatch.run_batch") as dispatch,
        ):
            briefs = self.cli("brief", "--changed")
            opts = ["init", "--changed", "--max-parallel", "6"]
            preview = json.loads(self.cli(*opts, "--preview"))
            read.assert_not_called()
            load.assert_not_called()
            dispatch.assert_not_called()
        self.assertFalse(self.flow.exists())
        self.assertEqual(index.read_bytes(), before)
        self.assertEqual(briefs.count("# Task brief"), 3)
        self.assertEqual(briefs.count("Write: Read only"), 3)
        self.assertIn("Staged versions may differ", briefs)
        for name in ["README.md", "src/main.py", "tests/test_main.py", "docs/开发 指南.md"]:
            self.assertIn(name, briefs)
        for text in [
            "DO_NOT_INCLUDE_FILE_CONTENT",
            "staged value",
            "keep.py",
            "Review summary",
        ]:
            self.assertNotIn(text, briefs)
        *tasks, synthesis = preview["tasks"]
        self.assertEqual(synthesis["depends_on"], [t["id"] for t in tasks])
        self.assertTrue(all(t["writes"] == [] for t in preview["tasks"]))
        saved = json.loads(self.cli(*opts))
        self.assertEqual(saved["goal"], preview["goal"])
        self.assertEqual(json.loads(Path(saved["plan"]).read_text("utf-8")), preview)
        self.assertEqual(briefs, self.cli("brief", "--batch"))
        self.assertEqual(briefs, self.cli("brief", "--changed"))
        self.assertFalse((self.flow / "plan.state.json").exists())
        with self.assertRaises(FileExistsError):
            self.cli(*opts)

    def test_changed_styles_and_json_with_generated_and_private_neighbors(self):
        included = [
            "web/layout.css",
            "web/theme.scss",
            "web/grid.less",
            "web/app.sass",
            "i18n/中文.json",
            "i18n/reporting.json",
            "web/output.schema.json",
        ]
        omitted = [
            "web/layout.min.css",
            "web/bundle.generated.scss",
            "node_modules/style.css",
            "login.json",
            "nested/auth.json",
            "service-account.json",
            "access_token.json",
            "private/settings.json",
            ".env.json",
            "package-lock.json",
            "plan.state.json",
            "review-01.json",
            "receipts/latest.json",
            "output.json",
            "reports/report.json",
            "results.json",
            "coverage-final.json",
            "coverage-summary.json",
            "web/test-results.json",
            "data/cookies.json",
            "data/session.json",
        ]
        for name in included + omitted:
            self.put(name)
        self.git("add", "-f", *included, *omitted)
        index = self.root / ".git/index"
        before = index.read_bytes()
        result = json.loads(self.cli("brief", "--changed", "--json"))
        self.assertCountEqual([f for b in result["briefs"] for f in b["reads"]], included)
        self.assertEqual(
            result["coverage"], {"included": len(included), "total": len(included + omitted)}
        )
        plan = json.loads(self.cli("init", "--changed", "--preview"))
        self.assertCountEqual([f for t in plan["tasks"] for f in t["reads"]], included)
        self.assertNotIn("DO_NOT_INCLUDE_FILE_CONTENT", str(result))
        self.assertEqual(index.read_bytes(), before)
        self.assertFalse(self.flow.exists())

    def test_changed_web_pages_exclude_local_reports_and_session_outputs(self):
        self.put("site/index.html", "original")
        self.git("add", "site/index.html")
        self.git("-c", "commit.gpgsign=false", "commit", "-qm", "website")
        pages = ["site/index.html", "templates/item.htm", "web/help.HTML"]
        omitted = [
            "handoff.zh-CN.html",
            "review-reopened.html",
            "trial.html",
            "example/replay.html",
            "demo.zh-CN.html",
            "receipt.htm",
            "trace-77.html",
            "schedule.en.html",
            "playwright-report/index.html",
            "exports/plan.htm",
            "coverage/index.html",
            "reports/last.html",
            "sessions/view.html",
            "auth/index.html",
            "dist/index.html",
            "pages/view.generated.html",
        ]
        for name in pages + omitted:
            self.put(name)
        self.git("add", "templates/item.htm", "handoff.zh-CN.html")
        before = (self.root / ".git/index").read_bytes()
        packet = json.loads(self.cli("brief", "--changed", "--json"))
        plan = json.loads(self.cli("init", "--preview", "--changed"))
        self.assertCountEqual([f for b in packet["briefs"] for f in b["reads"]], pages)
        self.assertCountEqual([f for t in plan["tasks"] for f in t["reads"]], pages)
        self.assertEqual(packet["coverage"], dict(included=3, total=len(pages + omitted)))
        self.assertNotIn("DO_NOT_INCLUDE_FILE_CONTENT", str(packet))
        self.assertEqual(before, (self.root / ".git/index").read_bytes())
        self.assertFalse(self.flow.exists())

    def test_mixed_style_and_json_edits_include_only_current_paths(self):
        tracked = ["web/base.css", "locale/en.json", "locale/old.json", "web/old.scss"]
        for name in tracked:
            self.put(name, f"original {name}")
        self.git("add", "-f", *tracked)
        self.git("-c", "commit.gpgsign=false", "commit", "-qm", "styles and locales")
        self.put("web/base.css")
        self.put("locale/en.json")
        (self.root / "locale/old.json").unlink()
        self.git("mv", "web/old.scss", "web/new.scss")
        self.put("web/new.less")
        current = ["web/base.css", "locale/en.json", "web/new.scss", "web/new.less"]
        index = self.root / ".git/index"
        before = index.read_bytes()
        result = json.loads(self.cli("brief", "--changed", "--json"))
        self.assertCountEqual([f for b in result["briefs"] for f in b["reads"]], current)
        self.assertEqual(result["coverage"], {"included": 4, "total": 6})
        plan = json.loads(self.cli("init", "--changed", "--preview"))
        self.assertCountEqual([f for t in plan["tasks"] for f in t["reads"]], current)
        self.assertEqual(index.read_bytes(), before)
        self.assertFalse(self.flow.exists())

    def test_duplicate_init_offers_a_new_catalogued_review_without_overwriting(self):
        self.put("src/main.py")
        opts = ["init", "--changed", "--lang", "zh", "--max-parallel", "2"]
        self.cli(*opts)
        self.cli("start", "source-1")
        before = {p.name: p.read_bytes() for p in self.flow.iterdir()}
        self.put("web/theme.css")
        with self.assertRaisesRegex(FileExistsError, "另开一次审查") as failure:
            self.cli(*opts)
        command = str(failure.exception).splitlines()[-1]
        program, *args = shlex.split(command)
        self.assertEqual(program, "codex-flow")
        self.assertIn("--changed", args)
        with TemporaryDirectory() as other, chdir(other), redirect_stdout(StringIO()) as stream:
            self.assertEqual(main(args), 0)
            self.assertFalse(Path(".workbench").exists())
        new = Path(json.loads(stream.getvalue())["plan"])
        plan = json.loads(new.read_text(encoding="utf-8"))
        self.assertEqual((plan["language"], plan["max_parallel"]), ("zh", 2))
        self.assertIn("web/theme.css", str(plan))
        entries = json.loads(self.cli("plans", "--json"))["plans"]
        self.assertEqual([p["revision"] for p in entries], [1, 0])
        self.assertEqual(self.root / entries[-1]["path"], new)
        for name, content in before.items():
            self.assertEqual((self.flow / name).read_bytes(), content)

    def test_rename_deletion_and_excluded_names_report_incomplete_scope(self):
        self.git("mv", "src/old.py", "src/new.py")
        (self.root / "src/gone.py").unlink()
        self.put(".env")
        self.put("access_token.py")
        self.put("photo.png")
        # Stage excluded files too, regardless of the user's global Git ignores.
        self.git("add", "-f", ".env", "access_token.py", "photo.png")
        briefs = self.cli("brief", "--changed")
        self.assertIn("src/new.py", briefs)
        self.assertIn("1 of 6 changed paths", briefs)
        for name in ["old.py", "gone.py", ".env", "access_token.py", "photo.png"]:
            self.assertNotIn(name, briefs)
        zh = self.cli("brief", "--changed", "--lang", "zh")
        self.assertIn("6 条改动路径中的 1 条", zh)
        self.assertIn("写入：无", zh)

    def test_clean_or_unsupported_tree_never_falls_back_to_saved_or_demo_plan(self):
        self.put(".workbench/plan.json", "invalid plan")
        self.put(".workbench/plan.state.json", "invalid progress")
        with self.assertRaisesRegex(ValueError, "No local Git changes"):
            self.cli("brief", "--changed")
        (self.root / "src/gone.py").unlink()
        with self.assertRaisesRegex(ValueError, "No eligible"):
            self.cli("init", "--changed", "--preview")
        self.put("src/keep.py")
        self.assertIn("src/keep.py", self.cli("brief", "--changed"))
        self.assertEqual((self.flow / "plan.json").read_text("utf-8"), "invalid plan")

    def test_scope_cap_is_visible_and_orphaned_progress_is_preserved(self):
        for n in range(25):
            self.put(f"src/module{n}.py")
        self.put(".workbench/plan.state.json", "previous work")
        self.assertIn("24 of 25 changed paths", self.cli("brief", "--changed"))
        with self.assertRaises(FileExistsError):
            self.cli("init", "--changed")
        self.assertFalse((self.flow / "plan.json").exists())
        self.assertFalse((self.flow / "plan.state.json.lock").exists())
        self.assertEqual((self.flow / "plan.state.json").read_text("utf-8"), "previous work")

    def test_rejects_ambiguous_inputs_and_non_root(self):
        for other in [
            ["source-1"],
            ["--pack"],
            ["--keyword", "a"],
            ["--budget", "12000"],
            ["--plan", "plan.json"],
            ["--state", "progress.json"],
        ]:
            with self.subTest(other=other), self.assertRaisesRegex(ValueError, "by itself"):
                self.cli("brief", "--changed", *other)
        with self.assertRaisesRegex(ValueError, "仓库根目录"):
            main(["brief", "--changed", "--root", str(self.root / "src")])
        self.assertFalse(self.flow.exists())
