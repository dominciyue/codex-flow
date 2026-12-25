"""Loopback-only UI. No shell execution, arbitrary filesystem endpoints or remote assets."""

from __future__ import annotations
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import webbrowser
import secrets
from urllib.parse import urlsplit
from . import core, state, planner, usage, experiments
from .messages import diagnostic

STATIC = {
    "/": "index.html",
    "/app.js": "app.js",
    "/style.css": "style.css",
    "/logo.svg": "logo.svg",
    "/mobile.css": "mobile.css",
}
TYPES = {
    ".html": "text/html",
    ".css": "text/css",
    ".js": "text/javascript",
    ".svg": "image/svg+xml",
}
MAX_BODY = 1_000_000


class Project:
    def __init__(self, plan_file, state_file=None, directory=None, logs=None, pairs=None):
        self.plan_file = Path(plan_file).resolve()
        self.state_file = state_file or core.default_state(self.plan_file)
        self.directory = directory or Path.cwd() / ".workbench/plans"
        self.notes = core.handbook()
        self.notes_en = core.handbook("en")
        self.templates = {
            f.stem: core.read_plan(f) for f in sorted((core.BASE / "recipes").glob("*.json"))
        }
        self.templates["example"] = core.read_plan(core.DEFAULT)
        self.templates_en = {
            f.stem: core.read_plan(f) for f in sorted((core.BASE / "recipes/en").glob("*.json"))
        }
        self.templates_en["example"] = core.read_plan(core.DEMO_EN)
        self.templates_en["planner-review"] = core.read_plan(
            core.BASE / "examples/review.en.json"
        )
        self.usage = usage.summarize(logs or [core.BASE / "examples/usage-demo.jsonl"])
        self.pairs = experiments.compare(
            core.read_json(pairs or core.BASE / "experiments/example.json")
        )
        self.demo = {"usage": not logs, "pairs": not pairs}
        self.lock = threading.RLock()
        self.current("main")

    def choices(self):
        options = {"main": self.plan_file}
        if self.directory.is_dir():
            for f in sorted(self.directory.glob("*.json")):
                if (
                    not f.is_symlink()
                    and len(f.stem) == 16
                    and all(c in "0123456789abcdef" for c in f.stem)
                ):
                    options[f.stem] = f
        return options

    def current(self, key):
        path = self.choices().get(key)
        if not path:
            raise ValueError("找不到计划，请刷新")
        plan = core.read_plan(path)
        dest = self.state_file if key == "main" else core.default_state(path)
        return plan, state.load(dest, plan), dest

    def handle(self, op, data):
        if not isinstance(data, dict):
            raise ValueError("请求必须为对象")
        with self.lock:
            lang = data.get("language")
            if lang not in (None, "en", "zh"):
                raise ValueError("Unsupported language")
            key = data.get("key", "main")
            if not isinstance(key, str):
                raise ValueError("计划编号无效")
            if op in ("validate", "create"):
                plan = data.get("plan")
                planner.validate(plan)
                if len(plan["tasks"]) > 200:
                    raise ValueError("工作台每个计划最多容纳 200 项任务")
                if op == "validate":
                    return planner.analyze(plan)
                self.directory.mkdir(parents=True, exist_ok=True)
                key = secrets.token_hex(8)
                with (self.directory / f"{key}.json").open("x", encoding="utf-8") as fh:
                    json.dump(plan, fh, ensure_ascii=False, indent=2)
            plan, s, dest = self.current(key)
            # Keep one canonical state and fingerprint across UI language changes.
            demo = key == "main" and self.plan_file == core.DEFAULT
            display = core.read_plan(core.DEMO_EN) if demo and lang == "en" else plan
            if op == "brief":
                return {"text": core.task_prompt(display, s, data.get("task"), lang)}
            if op == "action":
                if (
                    type(data.get("revision")) is not int
                    or data["revision"] != s["revision"]
                    or data.get("fingerprint") != s["plan_fingerprint"]
                ):
                    raise ValueError("该计划已更新，请刷新后检查最新状态")
                updated = state.transition(
                    plan,
                    s,
                    data.get("task"),
                    data.get("action"),
                    data.get("note", ""),
                    data.get("evidence"),
                )
                state.save(dest, plan, updated, s["revision"])
                s = updated
            elif op not in ("data", "create"):
                raise ValueError("操作无效")
            choices = {}
            for k, path in self.choices().items():
                try:
                    choices[k] = core.read_plan(path)["title"]
                except (OSError, ValueError):
                    continue
            dashboard = core.dashboard(plan, s, lang, display)
            if display is not plan:
                choices["main"] = display["title"]
            return dict(
                key=key,
                choices=choices,
                notes=self.notes,
                notes_en=self.notes_en,
                templates=self.templates_en if lang == "en" else self.templates,
                usage=usage.localize(self.usage, lang),
                pairs=self.pairs,
                demo=self.demo,
                **dashboard,
            )


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        pass

    def respond(self, code, content, kind="application/json"):
        if not isinstance(content, bytes):
            content = json.dumps(content, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'none'",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def local(self):
        port = self.server.server_address[1]
        host = self.headers.get("Host")
        return (
            host in (f"localhost:{port}", f"127.0.0.1:{port}")
            and self.headers.get("Origin", f"http://{host}") == f"http://{host}"
        )

    def do_GET(self):
        if not self.local():
            return self.respond(403, {"error": "仅限本机访问"})
        file = STATIC.get(urlsplit(self.path).path)
        if file:
            path = core.BASE / "web" / file
            return self.respond(200, path.read_bytes(), TYPES[path.suffix])
        self.respond(404, {"error": "找不到资源"})

    def do_POST(self):
        # Drain a bounded request even when rejecting it. On Windows closing
        # with unread bytes can reset the connection before the client sees 403.
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= MAX_BODY:
                raise ValueError
            body = self.rfile.read(size)
        except (ValueError, TimeoutError):
            return self.respond(400, {"error": "请求超时或大小超出 1 MB"})
        if (
            not self.local()
            or self.headers.get("X-Flow") != "local"
            or self.headers.get_content_type() != "application/json"
        ):
            return self.respond(403, {"error": "仅限工作台同源请求"})
        if not self.path.startswith("/api/"):
            return self.respond(404, {"error": "找不到接口"})
        data = None
        try:
            data = json.loads(body)
            result = self.server.project.handle(self.path[5:], data)
        except (ValueError, RecursionError, UnicodeError, OverflowError) as exc:
            lang = data.get("language") if isinstance(data, dict) else None
            return self.respond(400, {"error": diagnostic(exc, lang)})
        except OSError:
            return self.respond(
                409, {"error": "无法读写本地计划或状态文件，请检查权限和磁盘空间"}
            )
        self.respond(200, result)


def make_server(project, port=0):
    if not 0 <= port <= 65535:
        raise ValueError("端口范围为 0 到 65535")
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.project = project
    return server


def serve(args):
    project = Project(args.plan, args.state, logs=args.log, pairs=args.pairs)
    with make_server(project, args.port) as server:
        url = f"http://127.0.0.1:{server.server_address[1]}/"
        print(f"Codex Flow · {url} · Ctrl+C to stop", flush=True)
        if args.open:
            webbrowser.open(url)
        server.serve_forever()
