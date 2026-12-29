import unittest

from workbench.messages import diagnostic
from workbench.planner import analyze, brief, validate


def task(tid, *deps, **changes):
    return {
        "id": tid,
        "title": tid,
        "objective": "Review the change",
        "role": "verify",
        "reads": [],
        "writes": [],
        "acceptance": ["Tests pass"],
        "depends_on": list(deps),
        **changes,
    }


def plan(*tasks):
    return {
        "title": "Review",
        "goal": "Check the change",
        "max_parallel": 2,
        "tasks": list(tasks),
    }


class PlanDiagnosticsTests(unittest.TestCase):
    def error(self, *tasks):
        with self.assertRaises(ValueError) as caught:
            validate(plan(*tasks))
        exc = caught.exception
        self.assertEqual(diagnostic(exc, "zh"), str(exc))
        self.assertIn(f"字段 {exc.field} 非法", str(exc))
        self.assertIn(exc.field, diagnostic(exc, "en"))
        self.assertNotIn("字段", diagnostic(exc, "en"))
        return exc

    def test_cycle_omits_blocked_dependents_and_resolved_dependencies(self):
        exc = self.error(
            task("blocked", "first"),
            task("first", "ready", "last"),
            task("middle", "first"),
            task("last", "middle"),
            task("ready"),
        )
        self.assertEqual(exc.cycle, ("first", "last", "middle", "first"))
        self.assertIn("依赖环", str(exc))
        self.assertIn("Dependency cycle", diagnostic(exc, "en"))
        for lang in ("zh", "en"):
            message = diagnostic(exc, lang)
            self.assertIn("first -> last -> middle -> first", message)
            self.assertNotIn("blocked", message)
            self.assertNotIn("ready", message)

    def test_long_chain_and_cycle_are_iterative_and_messages_are_bounded(self):
        tasks = [task(f"item-{i}", f"item-{i + 1}") for i in range(3000)]
        tasks.append(task("item-3000"))
        self.assertEqual(len(analyze(plan(*tasks))["critical_path"]), len(tasks))
        tasks[-1]["depends_on"] = ["item-1500"]
        exc = self.error(*tasks)
        self.assertEqual(exc.cycle[0], "item-1500")
        self.assertEqual(exc.cycle[-1], "item-1500")
        for lang in ("zh", "en"):
            message = diagnostic(exc, lang)
            self.assertLess(len(message), 500)
            self.assertIn("... -> item-3000 -> item-1500", message)

    def test_dependency_errors_and_duplicate_titles_identify_the_tasks(self):
        for bad, zh, en in (
            (
                task("check", "missing"),
                "找不到依赖任务 missing",
                "Unknown dependency 'missing'",
            ),
            (task("check", "check"), "依赖自己", "depend on itself"),
            (task("check", "prep", "prep"), "依赖 prep 重复", "Duplicate dependency 'prep'"),
            (task("check", title="private title"), "任务 prep", "Rename one"),
        ):
            with self.subTest(en=en):
                exc = self.error(task("prep", title="private title"), bad)
                self.assertEqual(exc.task_id, "check")
                self.assertIn(zh, str(exc))
                self.assertIn(en, diagnostic(exc, "en"))
                for lang in ("zh", "en"):
                    self.assertIn("check", diagnostic(exc, lang))
                    self.assertNotIn("private title", diagnostic(exc, lang))

    def test_missing_and_empty_lists_explain_role_requirements(self):
        for field, role, zh, en in (
            ("acceptance", "verify", "验收标准", "acceptance criterion"),
            ("writes", "build", "相对路径", "relative path"),
        ):
            for value in (None, [], "text"):
                with self.subTest(field=field, value=value):
                    bad = task("check", role=role)
                    if value is None:
                        del bad[field]
                    else:
                        bad[field] = value
                    exc = self.error(bad)
                    self.assertIn(zh, str(exc))
                    self.assertIn(en, diagnostic(exc, "en"))
        exc = self.error(task("check", writes=["private.txt"]))
        self.assertIn("只有 build", str(exc))
        self.assertIn("Set writes to []", diagnostic(exc, "en"))
        self.assertNotIn("private.txt", str(exc))

    def test_paths_are_located_without_echoing_them(self):
        for path, hint in (
            ("C:/private.txt", "project-relative"),
            ("../private.txt", "relative path"),
            ("private/*", "wildcards"),
            ("PRIVATE", "case-insensitively"),
        ):
            with self.subTest(path=path):
                exc = self.error(task("check", reads=["private", path]))
                self.assertIn(hint, diagnostic(exc, "en"))
                for lang in ("zh", "en"):
                    message = diagnostic(exc, lang)
                    self.assertIn("reads[1]", message)
                    self.assertNotIn("private", message.lower())

    def test_task_index_locates_invalid_or_duplicate_id(self):
        for value, hint in (("BAD ID", "lowercase"), ("prep", "unique ID")):
            exc = self.error(task("prep"), task(value))
            self.assertIn("tasks[1]", str(exc))
            self.assertIn(hint, diagnostic(exc, "en"))

    def test_malformed_ids_and_dependencies_do_not_reach_diagnostics(self):
        for value in ("private\n\x1b[31m", "private" * 10000, {"private": 1}, ["private"]):
            with self.assertRaises(ValueError) as caught:
                brief(plan(task("check")), value)
            for exc in (
                self.error(task(value, title="test")),
                self.error(task("check", value)),
                caught.exception,
            ):
                for lang in ("zh", "en"):
                    message = diagnostic(exc, lang)
                    self.assertNotIn("private", message)
                    self.assertLess(len(message), 300)


if __name__ == "__main__":
    unittest.main()
