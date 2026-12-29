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
