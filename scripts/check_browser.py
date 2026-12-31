"""Check the board and a temporary copy of the public demo without model calls."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]


class StaticFiles(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


@contextmanager
def serve(host):
    with host:
        thread = threading.Thread(target=host.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{host.server_port}/"
        finally:
            host.shutdown()
            thread.join(timeout=5)


def main():
    sys.path.insert(0, str(ROOT))
    from scripts import build_site
    from workbench import core, server, state

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", help="Installed Chromium channel, e.g. chrome or msedge")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        sample = root / "Example project"
        (sample / "tests").mkdir(parents=True)
        for name in ("README.md", "main.py", "tests/test_main.py"):
            (sample / name).touch()
        project = server.Project(core.DEFAULT, setup_root=sample)
        copy = project.handle("create", {"plan": core.read_plan(core.DEFAULT)})
        # Match the GitHub Pages subdirectory, including language switches and links.
        public = root / "public"
        build_site.build(public / "codex-flow")
        files = partial(StaticFiles, directory=str(public))
        with (
            serve(server.make_server(project)) as board,
            serve(ThreadingHTTPServer(("127.0.0.1", 0), files)) as site,
        ):
            subprocess.run(
                [
                    "node",
                    ROOT / "scripts/check_browser.js",
                    board,
                    copy["key"],
                    args.channel or "",
                    site + "codex-flow/",
                ],
                check=True,
                timeout=180,
                cwd=ROOT,
            )
        # Demo evidence, the saved copy and the newly created plan are separate.
        workspace = sample / ".workbench"
        snapshot = state.load(workspace / "demo.state.json", core.read_plan(core.DEFAULT))
        assert snapshot["revision"] == 10
        assert [event["action"] for event in snapshot["history"]] == [
            "start",
            "finish",
            "finding",
            "start",
            "finish",
            "finding",
            "decide",
            "finding",
            "decide",
            "reopen",
        ]
        assert snapshot["history"][6]["note"] == "Compare both counters <again>"
        assert snapshot["history"][1]["evidence"] == ["planner.py:42", "planner.py:49"]
        assert snapshot["tasks"]["map"]["evidence"] == []
        assert snapshot["tasks"]["map"]["status"] == "pending"
        assert snapshot["tasks"]["sample"]["note"] == "Verified totals"
        assert snapshot["tasks"]["sources"]["status"] == "pending"
        assert project.current(copy["key"])[1]["revision"] == 0
        saved = set(project.choices()) - {"main", copy["key"]}
        assert len(saved) == 2
        limits = set()
        for key in saved:
            captured, progress, _ = project.current(key)
            assert captured["title"] == "Checked copy"
            assert progress["revision"] == 0
            limits.add(captured["max_parallel"])
        assert limits == {2, 4}
        assert project.current("main")[1]["revision"] == 0
        plan = core.read_plan(workspace / "plan.json")
        assert plan["language"] == "zh" and plan["max_parallel"] == 2
        assert not (workspace / "plan.state.json").exists()


if __name__ == "__main__":
    main()
