import tempfile
import unittest
from pathlib import Path

from workbench.contextpack import build_pack
from workbench.planner import _path


class PackLimitsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, data):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else data.encode())
        return p

    def test_character_budget_and_stable_output(self):
        self.write("notes.txt", "alpha\n" * 500)
        a = build_pack(self.root, ["notes.txt"], budget=320)
        b = build_pack(self.root, ["notes.txt"], budget=320)
        self.assertLessEqual(a["used_chars"], 320)
        self.assertLessEqual(len(a["markdown"]), 320)
        self.assertEqual(a, b)

    def test_keyword_deep_in_long_document_is_selected(self):
        self.write(
            "deep.txt",
            "ordinary\n" * 100 + "needle appears here\n" + "ordinary\n" * 100,
        )
        result = build_pack(self.root, ["deep.txt"], budget=500, keywords=["needle"])
        self.assertIn("needle appears here", result["markdown"])

    def test_overlong_single_line_is_bounded(self):
        self.write("long.txt", "prefix needle " + "x" * 5000)
        result = build_pack(self.root, ["long.txt"], budget=400, keywords=["needle"])
        self.assertLessEqual(len(result["markdown"]), 400)
        self.assertIn("needle", result["markdown"])

    def test_excludes_paths_links_hidden_config_and_binary(self):
        self.write("visible.txt", "visible")
        self.write("secret.txt", "secret")
        self.write(".env.local", "hidden")
        self.write("config.toml", "hidden")
        self.write("image.png", b"\x89PNG\x00binary")
        paths = ["visible.txt", "secret.txt", ".env.local", "config.toml", "image.png"]
        result = build_pack(self.root, paths)
        self.assertEqual(result["included"], ["visible.txt"])
        self.assertNotIn("secret", result["markdown"])
        self.assertTrue(set(paths[1:]).issubset(set(result["omitted"])))
        link = self.root / "link.txt"
        try:
            link.symlink_to(self.root / "visible.txt")
        except (OSError, NotImplementedError):
            self.skipTest("符号链接无法创建")
        with self.assertRaises(ValueError):
            build_pack(self.root, ["link.txt"])

    def test_binary_and_invalid_utf8_are_omitted(self):
        self.write("zero.txt", b"abc\x00def")
        self.write("invalid.txt", b"\xff\xfe\xfd")
        result = build_pack(self.root, ["zero.txt", "invalid.txt"])
        self.assertEqual(result["included"], [])
        self.assertEqual(set(result["omitted"]), {"zero.txt", "invalid.txt"})

    def test_duplicate_path_is_included_once(self):
        self.write("same.txt", "same")
        result = build_pack(self.root, ["same.txt", "same.txt"])
        self.assertEqual(result["included"], ["same.txt"])

    def test_planner_path_rejects_absolute_and_unsafe_names(self):
        for value in ("/tmp/x", "\\tmp\\x", "C:/x", "a\\b", "a:b", "a/*", "con.txt"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    _path(value, "paths", "context")
        self.assertEqual(_path("src/file.txt", "paths", "context"), "src/file.txt")


if __name__ == "__main__":
    unittest.main()
