"""Offline diagnostics use only synthetic project data and executable stand-ins."""

import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from workbench import core, dispatch, doctor, state


class DoctorTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.temp / "private-project"
        self.root.mkdir()
        self.folder = self.root / ".workbench"
        self.plan_path = self.folder / "plan.json"
        self.state_path = self.folder / "plan.state.json"
        self.git = self.root / ".git"
        self.enterContext(patch.dict(os.environ, {"PATH": ""}))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("process")))
        self.enterContext(patch("socket.socket", side_effect=AssertionError("network")))

    def make_plan(self):
        self.folder.mkdir()
        plan = {
            "title": "private-title",
            "goal": "private-goal",
            "max_parallel": 1,
            "tasks": [
                {
                    "id": "private-review",
                    "title": "Review",
                    "role": "explore",
                    "objective": "Check documentation",
                    "acceptance": ["Cite evidence"],
                    "reads": ["README.md"],
                    "writes": [],
                    "depends_on": [],
                }
            ],
        }
        self.plan_path.write_text(json.dumps(plan), encoding="utf-8-sig")
        return plan

    def inspect(self, *, strict=False, ok=True):
        result = doctor.diagnose(self.root, require_dispatch=strict)
        text = doctor.render(result)
        self.assertIs(result["ok"], ok, text)
        self.assertEqual(set(result), {"ok", "checks"})
        self.assertNotIn("private-", json.dumps(result) + text)
        self.assertNotIn(str(self.temp), text)
        rows = {row["id"]: row for row in result["checks"]}
        self.assertEqual(len(rows), len(result["checks"]))
        for row in rows.values():
            self.assertEqual(set(row), {"id", "status", "message", "hint"})
            self.assertTrue(all(isinstance(value, str) for value in row.values()))
            self.assertIn(row["status"], {"ok", "warn", "error"})
            self.assertIn(row["message"], text)
            if row["status"] != "ok":
                self.assertTrue(row["hint"])
                self.assertIn(row["hint"], text)
        return rows

    def test_empty_directory_is_usable_offline_and_never_initialized(self):
        rows = self.inspect()
        self.assertEqual(rows["assets"]["status"], "ok")
        self.assertIn("codex-flow init --preview", rows["plan"]["hint"])
        strict = self.inspect(strict=True, ok=False)
        for name in ("plan", "git", "codex"):
            self.assertEqual(rows[name]["status"], "warn")
            self.assertEqual(strict[name]["status"], "error")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_invalid_root_does_not_fall_back_to_cwd(self):
        self.root = self.root / "private-missing"
        self.assertEqual(self.inspect(ok=False)["root"]["status"], "error")
        self.root.touch()
        self.assertEqual(self.inspect(ok=False)["root"]["status"], "error")

    def test_broken_or_incomplete_installation(self):
        with patch.object(core, "BASE", self.temp):
            self.assertEqual(self.inspect(ok=False)["assets"]["status"], "error")
        bad = self.temp / "private-demo.json"
        bad.write_text("{}", encoding="utf-8")
        with patch.object(core, "DEMO_EN", bad):
            rows = self.inspect(ok=False)
        self.assertEqual(rows["assets"]["status"], "error")
        self.assertEqual(rows["plan"]["status"], "warn")

    def test_first_dispatch_needs_no_saved_state_and_does_not_read_user_files(self):
        self.make_plan()
        self.git.mkdir()
        (self.git / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        for name in ("auth.json", ".env", "README.md", "private-session.jsonl"):
            (self.root / name).write_text("private-data", encoding="utf-8")
        original = Path.open
        opened = []

        def monitor(path, *args, **kwargs):
            if path.is_relative_to(self.root):
                opened.append(path)
            return original(path, *args, **kwargs)

        with (
            patch.object(Path, "open", monitor),
            patch.object(dispatch, "_codex_executable", return_value="private-codex") as find,
        ):
            rows = self.inspect(strict=True)
        find.assert_called_once_with(self.root)
        self.assertEqual(opened, [self.plan_path])
        self.assertFalse(self.state_path.exists())
        self.assertEqual(rows["batch"]["status"], "ok")
        self.assertEqual(rows["state"]["status"], "ok")

    def test_current_batch_tracks_state_and_never_displays_evidence(self):
        plan = self.make_plan()
        self.git.write_text("gitdir: ../private-worktree\n", encoding="utf-8")
        snapshot = state.transition(plan, state.initial(plan), "private-review", "start")
        snapshot = state.transition(
            plan, snapshot, "private-review", "finish", "private-note", ["private-result"]
        )
        data = json.dumps(snapshot)
        self.state_path.write_text(data, encoding="utf-8")
        with patch.object(dispatch, "_codex_executable", return_value="private-binary"):
            self.assertEqual(self.inspect()["state"]["status"], "ok")
            rows = self.inspect(strict=True, ok=False)
        self.assertEqual(rows["git"]["status"], "ok")
        self.assertEqual(rows["batch"]["status"], "error")
        self.assertEqual(self.state_path.read_text(encoding="utf-8"), data)

    def test_only_writers_are_ready(self):
        plan = self.make_plan()
        plan["tasks"][0].update(role="build", writes=["docs"])
        self.plan_path.write_text(json.dumps(plan), encoding="utf-8")
        self.inspect()
        batch = self.inspect(strict=True, ok=False)["batch"]
        self.assertEqual(batch["status"], "error")
        self.assertIn("brief --batch", batch["hint"])

    def test_broken_plans_and_orphan_state(self):
        plan = self.make_plan()
        plan["tasks"][0]["id"] = "private-INVALID"
        for data in (b"\xff", b"{", b"[]", json.dumps(plan).encode()):
            with self.subTest(data=data):
                self.plan_path.write_bytes(data)
                self.assertEqual(self.inspect(ok=False)["plan"]["status"], "error")
        self.plan_path.unlink()
        self.state_path.write_text("private-state", encoding="utf-8")
        self.assertIn("restore", self.inspect()["plan"]["hint"])

    def test_mismatched_and_malformed_state_is_preserved(self):
        plan = self.make_plan()
        other = state.initial({**plan, "title": "private-other"})
        invalid = state.initial(plan)
        invalid["tasks"]["private-review"]["status"] = "done"
        for data in ("{", "null", json.dumps(other), json.dumps(invalid)):
            with self.subTest(data=data):
                self.state_path.write_text(data, encoding="utf-8")
                self.assertEqual(self.inspect(ok=False)["state"]["status"], "error")
                self.assertEqual(self.state_path.read_text(encoding="utf-8"), data)

    def test_linked_project_data_is_rejected_before_reading(self):
        self.folder.mkdir()
        target = self.temp / "private-credentials"
        target.write_text("{}", encoding="utf-8")
        try:
            self.plan_path.hardlink_to(target)
        except OSError:
            self.skipTest("Hard links unavailable")
        read = core.read_plan

        def guard(path):
            self.assertNotEqual(path, self.plan_path)
            return read(path)

        with patch.object(core, "read_plan", guard):
            self.assertEqual(self.inspect(ok=False)["plan"]["status"], "error")

    def test_windows_reparse_points_are_rejected_without_opening_them(self):
        self.make_plan()
        original = Path.lstat
        for entry, name in ((self.folder, "plan"), (self.state_path, "state")):

            def metadata(path):
                if path == entry:
                    return SimpleNamespace(st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
                return original(path)

            with self.subTest(entry=name), patch.object(Path, "lstat", metadata):
                self.assertEqual(self.inspect(ok=False)[name]["status"], "error")

    def test_empty_git_directory_and_empty_head_are_incomplete(self):
        self.git.mkdir()
        self.assertEqual(self.inspect()["git"]["status"], "warn")
        (self.git / "HEAD").touch()
        self.assertEqual(self.inspect(strict=True, ok=False)["git"]["status"], "error")

    def test_git_marker_is_local_and_wrapper_scripts_do_not_count(self):
        (self.temp / ".git").mkdir()
        self.git.write_text("private-invalid", encoding="utf-8")
        for name in ("codex.cmd", "codex.bat", "codex.ps1"):
            (self.temp / name).touch()
        native = "codex.exe" if os.name == "nt" else "codex"
        for directory in (self.root, self.temp):
            path = directory / native
            path.touch()
            path.chmod(0o755)
            os.environ["PATH"] = os.pathsep.join([str(self.root), str(self.temp)])
            rows = self.inspect()
            self.assertEqual(rows["git"]["status"], "warn")
            self.assertEqual(
                rows["codex"]["status"], "warn" if directory == self.root else "ok"
            )

    def test_unavailable_platform_and_lookup_errors_are_sanitized(self):
        for exc in (NotImplementedError, PermissionError, RuntimeError):
            with (
                self.subTest(exc=exc),
                patch.object(dispatch, "_codex_executable", side_effect=exc("private-path")),
            ):
                self.assertEqual(self.inspect()["codex"]["status"], "warn")
                self.assertEqual(
                    self.inspect(strict=True, ok=False)["codex"]["status"], "error"
                )


if __name__ == "__main__":
    unittest.main()
