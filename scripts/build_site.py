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

from workbench import __version__, capacity, core, schedule_report

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
URL = "https://dominciyue.github.io/codex-flow/"
REPO = "https://github.com/dominciyue/codex-flow"


def _source(name: str) -> str:
    return (SITE / name).read_text(encoding="utf-8")


def _trails():
    """Draw two sets of merging paths using the same geometry as the brand mark."""
    paths = []
    for i, start in enumerate((35, 81, 127, 172, 218, 263, 309)):
        y = 171 + (i - 3) * 9
        path = f"M-6 {start} H58 C156 {start}, 164 {y}, 269 {y} H456"
        paths.append(f'<path d="{path}" opacity=".25"/>')
        if i in (1, 3, 5):
            paths.append(
                f'<path class="pulse" d="{path}" pathLength="100" stroke-width="2"/>'
                f'<circle cx="{260 + i * 13}" cy="{y}" r="2.5" fill="currentColor"/>'
            )
    return (
        '<svg viewBox="0 0 460 344" fill="none" stroke="currentColor" stroke-width="1" '
        'stroke-linecap="round">' + "".join(paths) + "</svg>"
    ) * 2


def homepage(language):
    text = json.loads(_source("home.json"))[language]
    zh = language == "zh"
    return Template(_source("home.html")).substitute(
        **text,
        url=URL,
        repo=REPO,
        root="../" if zh else "./",
        local_url=URL + ("zh/" if zh else ""),
        other="../" if zh else "./zh/",
        locale="zh-CN" if zh else "en",
        lang=language,
        suffix="zh-CN" if zh else "en",
        version=__version__,
        logo=_source("mark.svg").strip(),
        trails=_trails(),
        font=b64encode((SITE / "manrope-latin.woff2").read_bytes()).decode(),
        license_text=_source("Manrope-OFL.txt"),
        css=_source("home.css"),
        js=_source("home.js"),
    )


def demo(language):
    name = {"zh": "plan.json", "en": "plan.en.json"}[language]
    original = core.read_plan(ROOT / "examples" / name)
    shared = deepcopy(original)
    tasks = {task["id"]: task for task in shared["tasks"]}
    tasks["plan-test"]["writes"] = tasks["meter-test"]["writes"].copy()
    return [{"plan": plan, "report": capacity.analyze(plan)} for plan in (original, shared)]


def render(language):
    text = json.loads((SITE / "copy.json").read_text(encoding="utf-8"))[language]
    data = json.dumps(demo(language), ensure_ascii=False, separators=(",", ":"))
    return Template((SITE / "index.html").read_text(encoding="utf-8")).substitute(
        **text,
        repo=REPO,
        version=__version__,
        url=URL,
        local_url=URL + ("zh/demo/" if language == "zh" else "demo/"),
        locale="zh-CN" if language == "zh" else "en",
        other="../../demo/" if language == "zh" else "../zh/demo/",
        home="../",
        logo=_source("mark.svg").strip(),
        css=(SITE / "style.css").read_text(encoding="utf-8"),
        js=(SITE / "demo.js").read_text(encoding="utf-8"),
        data=data.replace("<", "\\u003c"),
    )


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
