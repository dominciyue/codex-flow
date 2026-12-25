import os
import subprocess
import sys
import unittest
from workbench import core


class LabTests(unittest.TestCase):
    def test_documented_experiments_are_runnable(self):
        topics = [n for n in core.handbook() if n.get("lab")]
        labs = {n["lab"] for n in topics}
        self.assertEqual(len(topics), 8)
        self.assertEqual(labs, {"memory", "retrieval", "coding", "planning"})
        for name in sorted(labs):
            with self.subTest(lab=name):
                path = f"experiments/labs/{name}.py"
                for n in topics:
                    if n["lab"] == name:
                        self.assertIn(f"python {path}", n["steps"])
                result = subprocess.run(
                    [sys.executable, "-X", "utf8", path],
                    cwd=core.BASE,
                    capture_output=True,
                    timeout=15,
                    env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                )
                self.assertEqual(
                    result.returncode, 0, result.stderr.decode("utf8", errors="replace")
                )
                self.assertTrue(result.stdout.strip())
