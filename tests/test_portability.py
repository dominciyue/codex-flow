"""Check the contracts shared by the dashboard, CLI and published examples."""

from contextlib import chdir, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from workbench import core, planner
from workbench.__main__ import main
from workbench.server import Project


class PortableWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(chdir(self.root))

    def cli(self, *args):
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(main(list(args)), 0)
        return out.getvalue()

    def test_new_checkout_preview_and_local_workflow(self):
        (self.root / "README.md").write_text("# Example\n", encoding="utf-8")
        (self.root / "main.py").write_text("print('hello')\n", encoding="utf-8")
        plan = json.loads(self.cli("init", "--preview"))
        self.assertFalse((self.root / ".workbench").exists())
        self.cli("init")
        self.assertEqual(core.read_plan(core.project_plan()), plan)
        self.assertEqual(json.loads(self.cli("check")), planner.analyze(plan))
        with patch("workbench.dispatch.subprocess.Popen") as launch:
            batch = json.loads(
                self.cli("dispatch", "--speed", "fast", "--model", "local/model")
            )
            launch.assert_not_called()
        self.assertCountEqual([job["id"] for job in batch], ["config", "source-1"])
        self.assertEqual([job["id"] for job in batch], json.loads(self.cli("status"))["batch"])
        for job in batch:
            self.assertIn("local/model", job["command"])
            self.assertIn("fast", job["command"])
            self.assertIn("Read only", job["prompt"])
        self.cli("start", "config")
        self.cli("finish", "config", "--note", "Reviewed", "--evidence", "README.md:1")
        self.assertIn("README.md:1", self.cli("brief", "synthesis"))
        self.assertIn("README.md:1", self.cli("report"))
        self.assertTrue((self.root / ".workbench/plan.state.json").is_file())
        with self.assertRaises(FileExistsError):
            self.cli("init")

    def test_language_switch_keeps_demo_state_and_translates_waits(self):
        project = Project(core.DEFAULT)
        en = project.handle("data", {"language": "en"})
        started = project.handle(
            "action",
            {
                "language": "en",
                "task": "map",
                "action": "start",
                "revision": 0,
                "fingerprint": en["state"]["plan_fingerprint"],
            },
        )
        zh = project.handle("data", {"language": "zh"})
        self.assertNotEqual(zh["plan"]["title"], en["plan"]["title"])
        self.assertIn("Waiting for", en["wait"]["plan-test"])
        self.assertIn("等待", zh["wait"]["plan-test"])
        self.assertEqual(zh["state"], started["state"])
        self.assertEqual(zh["statuses"]["map"], "running")
        self.assertTrue((self.root / ".workbench/demo.state.json").exists())
        self.assertNotEqual(core.default_state(core.DEFAULT), core.default_state(core.DEMO_EN))
        self.assertIn("Handoff", started["report"])
        self.assertIn("交接记录", zh["report"])
        self.assertIn(
            "Task brief", project.handle("brief", {"language": "en", "task": "map"})["text"]
        )
        self.assertNotRegex(" ".join(en["usage"]["warnings"]), r"[\u4e00-\u9fff]")

    def test_templates_and_notes_have_matching_translations(self):
        project = Project(core.DEFAULT)
        zh = project.handle("data", {"language": "zh"})
        en = project.handle("data", {"language": "en"})
        for key, source in zh["templates"].items():
            translated = en["templates"][key]
            self.assertEqual(planner.analyze(translated), planner.analyze(source))
            self.assertEqual(core.locale_for(translated), "en")
            for a, b in zip(source["tasks"], translated["tasks"], strict=True):
                for name in ("id", "role", "depends_on", "writes"):
                    self.assertEqual(a[name], b[name])
                if key == "example":
                    self.assertEqual(a["reads"], b["reads"])
        for a, b in zip(core.handbook(), core.handbook("en"), strict=True):
            self.assertEqual(a["id"], b["id"])
            self.assertEqual([x["url"] for x in a["sources"]], [x["url"] for x in b["sources"]])
            if a.get("lab"):
                self.assertEqual(a["command"], b["command"])
                self.assertIn(b["command"], b["steps"])

    def test_custom_plan_is_preserved_and_not_implicitly_selected_elsewhere(self):
        self.cli("init", "--lang", "zh")
        project = Project(core.project_plan())
        self.assertEqual(
            project.handle("data", {"language": "en"})["plan"]["title"], "项目入门审查"
        )
        child = self.root / "nested"
        child.mkdir()
        self.assertEqual(core.project_plan(child), core.DEFAULT)
        self.assertEqual(core.project_plan(self.root), self.root / ".workbench/plan.json")

    def test_documented_plan_is_valid_and_links_exist(self):
        text = (core.BASE / "docs/plan-format.md").read_text(encoding="utf-8")
        snippets = re.findall(r"```json\s*(.*?)\s*```", text, re.S)
        self.assertTrue(snippets)
        for snippet in snippets:
            planner.validate(json.loads(snippet))
        for doc in ("README.md", "README.zh-CN.md", "CONTRIBUTING.md", "recipes/README.md"):
            path = core.BASE / doc
            for link in re.findall(r"\]\(([^)#]+)\)", path.read_text(encoding="utf-8")):
                if "://" not in link:
                    self.assertTrue((path.parent / link).exists(), f"{doc} -> {link}")
