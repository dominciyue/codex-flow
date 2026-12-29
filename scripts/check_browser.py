"""Run the local board's Playwright checks with disposable plans and no model calls."""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]


def main():
    sys.path.insert(0, str(ROOT))
    from workbench import core, server

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", help="Installed Chromium channel, e.g. chrome or msedge")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        project = server.Project(core.DEFAULT, setup_root=root)
        copy = project.handle("create", {"plan": core.read_plan(core.DEFAULT)})
        with server.make_server(project) as host:
            thread = threading.Thread(target=host.serve_forever, daemon=True)
            thread.start()
            try:
                subprocess.run(
                    [
                        "node",
                        ROOT / "scripts/check_browser.js",
                        f"http://127.0.0.1:{host.server_port}/",
                        copy["key"],
                        args.channel or "",
                    ],
                    check=True,
                    timeout=180,
                    cwd=ROOT,
                )
            finally:
                host.shutdown()
                thread.join(timeout=5)
        # Only the final test submits evidence. The saved copy must be untouched.
        snapshot = project.current("main")[1]
        assert snapshot["revision"] == 5
        assert snapshot["history"][1]["evidence"] == ["planner.py:42"]
        assert snapshot["tasks"]["map"]["evidence"] == []
        assert snapshot["tasks"]["map"]["status"] == "pending"
        assert snapshot["tasks"]["sample"]["note"] == "Verified totals"
        assert snapshot["tasks"]["sources"]["status"] == "pending"
        assert project.current(copy["key"])[1]["revision"] == 0


if __name__ == "__main__":
    main()
