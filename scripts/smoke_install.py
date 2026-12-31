"""Exercise the actual wheel from an unrelated, temporary project, without a model."""

from __future__ import annotations

import argparse
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import subprocess
import tempfile
import sys
import threading
import venv
from zipfile import ZipFile


def smoke(wheel: Path, folder: Path):
    wheel = wheel.resolve(strict=True)
    with ZipFile(wheel) as package:
        members = package.namelist()
        assert not any(
            name.endswith((".state.json", ".lock", ".pyc", ".log"))
            or ".workbench/" in name
            or "__pycache__/" in name
            for name in members
        ), "Private files in wheel"
        assert any(name.endswith(".dist-info/licenses/LICENSE") for name in members)
        assert "workbench/assets/schema/plan.schema.json" in members
        assert "workbench/assets/skills/codex-flow/SKILL.md" in members

    env = dict(os.environ, PYTHONUTF8="1", PYTHONNOUSERSITE="1", PIP_CONFIG_FILE=os.devnull)
    for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "PIP_TARGET", "PIP_PREFIX"):
        env.pop(key, None)
    project = folder / "demo project"
    project.mkdir()
    envroot = folder / "venv"
    venv.EnvBuilder(with_pip=True).create(envroot)
    scripts = envroot / ("Scripts" if os.name == "nt" else "bin")
    ext = ".exe" if os.name == "nt" else ""

    def run(program, *args, data=None):
        result = subprocess.run(
            [scripts / (program + ext), *args],
            cwd=project,
            env=env,
            input=data,
            stdout=subprocess.PIPE,
            encoding="utf-8",
            timeout=60,
            check=True,
        )
        return result.stdout

    run("python", "-m", "pip", "--isolated", "install", "--no-index", "--no-deps", str(wheel))

    def cli(*args):
        return run("codex-flow", *args)

    version = cli("--version").strip()
    assert "codex-flow " in version
    isolated = folder.resolve() / "isolated skill"
    isolated.mkdir()
    cli("skill", "install", "--project", str(isolated))
    result = json.loads(cli("skill", "check", "--project", str(isolated), "--json"))
    assert result["status"] == "installed"
    assert (isolated / ".agents/skills/codex-flow/SKILL.md").is_file()
    before = json.loads(cli("doctor", "--json"))
    assert before["ok"] and any(
        c["id"] == "plan" and c["status"] == "warn" for c in before["checks"]
    )
    assert json.loads(cli("check"))["waves"]
    capacity = json.loads(cli("capacity", "--json"))
    assert capacity["demo"] and capacity["best_limit"] == 3
    assert [row["wave_count"] for row in capacity["scenarios"]] == [8, 5, 4, 4, 4, 4]
    cli("capacity", "--format", "html", "--out", "schedule.html")
    schedule = (project / "schedule.html").read_text(encoding="utf-8")
    assert 'id="limit-6"' in schedule and "Map task dependencies" in schedule
    assert json.loads(cli("next", "--lang", "en", "--json"))["demo"]
    cli("bundle", "--lang", "en", "--out", "briefs.zip")
    with ZipFile(project / "briefs.zip") as archive:
        assert archive.namelist() == [
            "README.md",
            "01-map.txt",
            "02-sample.txt",
            "03-sources.txt",
        ]
        assert b"Acceptance criteria" in archive.read("02-sample.txt")
    receipt_path = run(
        "python",
        "-c",
        "from workbench import core; print(core.BASE / 'examples/receipt.en.json')",
    ).strip()
    result = json.loads(cli("review", receipt_path, "--summary", "--json", "--task", "sample"))
    assert result["results"][0]["id"] == "sample" and "answer" not in result["results"][0]
    for topic in ("coding", "planning", "memory", "retrieval"):
        assert cli("lab", topic).strip()
    for language, term in (("en", "RAG"), ("zh", "上下文")):
        assert json.loads(cli("search", term, "--lang", language))
    assert not (project / ".workbench").exists()

    (project / "app.py").write_text("def hello(): return 'hello'\n", encoding="utf-8")
    (project / "README.md").write_text("# Demo\n", encoding="utf-8")
    preview = json.loads(cli("init", "--preview"))
    assert not (project / ".workbench").exists()
    cli("init")
    plan = project / ".workbench" / "plan.json"
    assert json.loads(plan.read_text(encoding="utf-8")) == preview
    assert json.loads(cli("doctor", "--json"))["ok"]
    assert cli("graph").startswith("flowchart TD")
    assert cli("graph", "--format", "dot").startswith("digraph tasks")
    assert cli("graph", "--format", "markdown").startswith("```mermaid")
    assert json.loads(cli("check"))["waves"]
    first = json.loads(cli("status"))["batch"][0]
    suggestion = json.loads(cli("next", "--json"))
    assert not suggestion["demo"] and suggestion["batch"][0] == first
    assert cli("brief") == cli("brief", first)
    assert "Acceptance criteria" in cli("brief", first)
    dispatched = json.loads(cli("dispatch", "--task", first, "--speed", "fast"))
    assert dispatched[0]["status"] == "preview"
    assert "--service-tier" in dispatched[0]["command"]
    cli("start", first)
    cli("finish", first, "--note", "Sample reviewed", "--evidence", "app.py:1")
    assert "app.py:1" in cli("report")
    listing = json.loads(cli("plans", "--json"))
    assert listing["plans"][0]["completed"] == 1 and listing["skipped"] == 0
    cli("report", "--format", "html", "--out", "handoff.html", "--lang", "zh")
    html = (project / "handoff.html").read_text(encoding="utf-8")
    assert "交接记录" in html and "app.py:1" in html and "<script" not in html
    assert f"{first} · done" in cli("graph")
    assert "app.py:1" not in cli("graph")

    # The first exported handoff must already contain the decision, without a
    # second CLI invocation to update the issue or regenerate the HTML.
    selected = ["--plan", str(plan), "--state", "trial.state.json", "--lang", "en"]
    reason = "The test covers the existing behavior."
    result = run(
        "codex-flow",
        "record",
        "--triage",
        "--handoff",
        "trial.html",
        *selected,
        data="Checked\napp.py:1\n3\n2\nCoverage gap\n\nF3\n4\n" + reason + "\nsave\n",
    )
    assert "Decisions saved" in result
    assert reason in (project / "trial.html").read_text(encoding="utf-8")
    assert json.loads(cli("findings", "--json", *selected))["revision"] == 4

    requests = [
        dict(id=1, method="initialize", params={"protocolVersion": "2025-11-25"}),
        dict(method="notifications/initialized"),
        dict(id=2, method="tools/call", params={"name": "flow_status"}),
    ]
    payload = "".join(json.dumps(dict(jsonrpc="2.0", **r)) + "\n" for r in requests)
    replies = [json.loads(line) for line in run("codex-flow-mcp", data=payload).splitlines()]
    status = json.loads(replies[-1]["result"]["content"][0]["text"])
    assert status["statuses"][first] == "done" and status["revision"] == 2

    # A Windows virtual-environment launcher can exit before its server child.
    # Let the installed interpreter own both ends of the check and shut down cleanly.
    assert "--port" in cli("serve", "--help")
    run("python", "-I", str(Path(__file__).resolve()), "--http", first)
    print(
        f"PASS {version} on Python {sys.version.split()[0]} · isolated CLI, plans, MCP, HTTP and packaged assets"
    )


def check_http(first):
    from workbench import core
    from workbench.server import Project, make_server

    assert core.BASE.is_relative_to(Path(sys.prefix).resolve())
    preview = core.read_plan(core.project_plan())
    server = make_server(Project(core.project_plan()))
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        for path in (
            "/",
            "/app.js",
            "/logo.svg",
            "/style.css",
            "/mobile.css",
            "/plan-form.css",
            "/plan-form.js",
            "/quick.css",
            "/quick.js",
            "/start.css",
            "/resume.css",
            "/resume.js",
            "/review.js",
            "/review.css",
            "/drafts.js",
            "/api/data",
        ):
            conn = HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                if path.startswith("/api"):
                    conn.request(
                        "POST",
                        path,
                        '{"language":"en"}',
                        {"X-Flow": "local", "Content-Type": "application/json"},
                    )
                else:
                    conn.request("GET", path)
                response = conn.getresponse()
                content = response.read()
                assert response.status == 200 and content, path
                if path.startswith("/api"):
                    dashboard = json.loads(content)
                    assert dashboard["plan"] == preview
                    assert dashboard["statuses"][first] == "done"
                    assert len(dashboard["notes_en"]) == len(dashboard["notes"]) > 0
                    assert dashboard["templates"]
                    assert all(
                        note["command"] == "codex-flow lab " + note["lab"]
                        for note in dashboard["notes_en"]
                        if note.get("lab")
                    )
            finally:
                conn.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        assert not thread.is_alive()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--http", help=argparse.SUPPRESS)
    parser.add_argument("wheel", type=Path, nargs="?")
    args = parser.parse_args()
    if args.http:
        check_http(args.http)
        sys.exit(0)
    if not args.wheel:
        candidates = list(Path("dist").glob("codex_flow_workbench-*.whl"))
        if len(candidates) != 1:
            parser.error("Build one wheel in dist/ or supply its path.")
        args.wheel = candidates[0]
    if not __debug__:
        parser.error("Enable Python assertions to run the smoke checks.")
    with tempfile.TemporaryDirectory() as temp:
        smoke(args.wheel, Path(temp))
