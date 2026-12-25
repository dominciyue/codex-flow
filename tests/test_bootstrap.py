import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from workbench.bootstrap import generate, init_plan
from workbench.planner import validate, waves


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def touch(self, name):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.touch()
        return p

    def reads(self):
        return [p for t in generate(self.root)["tasks"] for p in t["reads"]]

    def test_python_plan_is_valid_and_scoped(self):
        for name in (
            "pyproject.toml",
            "src/app.py",
            "tests/test_app.py",
            "README.md",
            ".env",
        ):
            self.touch(name)
        plan = generate(self.root)
        validate(plan)
        self.assertEqual(plan["language"], "en")
        self.assertEqual([len(w) for w in waves(plan)], [3, 1])
        self.assertEqual(plan["tasks"][-1]["depends_on"], waves(plan)[0])
        for task in plan["tasks"]:
            self.assertEqual(task["writes"], [])
            self.assertIn("file:line", " ".join(task["acceptance"]))
        reads = [p for t in plan["tasks"] for p in t["reads"]]
        self.assertCountEqual(
            reads, ["README.md", "pyproject.toml", "src/app.py", "tests/test_app.py"]
        )

    def test_languages_and_determinism(self):
        self.touch("go.mod")
        self.touch("main.go")
        self.touch("main_test.go")
        plan = generate(self.root, language="zh", max_parallel=2)
        self.assertEqual(plan, generate(self.root, language="zh", max_parallel=2))
        self.assertEqual(plan["language"], "zh")
        self.assertEqual(plan["max_parallel"], 2)
        self.assertIn("项目", plan["title"])
        for task in plan["tasks"]:
            for field in (task["title"], task["objective"], *task["acceptance"]):
                self.assertRegex(field, r"[\u4e00-\u9fff]")
            self.assertIn("行号", "".join(task["acceptance"]))

    def test_independent_components_and_tests(self):
        for name in (
            "src/api/main.ts",
            "src/ui/view.tsx",
            "src/ui/view.spec.tsx",
            "src/api/contest.ts",
            "__tests__/index.js",
            "api_test.go",
        ):
            self.touch(name)
        plan = generate(self.root)
        self.assertEqual([len(w) for w in waves(plan)], [3, 1])
        branches = [set(t["reads"]) for t in plan["tasks"] if not t["depends_on"]]
        self.assertCountEqual(
            branches,
            [
                {"src/api/main.ts", "src/api/contest.ts"},
                {"src/ui/view.tsx"},
                {"__tests__/index.js", "api_test.go", "src/ui/view.spec.tsx"},
            ],
        )

    def test_one_file_one_task_without_reading_contents(self):
        source = self.touch("app.py")
        source.write_bytes(b"\xff\x00")
        with (
            patch("builtins.open", side_effect=AssertionError),
            patch.object(Path, "open", side_effect=AssertionError),
        ):
            plan = generate(self.root)
        self.assertEqual(len(plan["tasks"]), 1)
        self.assertEqual(plan["tasks"][0]["reads"], ["app.py"])
        source.write_text("different content")
        self.assertEqual(generate(self.root), plan)

    def test_empty_project_has_runnable_plan(self):
        plan = generate(self.root)
        validate(plan)
        self.assertEqual(len(plan["tasks"]), 1)
        self.assertEqual(plan["tasks"][0]["reads"], [])
        self.assertIn("no eligible", plan["tasks"][0]["objective"])
        self.assertIn("未找到", generate(self.root, language="zh")["tasks"][0]["objective"])

    def test_reject_bad_options_and_destination_escape(self):
        with self.assertRaises(ValueError):
            generate(self.root, language="fr")
        with self.assertRaises(ValueError):
            init_plan(self.root, self.root.parent / "escape.json")
        for bad in (0, -1, 7, True, 1.0, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                init_plan(self.root, "plans/out.json", max_parallel=bad)
        self.assertFalse((self.root / "plans").exists())
        for bad in (
            "",
            ".",
            "../escape.json",
            "plans/../out.json",
            "bad:stream",
            "aux.json",
            "bad./out.json",
            "bad\nname.json",
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                init_plan(self.root, Path(bad))

    def test_init_refuses_overwrite_and_writes_json(self):
        dest = self.root / ".workbench" / "plan.json"
        plan = init_plan(self.root, dest, language="zh")
        self.assertEqual(json.loads(dest.read_text(encoding="utf-8")), plan)
        self.assertEqual(plan, generate(self.root, language="zh"))
        original = dest.read_bytes()
        with self.assertRaises(FileExistsError):
            init_plan(self.root, dest)
        self.assertEqual(dest.read_bytes(), original)

    def test_exclusive_creation_under_contention(self):
        def create(language):
            try:
                return init_plan(self.root, "nested/plans/result.json", language=language)
            except FileExistsError:
                return None

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(create, ("zh", "en", "zh", "en")))
        winners = [plan for plan in results if plan]
        self.assertEqual(len(winners), 1)
        data = (self.root / "nested/plans/result.json").read_bytes()
        self.assertNotIn(b"\r", data)
        self.assertEqual(json.loads(data), winners[0])

    def test_links_are_never_followed_even_inside_root(self):
        target = self.touch("real/app.py")
        link = self.root / "alias"
        try:
            link.symlink_to(target.parent, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(str(exc))
        (self.root / "other.py").symlink_to(target)
        (self.root / "broken.json").symlink_to(self.root / "absent.json")
        self.assertEqual(self.reads(), ["real/app.py"])
        with self.assertRaises(ValueError):
            generate(link)
        with self.assertRaises(ValueError):
            init_plan(self.root, "alias/nested/result.json")
        self.assertFalse((target.parent / "nested").exists())
        with self.assertRaises((FileExistsError, ValueError)):
            init_plan(self.root, "broken.json")
        self.assertFalse((self.root / "absent.json").exists())

    def test_hard_link_does_not_expose_excluded_file(self):
        secret = self.touch(".env")
        (self.root / "main.py").hardlink_to(secret)
        self.assertEqual(self.reads(), [])

    @unittest.skipUnless(os.name == "nt", "Windows directory junction")
    def test_windows_junction(self):
        import _winapi

        real = self.touch("real/app.py").parent
        alias = self.root / "alias"
        _winapi.CreateJunction(str(real), str(alias))
        self.assertEqual(self.reads(), ["real/app.py"])
        with self.assertRaises(ValueError):
            generate(alias)
        with self.assertRaises(ValueError):
            init_plan(self.root, "alias/nested/out.json")
        self.assertFalse((real / "nested").exists())

    def test_scan_and_read_limits(self):
        for i in range(60):
            self.touch(f"src/helper{i}.py")
        self.touch("src/main.py")
        self.touch("tests/test_app.py")
        self.touch("deep/" * 12 + "ignored.py")
        reads = self.reads()
        self.assertLess(len(reads), 60)
        self.assertIn("src/main.py", reads)
        self.assertIn("tests/test_app.py", reads)
        self.assertFalse(any("deep" in p for p in reads))
        with patch("workbench.bootstrap._MAX_ENTRIES", 2):
            self.assertEqual(self.reads(), [])

    def test_directory_limit_prioritizes_source_over_unrelated_trees(self):
        for i in range(10):
            self.touch(f"archive{i}/old.js")
        self.touch("src/main.js")
        with (
            patch("workbench.bootstrap._MAX_DIRS", 3),
            patch("os.scandir", wraps=os.scandir) as scan,
        ):
            self.assertEqual(self.reads(), ["src/main.js", "archive0/old.js"])
            self.assertEqual(scan.call_count, 3)

    def test_case_collisions_do_not_create_empty_branches(self):
        candidates = [("tests", Path("FooTest.py")), ("source", Path("footest.py"))]
        with patch("workbench.bootstrap._files", return_value=candidates):
            plan = generate(self.root)
        self.assertEqual(len(plan["tasks"]), 1)
        self.assertEqual(plan["tasks"][0]["reads"], ["FooTest.py"])

    @unittest.skipIf(os.name == "nt", "POSIX filenames and special files")
    def test_unsafe_names_case_collisions_and_fifo(self):
        for name in (
            "App.py",
            "app.py",
            "a:b.py",
            "bad\nname.py",
            "aux.py",
            "x\\y.py",
            "folder./test.py",
            "foo?.go",
            "bad\u202ename.py",
        ):
            self.touch(name)
        os.mkfifo(self.root / "pipe.py")
        self.assertEqual(self.reads(), ["App.py"])

    def test_excludes_artifacts_and_hidden_dirs(self):
        for name in (
            "node_modules/a.js",
            "target/a.rs",
            ".git/hooks/tool.py",
            ".workbench/x.py",
            "VENDOR/third_party.js",
            "dist/compiled.js",
            "src/bundle.min.js",
            "src/SECRETS.py",
            "src/client_credentials.ts",
            "keys/setup.py",
            "src/api-key.go",
            "README.md.bak",
            "private.pem",
            "photo.png",
            "notes.txt",
            "tests/data.bin",
            "secrets/package.json",
            "not relevant.json",
            "src/main.ts",
        ):
            self.touch(name)
        self.assertEqual(self.reads(), ["src/main.ts"])


if __name__ == "__main__":
    unittest.main()
