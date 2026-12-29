"""Entry points that should work before the first task is assigned."""

from contextlib import chdir, redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from workbench import core
from workbench.__main__ import main


def output(*args):
    buf = io.StringIO()
    with redirect_stdout(buf):
        main(list(args))
    return buf.getvalue()


class FirstRunTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.root = Path(temp).resolve()
        self.enterContext(chdir(self.root))

    def test_no_arguments_opens_local_board_on_a_free_port(self):
        with patch("workbench.server.serve") as serve:
            main([])
        opts = serve.call_args.args[0]
        self.assertTrue(opts.open)
        self.assertEqual(opts.port, 0)
        self.assertEqual(opts.setup_root, self.root)
        self.assertEqual(opts.plan, core.DEFAULT)
        self.assertFalse(Path(".workbench").exists())

    def test_selected_root_and_explicit_plan(self):
        folder = self.root / "another project"
        folder.mkdir()
        output("init", "--root", str(folder))
        with patch("workbench.server.serve") as serve:
            main(["serve", "--root", str(folder)])
            opts = serve.call_args.args[0]
            self.assertEqual(opts.setup_root, folder)
            self.assertEqual(opts.plan, folder / ".workbench/plan.json")
            main(["serve", "--plan", str(core.DEFAULT)])
            self.assertIsNone(serve.call_args.args[0].setup_root)
            main(["serve", "--state", "other.json"])
            self.assertIsNone(serve.call_args.args[0].setup_root)
            with self.assertRaisesRegex(ValueError, "existing project"):
                main(["serve", "--root", "missing"])
        self.assertFalse(Path(".workbench").exists())

    def test_demo_translation_keeps_original_state(self):
        output("start", "map")
        en = json.loads(output("next", "--lang", "en", "--json"))
        zh = json.loads(output("next", "--lang", "zh", "--json"))
        self.assertTrue(en["demo"])
        self.assertEqual(en["revision"], 1)
        self.assertEqual(en["batch"], zh["batch"])
        self.assertNotIn("map", en["batch"])
        self.assertNotEqual(en["tasks"][0]["title"], zh["tasks"][0]["title"])
        self.assertIn("Demo plan", output("next", "--lang", "en"))

    def test_board_copies_follow_root_with_explicit_plan_and_state(self):
        folder = self.root / "另一份 project"
        folder.mkdir()
        args = ["serve", "--root", str(folder), "--plan", str(core.DEMO_EN)]
        with patch("workbench.server.make_server") as host:
            output(*args, "--state", "custom.json")
        project = host.call_args.args[0]
        main_data = project.handle("data", {})
        self.assertTrue(main_data["custom_target"])
        self.assertFalse(main_data["setup"]["available"])
        self.assertEqual(project.current("main")[2], Path("custom.json"))
        saved = project.handle("create", {"plan": main_data["plan"]})
        self.assertFalse(saved["custom_target"])
        self.assertFalse(Path(".workbench").exists())
        key = saved["key"]
        relative = f".workbench/plans/{key}.json"
        self.assertTrue((folder / relative).is_file())
        catalog = json.loads(output("plans", "--root", str(folder), "--json"))
        self.assertEqual([p["key"] for p in catalog["plans"]], [key])
        with chdir(folder):
            result = json.loads(output("next", "--plan", relative, "--json"))
            self.assertEqual(result["batch"], saved["batch"])
        with patch("workbench.server.make_server") as host:
            output(*args)
        self.assertIn(key, host.call_args.args[0].choices())

    def test_next_and_brief_never_create_state(self):
        Path("main.py").touch()
        Path("README.md").touch()
        output("init")
        suggestion = json.loads(output("next", "--json"))
        self.assertFalse(suggestion["demo"])
        self.assertEqual(output("brief"), output("brief", suggestion["batch"][0]))
        self.assertEqual(list(Path(".workbench").iterdir()), [Path(".workbench/plan.json")])

    def test_brief_explains_when_no_work_can_start(self):
        Path("main.py").touch()
        output("init")
        task = json.loads(output("next", "--json"))["batch"][0]
        output("start", task)
        self.assertIn("In progress", output("brief"))
        output("finish", task, "--note", "Checked", "--evidence", "main.py:1")
        self.assertIn("All tasks complete", output("brief"))
        self.assertIn("main.py", output("brief", task))
