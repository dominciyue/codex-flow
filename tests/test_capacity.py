import contextlib
import io
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from workbench import capacity, core, planner
from workbench.__main__ import main
from workbench.server import Project


class CapacityTests(unittest.TestCase):
    def setUp(self):
        self.plan = core.read_plan(core.DEFAULT)

    def test_six_schedules_match_planner_without_mutation(self):
        original = deepcopy(self.plan)
        report = capacity.analyze(self.plan)
        self.assertEqual(original, self.plan)
        self.assertEqual(report["best_limit"], 3)
        self.assertEqual(report["current_limit"], 6)
        self.assertEqual(report["min_waves"], 4)
        self.assertEqual(report["task_count"], 8)
        self.assertEqual(len(report["scenarios"]), 6)
        for limit, row in enumerate(report["scenarios"], start=1):
            expected = planner.waves({**original, "max_parallel": limit})
            self.assertEqual(row["limit"], limit)
            self.assertEqual(row["waves"], expected)
            self.assertEqual(row["wave_count"], len(expected))
            self.assertEqual(row["peak"], max(map(len, expected)))
        self.assertEqual(report["critical_path"], planner.analyze(original)["critical_path"])

    def test_overlapping_writes_and_ties(self):
        tasks = {t["id"]: t for t in self.plan["tasks"]}
        tasks["plan-test"]["writes"] = ["TESTS"]
        result = capacity.analyze(self.plan)
        self.assertIn(["plan-test", "meter-test"], result["conflicts"])
        self.assertEqual(result["best_limit"], 2)
        self.assertEqual(result["min_waves"], 5)
        self.assertIn("plan-test ↔ meter-test", capacity.render(result))

    def test_serial_and_single_task(self):
        for size in (1, 5):
            plan = deepcopy(self.plan)
            plan["tasks"] = plan["tasks"][:size]
            for prev, task in zip(plan["tasks"], plan["tasks"][1:]):
                task["depends_on"] = [prev["id"]]
            result = capacity.analyze(plan)
            self.assertEqual(result["best_limit"], 1)
            self.assertEqual(result["min_waves"], size)
            self.assertEqual({s["peak"] for s in result["scenarios"]}, {1})

    def test_invalid_input_cannot_be_fixed_by_replacing_limit(self):
        for invalid in (0, 7, False, None):
            with self.assertRaises(ValueError):
                capacity.analyze({**self.plan, "max_parallel": invalid})

    def test_cli_does_not_read_state_or_disclose_task_content(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "plan.json"
            path.write_text(json.dumps(self.plan))
            path.with_suffix(".state.json").write_text("broken")
            before = {p: p.read_bytes() for p in path.parent.iterdir()}
            for args in (["--lang", "zh"], ["--language", "en"], ["--json"]):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(main(["capacity", "--plan", str(path), *args]), 0)
                text = out.getvalue()
                self.assertNotIn(self.plan["goal"], text)
                self.assertNotIn("tests/test_local_meter.py", text)
                if args == ["--json"]:
                    self.assertEqual(
                        json.loads(text), dict(capacity.analyze(self.plan), demo=False)
                    )
                else:
                    self.assertIn("批" if args[-1] == "zh" else "current", text)
            self.assertEqual(before, {p: p.read_bytes() for p in path.parent.iterdir()})

    def test_schedule_export_matches_unsaved_editor_plan_and_never_replaces_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            plan = {**self.plan, "max_parallel": 2}
            src, out = root / "draft.json", root / "schedule.html"
            src.write_text(json.dumps(plan), encoding="utf-8")
            args = ["capacity", "--plan", str(src), "--lang", "zh", "--out", str(out)]
            self.assertEqual(main([*args, "--format", "html"]), 0)
            html = out.read_text(encoding="utf-8")
            self.assertIn('id="limit-2" value="2" checked', html)
            self.assertNotIn(plan["goal"], html)
            with self.assertRaises(FileExistsError):
                main(args)
            with self.assertRaisesRegex(ValueError, "state file"):
                main([*args[:-1], str(src.with_suffix(".state.json"))])
            project = Project(core.DEFAULT, root / "state.json", root / "plans")
            payload = {"plan": plan, "language": "zh"}
            self.assertEqual(project.handle("schedule-report", payload)["html"], html)
            with self.assertRaises(ValueError):
                project.handle("schedule-report", {"plan": {**plan, "tasks": []}})
            self.assertEqual(set(root.iterdir()), {src, out})

    def test_editor_opt_in_preserves_original_api(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Project(core.DEFAULT, Path(temp) / "state.json", Path(temp) / "plans")
            payload = dict(plan=self.plan)
            self.assertEqual(project.handle("validate", payload), planner.analyze(self.plan))
            report = project.handle("validate", dict(payload, capacity=True))
            self.assertEqual(report.pop("waves"), planner.waves(self.plan))
            self.assertEqual(report, capacity.analyze(self.plan))
            self.assertFalse(list(Path(temp).iterdir()))

    def test_scan_does_not_stop_at_an_early_plateau(self):
        plan = {**self.plan, "max_parallel": 1}
        # Force a plateau before a later improvement to exercise selection independently.
        with patch(
            "workbench.capacity.planner.waves",
            side_effect=[[["a"]] * n for n in (6, 6, 5, 4, 4)],
        ):
            result = capacity.analyze(plan)
        self.assertEqual(result["best_limit"], 5)
