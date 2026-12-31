"""Entry points that should work before the first task is assigned."""

from contextlib import chdir, redirect_stdout
import io
import json
from pathlib import Path
import shlex
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from workbench import cli_hints, core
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

    def follow(self, command, *extra):
        program, *args = shlex.split(command)
        self.assertEqual(program, "codex-flow")
        return output(*args, *extra)

    def test_printed_commands_stay_in_the_selected_project_with_colliding_ids(self):
        project = Path("审查 B")
        project.mkdir()
        for folder, note in [(Path.cwd(), "Wrong workspace"), (project, "Right workspace")]:
            (folder / "main.py").touch()
            args = ["--root", str(folder)]
            output("init", *args)
            responses = [note, "main.py:1", "1", "2", "", "save"]
            with patch("builtins.input", side_effect=responses):
                saved = output("record", "--triage", *args)
        for action in ("findings F3", "report"):
            line = next(line for line in saved.splitlines() if f"codex-flow {action}" in line)
            report = self.follow(line.split(" · ")[-1])
            self.assertIn("Right workspace", report)
            self.assertNotIn("Wrong workspace", report)
        output("reopen", "source-1", "--root", str(project), "--note", "Check again")
        listing = output("plans", "--root", str(project))
        self.assertNotIn("--lang", listing.splitlines()[1])
        result = json.loads(self.follow(listing.splitlines()[1], "--json"))
        self.assertEqual((result["revision"], result["batch"]), (4, ["source-1"]))
        listing = output("plans", "--root", str(project), "--lang", "zh")
        self.assertIn("--lang zh", listing.splitlines()[1])
        self.assertIn("已完成 0/1", self.follow(listing.splitlines()[1]))
        self.assertEqual(json.loads(output("next", "--json"))["revision"], 3)
        with patch("builtins.input", side_effect=["Rechecked", "main.py:2", "", "save"]):
            saved = output("record", "--triage", "--root", str(project))
        self.assertNotIn("codex-flow finding ", saved)
        self.assertIn("codex-flow report", saved)

    def test_reopen_and_progress_accept_the_same_language_as_record(self):
        Path("main.py").touch()
        Path("test_main.py").touch()
        output("init")
        args = ["--lang", "zh"]

        def progress(*command):
            result = json.loads(output(*command, *args))
            self.assertIn("等待", result["wait"]["synthesis"])
            return result

        progress("start", "source-1")
        progress("block", "source-1", "--note", "等待复核")
        progress("retry", "source-1")
        progress("start", "source-1")
        progress("finish", "source-1", "--note", "核对入口", "--evidence", "main.py:1")
        reopened = progress("reopen", "source-1", "--note", "入口有改动")
        self.assertEqual(reopened, progress("status"))
        self.assertEqual(reopened["revision"], 6)
        self.assertIn("source-1", reopened["batch"])
        english = json.loads(output("status"))
        self.assertIn("Waiting for", english["wait"]["synthesis"])
        self.assertEqual(english["statuses"], reopened["statuses"])

    def test_initialized_plan_and_custom_state_follow_the_caller_paths(self):
        project = Path("repo B")
        project.mkdir()
        (project / "main.py").touch()
        args = ["--root", str(project)]
        name = "plans/another plan.json"
        new = json.loads(output("init", "--output", name, *args))
        self.assertEqual(
            json.loads(self.follow(new["next_command"], "--json"))["batch"], ["source-1"]
        )
        with self.assertRaisesRegex(FileNotFoundError, "current working directory"):
            output("next", "--plan", name, *args)
        target = Path("custom progress.json")
        with patch("builtins.input", side_effect=["Checked", "main.py:2", "save"]):
            saved = output("record", "--plan", new["plan"], "--state", str(target), *args)
        command = next(line for line in saved.splitlines() if "codex-flow finding " in line)
        command = command.split(" · ")[-1]
        self.assertIn("--revision 2", command)
        self.follow(command)
        with self.assertRaisesRegex(ValueError, "版本冲突"):
            self.follow(command)
        self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["revision"], 3)
        self.assertFalse((project / target).exists())
        self.assertFalse((project / "plans/another plan.state.json").exists())

    def test_init_refuses_to_adopt_orphaned_evidence_and_respects_a_writer_lock(self):
        Path("main.py").touch()
        output("init")
        output("start", "source-1")
        output("finish", "source-1", "--note", "Prior project", "--evidence", "main.py:9")
        orphan = Path(".workbench/plan.state.json")
        original = orphan.read_bytes()
        Path(".workbench/plan.json").unlink()
        with self.assertRaisesRegex(FileExistsError, "原文件未改动") as failure:
            output("init", "--lang", "zh")
        self.assertFalse(Path(".workbench/plan.json").exists())
        self.assertEqual(orphan.read_bytes(), original)
        lock = Path(".workbench/plan.state.json.lock")
        self.assertFalse(lock.exists())
        lock.write_bytes(b"active")
        with self.assertRaisesRegex(FileExistsError, "locked"):
            output("init")
        self.assertEqual(lock.read_bytes(), b"active")
        self.assertIn("另开一次审查", str(failure.exception))
        created = json.loads(self.follow(str(failure.exception).splitlines()[-1]))
        listing = json.loads(output("plans", "--json"))
        self.assertEqual(len(listing["plans"]), 1)
        self.assertEqual(listing["plans"][0]["revision"], 0)
        self.assertEqual(
            json.loads(self.follow(created["next_command"], "--json"))["completed"], 0
        )
        self.assertEqual(orphan.read_bytes(), original)

    def test_control_characters_never_form_a_runnable_hint(self):
        for name in ("line\nbreak", "bad\x1b", "path\u202e"):
            self.assertIsNone(cli_hints.command("next", root=Path(name)))
        for name in ("$HOME", "a%tmp%b", "x!y", "a&b", "p`q"):
            self.assertIsNone(cli_hints._argument(Path(name), windows=True))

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

    def test_preview_and_zip_share_the_live_demo_briefs_in_both_languages(self):
        from workbench.server import Project

        output("start", "map")
        project = Project(core.DEFAULT, setup_root=self.root)
        progress = self.root / ".workbench/demo.state.json"
        before = progress.read_bytes()
        for language, heading in [("en", "# Task brief"), ("zh", "# 任务简报")]:
            with self.subTest(language=language):
                flags = ["--lang", language]
                options = {"language": language, **project.handle("revision", {})}
                rows = project.handle("briefs", options)["briefs"]
                self.assertNotIn("map", [row["id"] for row in rows])
                expected = [row["text"] for row in rows]
                self.assertTrue(expected[0].startswith(heading))
                self.assertEqual(output("brief", *flags).rstrip("\n"), expected[0])
                self.assertEqual(
                    output("brief", "--batch", *flags), "\n\n---\n\n".join(expected) + "\n"
                )
                previews = json.loads(output("dispatch", *flags))
                self.assertEqual([row["prompt"] for row in previews], expected)
                output("bundle", "--out", language + ".zip", *flags)
                with ZipFile(language + ".zip") as archive:
                    texts = [
                        archive.read(n).decode()
                        for n in archive.namelist()
                        if n.endswith(".txt")
                    ]
                self.assertEqual(texts, expected)
        self.assertEqual(progress.read_bytes(), before)

    def test_language_override_cannot_change_demo_scope(self):
        display = core.read_plan(core.DEMO_EN)
        display["tasks"][0]["reads"].append("another-folder")
        changed = self.root / "changed.json"
        changed.write_text(json.dumps(display), encoding="utf-8")
        with (
            patch.object(core, "DEMO_EN", changed),
            patch("workbench.dispatch.run_batch") as run,
        ):
            for command in ("brief", "dispatch"):
                with (
                    self.subTest(command=command),
                    self.assertRaisesRegex(ValueError, "Display tasks"),
                ):
                    output(command, "--lang", "en")
            run.assert_not_called()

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

    def test_selected_root_follows_a_review_through_handoff(self):
        project = self.root / "another project"
        project.mkdir()
        (project / "main.py").touch()
        flags = ["--root", str(project)]
        output("init", *flags)
        batch = json.loads(output("next", "--json", *flags))
        self.assertFalse(batch["demo"])
        task = batch["batch"][0]
        preview = json.loads(output("dispatch", *flags))
        self.assertEqual(preview[0]["prompt"], output("brief", task, *flags).strip())
        output("start", task, *flags)
        output("finish", task, "--note", "Reviewed", "--evidence", "main.py:3", *flags)
        self.assertEqual(json.loads(output("status", *flags))["revision"], 2)
        output("report", "--out", "handoff.md", *flags)
        self.assertIn("main.py:3", Path("handoff.md").read_text(encoding="utf-8"))
        self.assertFalse(Path(".workbench").exists())
        self.assertTrue((project / ".workbench/plan.state.json").is_file())
        self.assertFalse(json.loads(output("capacity", "--json", *flags))["demo"])
        with self.assertRaisesRegex(ValueError, "existing project"):
            output("start", "map", "--root", "missing")

    def test_selected_root_keeps_demo_progress_separate(self):
        project = self.root / "empty"
        project.mkdir()
        flags = ["--root", str(project)]
        output("start", "map", *flags)
        self.assertTrue((project / ".workbench/demo.state.json").is_file())
        self.assertEqual(json.loads(output("next", "--json", *flags))["revision"], 1)
        self.assertNotIn("map", [row["id"] for row in json.loads(output("dispatch", *flags))])
        self.assertEqual(json.loads(output("next", "--json"))["revision"], 0)
        self.assertFalse(Path(".workbench").exists())

    def test_parent_and_sibling_roots_work_from_the_extracted_directory(self):
        target = self.root / "审查 project"
        tool = self.root / "downloads" / "Codex-Flow"
        target.mkdir()
        tool.mkdir(parents=True)
        (target / "README.md").touch()
        (target / "main.py").touch()
        flags = ["--root", "../../审查 project"]
        with chdir(tool):
            preview = json.loads(output("init", "--preview", *flags))
            self.assertFalse((target / ".workbench").exists())
            output("init", *flags)
            plan = target / ".workbench" / "plan.json"
            self.assertEqual(core.read_plan(plan), preview)
            listing = json.loads(output("plans", "--json", *flags))
            self.assertEqual(listing["skipped"], 0)
            self.assertEqual([p["key"] for p in listing["plans"]], ["main"])
            batch = json.loads(output("next", "--json", *flags))["batch"]
            self.assertEqual(batch, listing["plans"][0]["batch"])
            self.assertTrue(output("brief", "--batch", *flags))
            with patch("workbench.server.make_server") as host:
                output("serve", *flags)
            project = host.call_args.args[0]
            self.assertEqual(project.setup_root, target)
            self.assertEqual(project.handle("data", {})["plan"], preview)
            saved = project.handle("create", {"plan": preview})
            copy = target / ".workbench" / "plans" / (saved["key"] + ".json")
            self.assertTrue(copy.is_file())
            self.assertFalse((tool / ".workbench").exists())
        child = target / "src"
        child.mkdir()
        with chdir(child):
            self.assertEqual(
                len(json.loads(output("plans", "--json", "--root", ".."))["plans"]), 2
            )

    def test_parent_prefix_does_not_simplify_named_components(self):
        tool = self.root / "tool"
        tool.mkdir()
        with chdir(tool), self.assertRaises(ValueError):
            output("init", "--root", "../tool/..")
        self.assertFalse((self.root / ".workbench").exists())

    def test_brief_explains_when_no_work_can_start(self):
        Path("main.py").touch()
        output("init")
        task = json.loads(output("next", "--json"))["batch"][0]
        output("start", task)
        self.assertIn("In progress", output("brief"))
        output("finish", task, "--note", "Checked", "--evidence", "main.py:1")
        self.assertIn("All tasks complete", output("brief"))
        self.assertIn("main.py", output("brief", task))
