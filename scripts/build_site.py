"""Build the bilingual public demo from tracked examples, never a project plan."""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path
from string import Template

if __name__ == "__main__" and not __package__:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from workbench import __version__, capacity, core

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
URL = "https://dominciyue.github.io/codex-flow/"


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
        version=__version__,
        url=URL,
        local_url=URL + ("zh/" if language == "zh" else ""),
        locale="zh-CN" if language == "zh" else "en",
        other="../" if language == "zh" else "./zh/",
        logo=(ROOT / "web/logo.svg").read_text(encoding="utf-8").strip(),
        css=(SITE / "style.css").read_text(encoding="utf-8"),
        js=(SITE / "demo.js").read_text(encoding="utf-8"),
        data=data.replace("<", "\\u003c"),
    )


def build(folder):
    for language in ("en", "zh"):
        dest = folder / ("zh" if language == "zh" else "")
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "index.html").write_text(render(language), encoding="utf-8", newline="\n")
    (folder / ".nojekyll").touch()
    (folder / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {URL}sitemap.xml\n")
    (folder / "sitemap.xml").write_text(
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"<url><loc>{URL}</loc></url><url><loc>{URL}zh/</loc></url></urlset>\n"
    )
    for language in ("en", "zh"):
        cover = SITE / f"cover-{language}.png"
        if cover.is_file():
            (folder / cover.name).write_bytes(cover.read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "build/site")
    build(parser.parse_args().out)
