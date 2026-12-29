"""The CLI must only print work that is ready in the live snapshot."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from workbench import __main__ as cli
from workbench import core, nextstep, state
from scripts import build_site


class BatchBriefTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.plan = self.root / "flow-demo.json"
        self.progress = self.root / "test.state.json"

    def invoke(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(
                cli.main(
                    ["brief", "--plan", str(self.plan), "--state", str(self.progress), *args]
                ),
                0,
            )
        return out.getvalue().rstrip("\n")

    def test_downloaded_examples_match_cli_at_all_limits(self):
        for language in ("en", "zh"):
            for sample in build_site.demo(language):
                for row in sample["report"]["scenarios"]:
                    plan = dict(sample["plan"], max_parallel=row["limit"])
                    self.plan.write_text(json.dumps(plan), encoding="utf-8")
                    expected = [sample["briefs"][k] for k in row["waves"][0]]
                    self.assertEqual(self.invoke("--batch"), "\n\n---\n\n".join(expected))
                    self.assertEqual(self.invoke(), expected[0])
        self.assertEqual(list(self.root.iterdir()), [self.plan])

    def test_running_blocked_done_and_conflicting_tasks_are_not_reassigned(self):
        plan = build_site.demo("en")[1]["plan"]
        self.plan.write_text(json.dumps(plan), encoding="utf-8")
        snapshot = state.initial(plan)

        def update(task, action):
            nonlocal snapshot
            snapshot = state.transition(plan, snapshot, task, action, "Reviewed", ["file:2"])
            self.progress.write_text(json.dumps(snapshot), encoding="utf-8")

        for task in ("map", "sample"):
            update(task, "start")
            update(task, "finish")
        update("sources", "start")
        update("sources", "block")
        batch = nextstep.suggest(plan, snapshot)["batch"]
        self.assertEqual(len(batch), 1)
        self.assertEqual(self.invoke("--batch"), core.task_prompt(plan, snapshot, batch[0]))
        update(batch[0], "start")
        before = self.progress.read_bytes()
        self.assertEqual(
            self.invoke("--batch"), nextstep.render(nextstep.suggest(plan, snapshot))
        )
        self.assertEqual(self.progress.read_bytes(), before)

    def test_conflicting_arguments_are_rejected(self):
        self.plan.write_bytes(core.DEMO_EN.read_bytes())
        with self.assertRaisesRegex(ValueError, "task ID"):
            self.invoke("map", "--batch")
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            self.invoke("--batch", "--pack")
        self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.progress.exists())
