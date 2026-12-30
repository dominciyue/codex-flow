import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from workbench import dispatch, receipts, state


def task(tid, *, dependencies=(), writes=()):
    return {
        "id": tid,
        "title": tid,
        "role": "build" if writes else "explore",
        "objective": "private objective",
        "depends_on": list(dependencies),
        "reads": [],
        "writes": list(writes),
        "acceptance": ["Cite evidence"],
    }


def result(tid="inspect", **changes):
    return {
        "id": tid,
        "status": "ok",
        "answer": "检查完毕",
        "error": "",
        "seconds": 0.25,
    } | changes


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.path = self.root / "review.json"
        self.plan = {
            "title": "Review",
            "goal": "private goal",
            "max_parallel": 4,
            "tasks": [
                task("inspect"),
                task("trace"),
                task("verify"),
                task("edit", writes=["code.py"]),
                task("summary", dependencies=["inspect"]),
            ],
        }
        self.snapshot = state.initial(self.plan)

    def save(self, *rows):
        receipts.save(self.path, self.plan, self.snapshot, list(rows))

    def load(self):
        return receipts.load(self.path, self.plan, self.snapshot)

    def test_projection_round_trip_and_no_side_effects(self):
        rows = [
            result("verify", status="timeout", answer="", error="timed out", seconds=480),
            result(),
            result("trace", status="error", answer="", error="failed"),
        ]
        raw = [
            dict(
                row, prompt="raw brief", command=["codex", str(self.root)], root=str(self.root)
            )
            for row in rows
        ]
        before = deepcopy((self.plan, self.snapshot, raw))
        with (
            patch("workbench.dispatch.run_batch", side_effect=AssertionError),
            patch("workbench.state.transition", side_effect=AssertionError),
            patch("workbench.state.save", side_effect=AssertionError),
        ):
            self.save(*raw)
            receipt = self.load()
            markdown = receipts.render(receipt)
        expected = {
            "version": 1,
            "plan_fingerprint": self.snapshot["plan_fingerprint"],
            "revision": 0,
            "results": rows,
        }
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), expected)
        self.assertEqual(receipt, {**expected, "stale": False})
        self.assertEqual(before, (self.plan, self.snapshot, raw))
        self.assertEqual(list(self.root.iterdir()), [self.path])
        self.assertLess(markdown.index("verify"), markdown.index("inspect"))
        for value in ("检查完毕", "timed out", "failed", "0.250 s", "480.000 s"):
            self.assertIn(value, markdown)
        if os.name == "posix":
            self.assertEqual(self.path.stat().st_mode & 0o077, 0)

    def test_preview_rejected_and_failed_execution_can_be_reviewed(self):
        briefs = {"inspect": "private prompt"}
        with self.assertRaises(ValueError):
            self.save(*dispatch.run_batch(self.root, briefs))
        self.assertFalse(self.path.exists())
        with patch("workbench.dispatch._codex_executable", side_effect=FileNotFoundError):
            self.save(*dispatch.run_batch(self.root, briefs, execute=True))
        self.assertEqual(self.load()["results"][0]["status"], "error")

    def test_only_selected_ready_read_only_tasks(self):
        self.plan["max_parallel"] = 2
        self.snapshot = state.initial(self.plan)
        for tid in ("unknown", "edit", "summary", "verify"):
            with self.subTest(tid=tid), self.assertRaises(ValueError):
                self.save(result(tid))
        self.assertFalse(self.path.exists())
        self.save(result("trace"))
        self.assertEqual(self.load()["results"], [result("trace")])

    def test_only_offer_exact_read_paths_and_positive_ascending_lines(self):
        declared = {"reads": ["src/main.py", "文档/说明.md", "tests"]}
        raw = (
            "See `src/main.py:2`, src/main.py:2 or （文档/说明.md:5-7）。 "
            "outside/src/main.py:4 ../src/main.py:4 /src/main.py:5 "
            "https://example.org/src/main.py:6 src/main.py:0 src/main.py:9-3 "
            "src/main.py:5- src/main.py:3:1 src/main.py:12extra tests/nested.py:2 "
            "src/main.py:9999999999 src/main.py:3."
        )
        with patch("builtins.open", side_effect=AssertionError("unexpected file access")):
            self.assertEqual(
                receipts.references(declared, raw),
                ["src/main.py:2", "文档/说明.md:5-7", "src/main.py:3"],
            )
        many = " ".join(f"src/main.py:{n}" for n in range(1, 60))
        self.assertEqual(len(receipts.references(declared, many)), 6)
        self.assertEqual(
            receipts.references(
                declared, "检查：src/main.py:4、文档/说明.md:2-4。见【src/main.py:9】"
            ),
            ["src/main.py:4", "文档/说明.md:2-4", "src/main.py:9"],
        )

    def test_continue_in_three_sessions_at_a_nonzero_revision(self):
        self.snapshot = state.transition(self.plan, self.snapshot, "edit", "start")
        self.snapshot = state.transition(
            self.plan, self.snapshot, "edit", "finish", "Edited", ["x:1"]
        )
        self.save(result(), result("trace"), result("verify"))
        progress = self.root / "progress.json"
        progress.write_text(json.dumps(self.snapshot), encoding="utf-8")
        original = self.path.read_bytes()
        for tid in ("trace", "verify", "inspect"):
            view = self.load()
            self.assertIn(tid, receipts.answered(view))
            review = {"id": tid, "note": "checked", "evidence": ["ref:1"]}
            receipts.check_records(view, [review])
            self.snapshot = state.save_reviews(
                progress,
                self.plan,
                self.snapshot,
                [review],
                receipt_fingerprint=receipts.fingerprint(view),
            )
        self.assertEqual(self.snapshot["revision"], 8)
        self.assertEqual(receipts.answered(self.load()), set())
        self.assertEqual(self.path.read_bytes(), original)
        self.snapshot["history"][-1]["receipt_fingerprint"] = "invalid"
        with self.assertRaises(ValueError):
            self.load()

    def test_revision_change_keeps_old_review_available(self):
        self.save(result())
        original = self.path.read_bytes()
        self.snapshot = state.transition(self.plan, self.snapshot, "inspect", "start")
        self.snapshot = state.transition(
            self.plan, self.snapshot, "inspect", "finish", "Reviewed", ["src.py:2"]
        )
        review = self.load()
        self.assertIs(review["stale"], True)
        self.assertEqual(review["revision"], 0)
        self.assertIn("Stale", receipts.render(review))
        self.assertEqual(self.path.read_bytes(), original)
        self.path = self.root / "next.json"
        self.save(result("summary"))
        self.assertEqual(self.load()["revision"], 2)
        self.assertIs(self.load()["stale"], False)
        self.snapshot = state.initial(self.plan)
        self.assertIs(self.load()["stale"], True)

    def test_mismatched_plan_and_snapshot(self):
        self.save(result())
        self.plan["goal"] = "a different plan with identical IDs"
        with self.assertRaises(ValueError):
            self.load()
        self.path = self.root / "second.json"
        with self.assertRaises(ValueError):
            self.save(result())
        self.assertFalse(self.path.exists())
        self.path = self.root / "review.json"
        self.snapshot = state.initial(self.plan)
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            self.load()

    def test_invalid_results_never_create_a_file(self):
        bad_rows = [
            [],
            [None],
            [{}],
            [result(), result()],
            [result()] * 7,
            [result(id=[])],
            [result(status=[])],
            [result(status="done")],
            [result(answer="  ")],
            [result(answer=1)],
            [result(answer="\ud800")],
            [result(answer="x" * 12_001)],
            [result(answer="x" * 13_000)],
            [result(error=True)],
            [result(error="oops")],
            [result(status="timeout", answer="")],
            [result(status="error", answer="", error="x" * 1025)],
            [result(status="error", error="failed")],
            *[
                [result(seconds=t)]
                for t in (True, "1", None, -1, float("nan"), float("inf"), 10**400)
            ],
        ]
        for index, rows in enumerate(bad_rows):
            with self.subTest(case=index), self.assertRaises(ValueError):
                self.save(*rows)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_truncated_dispatch_answer_and_maximum_batch_fit(self):
        self.plan["max_parallel"] = 6
        self.plan["tasks"] = [task(f"t{i}") for i in range(6)]
        self.snapshot = state.initial(self.plan)
        answer = "\x01" * 12_000 + "\n[回答过长，已截断]"
        rows = [result(t["id"], answer=answer) for t in self.plan["tasks"]]
        self.save(*rows)
        self.assertEqual(self.load()["results"], rows)

    def test_tampered_receipts_rejected_even_when_stale(self):
        self.save(result())
        valid = json.loads(self.path.read_bytes())
        self.snapshot = state.transition(self.plan, self.snapshot, "inspect", "start")
        changes = [
            {"version": True},
            {"version": 2},
            {"version": 1.0},
            {"revision": True},
            {"revision": -1},
            {"revision": 2**63},
            {"plan_fingerprint": "f" * 64},
            {"stale": False},
            {"root": "leak"},
            {"results": "bad"},
            {"results": [result(command=["leak"])]},
            {"results": [result("edit")]},
            {"results": [result("fake")]},
            {"results": [result(status="preview")]},
            {"results": [result(), result()]},
            {"results": [result(answer="x" * 13_000)]},
            {"results": [result(seconds=float("nan"))]},
        ]
        for index, fields in enumerate(changes):
            self.path.write_text(json.dumps(valid | fields), encoding="utf-8")
            with self.subTest(case=index), self.assertRaises(ValueError):
                self.load()

    def test_malformed_and_oversize_input(self):
        self.save(result())
        original = self.path.read_bytes()
        for data in (
            b"\xff",
            b"{",
            b"[]",
            b"null",
            b"[" * 20_000,
            b'{"version":1,' + original[1:],
            original + b" " * (512 * 1024),
        ):
            self.path.write_bytes(data)
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                self.load()

    def test_markdown_keeps_both_outputs_inside_fences(self):
        answer = "a\n```\n## Fake heading\n``````\n<img src='example'>\n~~~"
        error = "failed\n````\n# deceptive\n\x1b[2J"
        self.save(
            result(answer=answer), result("trace", status="error", answer="", error=error)
        )
        text = receipts.render(self.load())
        self.assertIn(f"```````text\n{answer}\n```````\n", text)
        self.assertIn("`````text\nfailed\n````\n# deceptive\n", text)
        self.assertNotIn("\x1b", text)
        self.assertTrue(text.endswith("`````\n"))

    def test_exclusive_creation_and_cleanup_after_failure(self):
        def fail_sync(fd):
            self.assertGreater(os.fstat(fd).st_size, 0)
            self.assertFalse(self.path.exists())
            raise OSError("disk full")

        with patch("workbench.storage.os.fsync", side_effect=fail_sync):
            with self.assertRaisesRegex(OSError, "disk full"):
                self.save(result())
        self.assertEqual(list(self.root.iterdir()), [])

        def attempt(i):
            try:
                self.save(result(answer=str(i)))
                return str(i)
            except FileExistsError:
                return None

        with ThreadPoolExecutor(max_workers=4) as pool:
            winners = [value for value in pool.map(attempt, range(4)) if value is not None]
        self.assertEqual(winners, [self.load()["results"][0]["answer"]])
        self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_destination_created_before_publish_is_preserved(self):
        def competing_writer(fd):
            self.path.write_bytes(b"other writer")

        with patch("workbench.storage.os.fsync", side_effect=competing_writer):
            with self.assertRaises(FileExistsError):
                self.save(result())
        self.assertEqual(self.path.read_bytes(), b"other writer")
        self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_hard_link_refused(self):
        self.save(result())
        other = self.root / "alias.json"
        other.hardlink_to(self.path)
        with self.assertRaises(ValueError):
            self.load()
        with self.assertRaises(FileExistsError):
            self.save(result())
        self.assertEqual(other.read_bytes(), self.path.read_bytes())

    def test_requires_existing_parent_and_portable_file_name(self):
        for name in ("aux.json", "bad:stream", "gone/../out.json", "missing/out.json"):
            self.path = self.root / name
            with self.subTest(name=name), self.assertRaises((ValueError, OSError)):
                self.save(result())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_linked_parent_refused(self):
        target = self.root / "target"
        target.mkdir()
        alias = self.root / "alias"
        if os.name == "nt":
            import _winapi

            _winapi.CreateJunction(str(target), str(alias))
        else:
            alias.symlink_to(target, target_is_directory=True)
        self.path = alias / "out.json"
        with self.assertRaises(ValueError):
            self.save(result())
        self.assertEqual(list(target.iterdir()), [])
        self.path = target / "out.json"
        self.save(result())
        self.path = alias / "out.json"
        with self.assertRaises(ValueError):
            self.load()

    def test_dangling_and_existing_symlink_refused(self):
        target = self.root / "target.json"
        try:
            self.path.symlink_to(target)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(str(exc))
        with self.assertRaises((ValueError, FileExistsError)):
            self.save(result())
        self.assertFalse(target.exists())
        receipts.save(target, self.plan, self.snapshot, [result()])
        with self.assertRaises(ValueError):
            self.load()
