"""Exercise the portable launcher without opening a browser or installing a package."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


@unittest.skipUnless(os.name == "nt", "Windows command file")
class WindowsLauncherTests(unittest.TestCase):
    def test_extracted_demo_and_dropped_folder(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        package = root / "Codex Flow"
        project = root / "Project & 文档!"
        project.mkdir()
        module = package / "workbench"
        module.mkdir(parents=True)
        (module / "__init__.py").touch()
        # A stand-in records the actual command-line arguments and exits immediately.
        (module / "__main__.py").write_text(
            "import json, pathlib, sys\n"
            "pathlib.Path('args.json').write_text(json.dumps(sys.argv[1:]), encoding='utf-8')\n",
            encoding="utf-8",
        )
        launcher = package / "Start.cmd"
        shutil.copyfile(Path(__file__).resolve().parents[1] / "Start.cmd", launcher)
        for args, expected in (([], package), ([str(project)], project)):
            with self.subTest(expected=expected):
                subprocess.run(
                    [str(launcher), *args],
                    cwd=root,
                    env={
                        **os.environ,
                        "PATH": str(Path(sys.executable).parent)
                        + os.pathsep
                        + os.environ["PATH"],
                    },
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    timeout=20,
                    check=True,
                )
                argv = json.loads((package / "args.json").read_text(encoding="utf-8"))
                self.assertEqual(argv[:4], ["serve", "--port", "0", "--open"])
                target = argv[argv.index("--root") + 1] if "--root" in argv else "."
                self.assertEqual((package / target).resolve(), expected)
        self.assertEqual(list(project.iterdir()), [])
