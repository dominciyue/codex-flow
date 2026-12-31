"""Assemble local release files from the committed tree. Never publish or run a model."""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
from hashlib import file_digest
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def review_examples(dest, scratch, timestamp):
    from scripts import build_site
    from workbench import core, htmlreport, server, skill

    site = scratch / "site"
    build_site.build(site)
    skill.archive(dest / "codex-flow-skill.zip", core.BASE / "LICENSE")
    for lang, suffix in (("en", "en"), ("zh", "zh-CN")):
        zh = lang == "zh"
        shutil.copyfile(
            site / ("zh/demo/index.html" if zh else "demo/index.html"),
            dest / f"demo.{suffix}.html",
        )
        schedule = f"schedule.{suffix}.html"
        shutil.copyfile(site / schedule, dest / schedule)
        project = server.Project(core.DEFAULT, scratch / f"{lang}.json", scratch / "plans")
        options = dict(key="main", language=lang, **project.handle("revision", {}))
        sample = core.BASE / "examples" / ("receipt.json" if zh else "receipt.en.json")
        content = base64.b64encode(sample.read_bytes()).decode("ascii")
        notes = {
            "map": (
                "演示记录。调度器优先处理剩余依赖链较长的任务，并推迟文件范围冲突的任务。"
                if zh
                else "Sample review. The scheduler prioritizes longer chains and defers conflicting tasks."
            ),
            "sample": (
                "演示记录。两次累计值分别为 150 和 190。后一条已包含前一条的用量。"
                if zh
                else "Sample review. The second cumulative total of 190 already includes the first 150."
            ),
        }
        # Keep the handoff references in sync with the checked-in synthetic answers.
        records = [
            dict(
                id=row["id"],
                note=notes[row["id"]],
                evidence=re.findall(r"[a-z_/-]+\.(?:py|jsonl):\d+-\d+", row["answer"]),
            )
            for row in core.read_json(sample)["results"]
            if row["status"] == "ok"
        ]
        (dest / f"briefs.{suffix}.zip").write_bytes(project.handle("bundle", options))
        # The sample answer only searched test_planner.py. The wider suite
        # already contains the proposed regression check in another module.
        source = next(item for item in records if item["id"] == "map")
        source["evidence"].append("tests/test_plan_format.py:103")
        source["finding"] = dict(
            citation=len(source["evidence"]),
            impact="medium",
            signal="refuted",
            title="没有测试区分 src 和 src-old"
            if zh
            else "No test distinguishes src from src-old",
        )
        batch = dict(options, content=content, records=records)
        preview = project.handle("preview-reviews", batch)
        issue = preview["findings"][0]
        if issue["suggestion"] != "skip" or issue["decision"] is not None:
            raise ValueError("Expected a no-change suggestion awaiting a decision.")
        decision = dict(
            finding=issue["id"],
            verdict="skip",
            reason="另一份测试已经检查这两个目录可以并行，无需重复添加。"
            if zh
            else "The plan format suite already checks that these paths can run together. Keep the existing test.",
        )
        batch.update(preview_key=preview["preview_key"], decisions=[decision])
        proposed = project.handle("preview-reviews", batch)
        saved = project.handle("record-reviews", batch)
        if (
            saved["state"]["revision"] != 6
            or saved["statuses"]["sources"] != "ready"
            or proposed["findings"] != [dict(saved["findings"][0], previous_decision=None)]
            or saved["findings"][0]["decision"]["reason"] != decision["reason"]
        ):
            raise ValueError("Expected one confirmed decision in the exported review.")
        # The release examples use the commit time, never the maintainer's clock.
        for event in saved["state"]["history"]:
            event["at"] = timestamp
        html = htmlreport.render(
            core.read_plan(core.DEFAULT), saved["state"], lang, display=saved["plan"]
        )
        (dest / f"handoff.{suffix}.html").write_text(html, encoding="utf-8", newline="\n")


def checksums(dest, version):
    expected = {
        "Codex-Flow.zip",
        "codex-flow-skill.zip",
        f"codex_flow_workbench-{version}.tar.gz",
        f"codex_flow_workbench-{version}-py3-none-any.whl",
    }
    for lang in ("en", "zh-CN"):
        expected.add(f"briefs.{lang}.zip")
        expected.update(f"{name}.{lang}.html" for name in ("demo", "handoff", "schedule"))
    if {p.name for p in dest.iterdir()} != expected:
        raise ValueError("Missing or unexpected release files.")
    with (dest / "SHA256SUMS.txt").open("x", encoding="ascii", newline="\n") as output:
        for name in sorted(expected):
            with (dest / name).open("rb") as stream:
                output.write(f"{file_digest(stream, 'sha256').hexdigest()}  {name}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    parser.add_argument("--no-isolation", action="store_true", help="Use installed build tools")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    dest = args.out.absolute()
    if dest.exists() or dest.is_symlink():
        parser.error("Choose a new output directory.")
    commit, epoch = subprocess.check_output(
        ["git", "show", "-s", "--format=%H %ct", "HEAD"], cwd=root, text=True
    ).split()
    print(f"Building {commit} from tracked files only", flush=True)
    with TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        assets = scratch / "assets"
        assets.mkdir()
        archive = assets / "Codex-Flow.zip"
        subprocess.run(
            ["git", "archive", "--format=zip", "--prefix=Codex-Flow/", "-o", archive, commit],
            cwd=root,
            check=True,
        )
        with ZipFile(archive) as source:
            source.extractall(scratch)
        src = scratch / "Codex-Flow"
        # Imports below and the build both use the archive, not local changes.
        sys.path.insert(0, str(src))
        from workbench import __version__

        build = [sys.executable, "-m", "build", "--outdir", str(assets)]
        if args.no_isolation:
            build.append("--no-isolation")
        subprocess.run(build, cwd=src, check=True)
        wheel = assets / f"codex_flow_workbench-{__version__}-py3-none-any.whl"
        subprocess.run([sys.executable, "scripts/smoke_install.py", wheel], cwd=src, check=True)
        review_examples(
            assets, scratch, datetime.fromtimestamp(int(epoch), timezone.utc).isoformat()
        )
        checksums(assets, __version__)
        shutil.copytree(assets, dest)
        print(f"Built Codex Flow {__version__} in {dest}")


if __name__ == "__main__":
    main()
