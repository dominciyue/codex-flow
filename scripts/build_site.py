"""Build the bilingual public demo from tracked examples, never a project plan."""

from __future__ import annotations

import argparse
from base64 import b64encode
import json
from copy import deepcopy
from pathlib import Path
from string import Template

if __name__ == "__main__" and not __package__:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from workbench import __version__, capacity, core, schedule_report, state

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
URL = "https://dominciyue.github.io/codex-flow/"
REPO = "https://github.com/dominciyue/codex-flow"


def _source(name: str) -> str:
    return (SITE / name).read_text(encoding="utf-8")


def homepage(language):
    return render(language, standalone=False)


def demo(language):
    name = {"zh": "plan.json", "en": "plan.en.json"}[language]
    original = core.read_plan(ROOT / "examples" / name)
    shared = deepcopy(original)
    tasks = {task["id"]: task for task in shared["tasks"]}
    tasks["plan-test"]["writes"] = tasks["meter-test"]["writes"].copy()
    samples = []
    for plan in (original, shared):
        snapshot = state.initial(plan)
        prompts = {
            task["id"]: core.task_prompt(plan, snapshot, task["id"]) for task in plan["tasks"]
        }
        samples.append({"plan": plan, "report": capacity.analyze(plan), "briefs": prompts})
    return samples


def reopen_case():
    """Compute the four-task replay with the same transitions as the local board."""
    branches = ["source-1", "tests", "config"]
    plan = {
        "max_parallel": 3,
        "tasks": [{"id": tid} for tid in branches]
        + [{"id": "synthesis", "depends_on": branches}],
    }
    saved = state.initial(plan)
    for task in plan["tasks"]:
        tid = task["id"]
        saved = state.transition(plan, saved, tid, "start")
        saved = state.transition(plan, saved, tid, "finish", "Checked", [tid])
    reopened = state.transition(plan, saved, "source-1", "reopen", "Recheck the path logic")
    return [state.statuses(plan, snapshot) for snapshot in (saved, reopened)]


def render(language, *, standalone=True):
    text = json.loads(_source("copy.json"))[language]
    zh = language == "zh"
    prefix = "zh/" if zh else ""
    route = "demo/" if standalone else ""
    root = "../" * (int(zh) + int(standalone)) or "./"
    data = json.dumps(demo(language), ensure_ascii=False, separators=(",", ":"))
    values = dict(
        text,
        title=text["demoTitle" if standalone else "homeTitle"],
        layout="standalone" if standalone else "landing",
        repo=REPO,
        version=__version__,
        url=URL,
        local_url=URL + prefix + route,
        heading="h1" if standalone else "h2",
        route=route,
        root=root,
        locale="zh-CN" if zh else "en",
        suffix="zh-CN" if zh else "en",
        lang=language,
        other=root + ("" if zh else "zh/") + route,
        home="../" if standalone else "./",
        expanded="./" if standalone else "./demo/",
        logo=_source("mark.svg").strip(),
        artwork=_source("flight.svg") if not standalone else "",
        font=b64encode((SITE / "manrope-latin.woff2").read_bytes()).decode(),
        license_text=_source("Manrope-OFL.txt"),
        css=_source("style.css"),
        js=_source("demo.js"),
        replay=json.dumps(reopen_case(), separators=(",", ":")),
        data=data.replace("<", "\\u003c"),
    )
    hero = "" if standalone else Template(_source("home.html")).substitute(values)
    return Template(_source("index.html")).substitute(values, hero=hero)


def build(folder):
    for language in ("en", "zh"):
        dest = folder / ("zh" if language == "zh" else "")
        (dest / "demo").mkdir(parents=True, exist_ok=True)
        (dest / "index.html").write_text(homepage(language), encoding="utf-8", newline="\n")
        (dest / "demo/index.html").write_text(render(language), encoding="utf-8", newline="\n")
        suffix = "zh-CN" if language == "zh" else "en"
        report = schedule_report.render(demo(language)[0]["plan"], language)
        (folder / f"schedule.{suffix}.html").write_text(report, encoding="utf-8", newline="\n")
    (folder / "favicon.svg").write_text(_source("mark.svg"), encoding="utf-8", newline="\n")
    (folder / ".nojekyll").touch()
    (folder / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {URL}sitemap.xml\n")
    (folder / "sitemap.xml").write_text(
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(
            f"<url><loc>{URL}{path}</loc></url>" for path in ("", "zh/", "demo/", "zh/demo/")
        )
        + "</urlset>\n",
        encoding="utf-8",
        newline="\n",
    )
    for language in ("en", "zh"):
        cover = SITE / f"cover-{language}.png"
        if cover.is_file():
            (folder / cover.name).write_bytes(cover.read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "build/site")
    build(parser.parse_args().out)
