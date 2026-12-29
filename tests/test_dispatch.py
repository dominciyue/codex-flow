import io
import json
import os
import subprocess
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Event
from unittest.mock import patch

from workbench.__main__ import main
from workbench import core, state
from workbench.dispatch import _codex_executable, run_batch


class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()

    def test_preview_is_ordered_and_does_not_execute(self):
        with (
            patch("workbench.dispatch._codex_executable") as lookup,
            patch("workbench.dispatch.subprocess.Popen") as fake,
        ):
            got = run_batch(self.root, {"b": "二", "a": "一"})
        lookup.assert_not_called()
        fake.assert_not_called()
        self.assertEqual([x["id"] for x in got], ["b", "a"])
        self.assertTrue(all(x["status"] == "preview" for x in got))
        self.assertEqual(
            got[0]["command"],
            [
                "codex",
                "exec",
                "-C",
                str(self.root),
                "--sandbox",
                "read-only",
                "--no-subagents",
                "--ephemeral",
                "--no-read-memories",
                "--color",
                "never",
                "-o",
                "answer.txt",
                "-",
            ],
        )

    def test_each_override_is_independent(self):
        for key, value, switch in (
            ("model", "org/model-v2", "--model"),
            ("speed", "fast", "--service-tier"),
            ("effort", "ultra", "--effort"),
        ):
            with self.subTest(key=key):
                item = run_batch(self.root, {"one": "check"}, **{key: value})[0]
                command = item["command"]
                self.assertEqual(
                    command[command.index("--no-read-memories") + 1 : command.index("--color")],
                    [switch, value],
                )

    def test_overrides_match_preview_and_execution(self):
        options = dict(model="org/model-v2.1:preview", effort="ultra", speed="fast")
        briefs = {"one": "检查代码"}
        preview = run_batch(self.root, briefs, **options)[0]["command"]
        self.assertEqual(
            preview[preview.index("--effort") : preview.index("--color")],
            ["--effort", "ultra", "--model", options["model"], "--service-tier", "fast"],
        )
        executable = str(self.root / "mock codex.exe")
        with (
            patch("workbench.dispatch._codex_executable", return_value=executable),
            patch("workbench.dispatch.subprocess.Popen") as launch,
        ):
            proc = launch.return_value
            proc.returncode = 0

            def respond(data, timeout):
                output = Path(launch.call_args.args[0][-2])
                output.write_text("done", encoding="utf-8")

            proc.communicate.side_effect = respond
            result = run_batch(self.root, briefs, execute=True, **options)[0]
        proc.communicate.assert_called_once_with("检查代码".encode(), timeout=480)
        command = launch.call_args.args[0]
        self.assertEqual(command, [executable, *preview[1:-2], command[-2], "-"])
        self.assertEqual(result["command"], command)
        self.assertEqual(result["answer"], "done")
        self.assertFalse(Path(command[-2]).exists())
        self.assertEqual(launch.call_args.kwargs["cwd"], str(self.root))
        self.assertIs(launch.call_args.kwargs["shell"], False)
        self.assertEqual(launch.call_args.kwargs["stderr"], subprocess.DEVNULL)

    def test_execute_does_not_fall_back_to_demo(self):
        (self.root / ".git").mkdir()
        with patch("workbench.dispatch.run_batch") as run:
            with self.assertRaisesRegex(ValueError, "No project plan"):
                main(["dispatch", "--root", str(self.root), "--execute"])
            run.assert_not_called()

    def test_mixed_batch_explains_manual_work_without_polluting_json(self):
        plan = core.read_plan(core.DEMO_EN)
        path = self.root / "progress.json"
        snapshot = state.transition(plan, state.initial(plan), "map", "start")
        done = state.transition(plan, snapshot, "map", "finish", "Checked", ["test:1"])
        path.write_text(json.dumps(done), encoding="utf-8")
        args = ["dispatch", "--plan", str(core.DEMO_EN), "--state", str(path)]
        with (
            redirect_stdout(io.StringIO()) as out,
            redirect_stderr(io.StringIO()) as notices,
            patch("workbench.dispatch.subprocess.Popen") as launch,
        ):
            self.assertEqual(main(args), 0)
            self.assertEqual(
                {r["id"] for r in json.loads(out.getvalue())}, {"sample", "sources"}
            )
            self.assertIn("plan-test", notices.getvalue())
            self.assertIn("brief --batch", notices.getvalue())
            with self.assertRaisesRegex(ValueError, "plan-test"):
                main([*args, "--task", "plan-test", "--execute"])
            launch.assert_not_called()
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as notices:
            self.assertEqual(main([*args, "--task", "sample"]), 0)
            self.assertEqual(notices.getvalue(), "")

    def test_dispatch_explains_a_writer_only_or_empty_batch(self):
        for locale in ("en", "zh"):
            plan = core.read_plan(core.DEMO_EN)
            task = next(t for t in plan["tasks"] if t["id"] == "plan-test")
            task["depends_on"] = []
            plan.update(tasks=[task], language=locale)
            source = self.root / "plan.json"
            source.write_text(json.dumps(plan), encoding="utf-8")
            progress = self.root / "progress.json"
            args = ["dispatch", "--plan", str(source), "--state", str(progress)]
            running = state.transition(plan, state.initial(plan), task["id"], "start")
            cases = [
                (state.initial(plan), "brief --batch"),
                (running, "In progress" if locale == "en" else "进行中"),
                (
                    state.transition(plan, running, task["id"], "block", "private"),
                    "Blocked" if locale == "en" else "已阻塞",
                ),
                (
                    state.transition(
                        plan, running, task["id"], "finish", "private", ["test:1"]
                    ),
                    "All tasks complete" if locale == "en" else "全部任务已完成",
                ),
            ]
            for snapshot, message in cases:
                progress.write_text(json.dumps(snapshot), encoding="utf-8")
                with (
                    self.subTest(locale=locale, message=message),
                    patch("workbench.dispatch.run_batch") as launch,
                    self.assertRaisesRegex(ValueError, message) as caught,
                ):
                    main(args)
                self.assertNotIn("private", str(caught.exception))
                self.assertNotIn("Eligible IDs:", str(caught.exception))
                launch.assert_not_called()

    def test_cli_execute_runs_previewed_tasks(self):
        (self.root / ".git").mkdir()
        (self.root / ".git/HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        args = [
            "dispatch",
            "--root",
            str(self.root),
            "--state",
            str(self.root / "state.json"),
            "--plan",
            str(core.DEMO_EN),
            "--effort",
            "ultra",
            "--timeout",
            "7",
        ]

        class Fake:
            returncode = 0

            def __init__(self, command, **kwargs):
                self.output = Path(command[-2])

            def communicate(self, data, timeout):
                self.output.write_text(f"{timeout} {len(data)}", encoding="utf-8")

        with (
            patch("workbench.dispatch._codex_executable", return_value="mock-codex"),
            patch("workbench.dispatch.subprocess.Popen", Fake),
        ):
            with redirect_stdout(io.StringIO()) as preview:
                self.assertEqual(main(args), 0)
            with redirect_stdout(io.StringIO()) as executed:
                self.assertEqual(main([*args, "--execute"]), 0)
        planned = json.loads(preview.getvalue())
        results = json.loads(executed.getvalue())
        self.assertTrue(planned)
        for before, after in zip(planned, results, strict=True):
            self.assertEqual(after["id"], before["id"])
            self.assertEqual(after["status"], "ok")
            self.assertEqual(after["answer"], f"7 {len(before['prompt'].encode())}")
            self.assertIn("ultra", after["command"])

    def test_execute_checks_git_marker_before_launch_but_preview_still_works(self):
        args = [
            "dispatch",
            "--root",
            str(self.root),
            "--plan",
            str(core.DEMO_EN),
            "--state",
            str(self.root / "progress.json"),
        ]
        marker = self.root / ".git"
        with patch("workbench.dispatch.run_batch", return_value=[]) as launch:
            marker.write_text("unrelated text", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "--root"):
                main([*args, "--execute"])
            marker.unlink()
            marker.mkdir()
            with self.assertRaisesRegex(ValueError, "--root"):
                main([*args, "--execute"])
            launch.assert_not_called()
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(args), 0)
            self.assertFalse(launch.call_args.kwargs["execute"])

    def test_invalid_options_fail_before_lookup(self):
        with (
            patch("workbench.dispatch._codex_executable") as lookup,
            patch("workbench.dispatch.subprocess.Popen") as launch,
        ):
            for key, values in (
                ("effort", ["", "invalid", "--help"]),
                ("speed", ["", "slow", True]),
                ("model", ["", "--help", "two words", "a&b", "bad\n", 1]),
                ("timeout", [0, 601, True, 2.5]),
                ("execute", ["false"]),
            ):
                for value in values:
                    with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                        options = {"execute": True, key: value}
                        run_batch(self.root, {"one": "check"}, **options)
        lookup.assert_not_called()
        launch.assert_not_called()

    def test_missing_executable_returns_ordered_errors(self):
        with (
            patch.dict(os.environ, {"PATH": ""}),
            patch("workbench.dispatch.subprocess.Popen") as launch,
        ):
            got = run_batch(self.root, {"z": "check", "a": "review"}, execute=True)
        launch.assert_not_called()
        self.assertEqual([item["id"] for item in got], ["z", "a"])
        for item in got:
            self.assertEqual(item["status"], "error")
            self.assertEqual(item["command"], [])
            self.assertEqual(item["error"], "codex executable not found")

    def test_lookup_skips_cwd_project_and_shell_wrappers(self):
        cwd = self.root / "current"
        wrappers = self.root / "wrappers"
        tools = self.root / "trusted tools"
        for directory in (cwd, wrappers, tools):
            directory.mkdir()
        name = "codex.exe" if os.name == "nt" else "codex"
        for directory in (cwd, self.root, tools):
            candidate = directory / name
            candidate.touch()
            candidate.chmod(0o755)
        for suffix in (".bat", ".cmd", ".ps1"):
            (wrappers / ("codex" + suffix)).touch()
        entries = ["", ".", "relative", str(cwd), str(self.root), str(wrappers)]
        with (
            patch.object(Path, "cwd", return_value=cwd),
            patch.dict(os.environ, {"PATH": os.pathsep.join(entries)}),
        ):
            with self.assertRaises(FileNotFoundError):
                _codex_executable(self.root)
            os.environ["PATH"] += os.pathsep + str(tools)
            self.assertEqual(_codex_executable(self.root), str(tools / name))

    def test_start_and_exit_errors_are_sanitized(self):
        with (
            patch("workbench.dispatch._codex_executable", return_value="mock-codex"),
            patch("workbench.dispatch.subprocess.Popen") as launch,
        ):
            launch.side_effect = OSError("sensitive details")
            failed = run_batch(self.root, {"a": "start"}, execute=True)[0]
            launch.side_effect = None
            launch.return_value.returncode = 2
            exited = run_batch(self.root, {"b": "exit"}, execute=True)[0]
        self.assertEqual(failed["error"], "unable to start codex exec")
        self.assertEqual(exited["error"], "codex exec failed")
        for item in (failed, exited):
            self.assertEqual(item["status"], "error")
            self.assertEqual(item["answer"], "")
            self.assertNotIn("--effort", item["command"])
            self.assertNotIn("--model", item["command"])
            self.assertNotIn("--service-tier", item["command"])

    def test_concurrent_timeout_and_empty_output(self):
        meet = Barrier(3)
        drained = Event()
        cleanup = []

        class Fake:
            returncode = 0

            def __init__(self, command, **kwargs):
                assert not kwargs["shell"]
                self.output = Path(command[command.index("-o") + 1])

            def communicate(self, data=None, timeout=None):
                if data is None:
                    cleanup.append("drain")
                    drained.set()
                    return
                meet.wait(timeout=5)
                if data == b"slow":
                    raise subprocess.TimeoutExpired("codex", timeout)
                if data == b"ok":
                    assert drained.wait(timeout=5)
                    self.output.write_text("检查完毕", encoding="utf8")

            def kill(self):
                cleanup.append("kill")

        with (
            patch("workbench.dispatch._codex_executable", return_value="mock-codex"),
            patch("workbench.dispatch.subprocess.Popen", Fake),
        ):
            got = run_batch(
                self.root,
                {"z": "ok", "b": "slow", "a": "empty"},
                execute=True,
                timeout=1,
            )
        self.assertEqual([x["id"] for x in got], ["z", "b", "a"])
        self.assertEqual([x["status"] for x in got], ["ok", "timeout", "error"])
        self.assertEqual(cleanup, ["kill", "drain"])
        self.assertEqual(got[0]["answer"], "检查完毕")
        self.assertEqual(got[1]["error"], "codex exec timed out")
        self.assertEqual(got[2]["error"], "未收到最终回答")
        self.assertEqual(len({x["command"][-2] for x in got}), 3)
