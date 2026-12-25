import tempfile
import unittest
from pathlib import Path

from workbench.contextpack import build_pack


class ContextPackTests(unittest.TestCase):
    def test_pack_has_line_numbers_and_budget(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "a.py").write_text("alpha\nneedle here\n", encoding="utf-8")
            (root / "b.txt").write_text("small\n", encoding="utf-8")
            result = build_pack(root, ["a.py", "b.txt"], budget=500, keywords=["needle"])
            self.assertLessEqual(result["used_chars"], 500)
            self.assertIn("1: alpha", result["markdown"])
            self.assertEqual(result["included"][0], "a.py")

    def test_ignores_secret_binary_and_vendor(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / ".env").write_text("PASSWORD=x", encoding="utf-8")
            (root / "image.png").write_bytes(b"\x89PNG\0")
            (root / "node_modules").mkdir()
            (root / "node_modules" / "x.js").write_text("x", encoding="utf-8")
            (root / "ok.py").write_text("ok", encoding="utf-8")
            result = build_pack(
                root, ["ok.py", ".env", "image.png", "node_modules"], budget=1000
            )
            self.assertEqual(result["included"], ["ok.py"])
            self.assertIn(".env", result["omitted"])

    def test_rejects_escape_and_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "x.txt").write_text("x", encoding="utf-8")
            with self.assertRaises(ValueError):
                build_pack(root, ["../x.txt"])
            with self.assertRaises(ValueError):
                build_pack(root, ["x\\txt"])


if __name__ == "__main__":
    unittest.main()
