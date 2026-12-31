"""The downloads should tell the same story as the offline review walkthrough."""

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from scripts import build_release


class ReleaseExampleTests(unittest.TestCase):
    def test_the_same_sample_has_repeatable_offline_downloads(self):
        base = Path(self.enterContext(TemporaryDirectory()))
        samples = []
        for name in ("one", "two"):
            scratch = base / name
            dest = scratch / "assets"
            dest.mkdir(parents=True)
            build_release.review_examples(dest, scratch, "2026-01-01T00:00:00+00:00")
            samples.append({p.name: p.read_bytes() for p in dest.iterdir()})
        self.assertEqual(len(samples[0]), 9)
        with ZipFile(dest / "codex-flow-skill.zip") as z:
            self.assertEqual(
                set(z.namelist()),
                {"SKILL.md", "references/record.md", "agents/openai.yaml", "LICENSE"},
            )
            self.assertIn(b"name: codex-flow", z.read("SKILL.md"))
            self.assertIn(b"MIT License", z.read("LICENSE"))
            for name in z.namelist():
                self.assertNotIn(b"\r\n", z.read(name))
        self.assertEqual(samples[0], samples[1])
        for lang in ("en", "zh-CN"):
            with ZipFile(dest / f"briefs.{lang}.zip") as archive:
                tasks = {p.split("-", 1)[1] for p in archive.namelist() if p.endswith(".txt")}
                self.assertEqual(tasks, {"map.txt", "sources.txt", "sample.txt"})
            html = (dest / f"handoff.{lang}.html").read_text(encoding="utf-8")
            self.assertIn("workbench/planner.py:", html)
            self.assertIn("examples/usage-demo.jsonl:3-4", html)
            self.assertIn("tests/test_plan_format.py:103", html)
            self.assertIn("No change" if lang == "en" else "无需修改", html)
            self.assertIn('id="other"', html)
            case = Path(__file__).with_name("test_plan_format.py").read_text(encoding="utf8")
            self.assertIn('["src-old"]', case.splitlines()[102])
            self.assertIn("sources", html)
            self.assertNotIn(str(base), html)
        with self.assertRaises(ValueError):
            build_release.checksums(dest, "1.0.0")
        for filename in (
            "Codex-Flow.zip",
            "codex_flow_workbench-1.0.0.tar.gz",
            "codex_flow_workbench-1.0.0-py3-none-any.whl",
        ):
            (dest / filename).write_bytes(b"fixture")
        build_release.checksums(dest, "1.0.0")
        lines = (dest / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines()
        self.assertEqual(len(lines), 12)
        for line in lines:
            digest, filename = line.split("  ")
            self.assertEqual(digest, hashlib.sha256((dest / filename).read_bytes()).hexdigest())
