"""Loopback-only UI. No shell execution, arbitrary filesystem endpoints or remote assets."""

from __future__ import annotations
import base64
import hashlib
import json
import stat
from copy import deepcopy
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import time
import webbrowser
import secrets
from urllib.parse import urlsplit
from . import (
    __version__,
    bootstrap,
    bundle,
    capacity,
    catalog,
    core,
    findings,
    recheck,
    state,
    planner,
    schedule_report,
    receipts,
    storage,
    usage,
    experiments,
    htmlreport,
    walkthrough,
)
from .messages import diagnostic

STATIC = {
    "/": "index.html",
    "/app.js": "app.js",
    "/style.css": "style.css",
    "/logo.svg": "logo.svg",
    "/mobile.css": "mobile.css",
    "/plan-form.js": "plan-form.js",
    "/plan-form.css": "plan-form.css",
    "/quick.js": "quick.js",
    "/quick.css": "quick.css",
    "/start.css": "start.css",
    "/drafts.js": "drafts.js",
    "/resume.js": "resume.js",
    "/resume.css": "resume.css",
    "/review.js": "review.js",
    "/review.css": "review.css",
    "/findings.js": "findings.js",
    "/findings.css": "findings.css",
    "/walkthrough.js": "walkthrough.js",
    "/walkthrough.css": "walkthrough.css",
}
TYPES = {
    ".html": "text/html",
    ".css": "text/css",
    ".js": "text/javascript",
    ".svg": "image/svg+xml",
}
MAX_BODY = 1_000_000
PREVIEW_TTL = 600


class Project:
    def __init__(
        self,
        plan_file,
        state_file=None,
        directory=None,
        logs=None,
        pairs=None,
        *,
        setup_root=None,
        workspace_root=None,
    ):
        self.setup_root = Path(setup_root).absolute() if setup_root is not None else None
        # Explicit plan/state options disable setup, but copies still belong to --root.
        self.workspace = (
            Path(self.setup_root or workspace_root or Path.cwd()).absolute() / ".workbench"
        )
        self.plan_file = Path(plan_file).resolve()
        self._allow_setup = (
            self.setup_root is not None
            and Path(plan_file).absolute() == core.DEFAULT
            and state_file is None
        )
        self._preview = None
        # Public namespace for this server's per-tab drafts. It grants no permissions.
        self.draft_session = secrets.token_hex(16)
        self.state_file = state_file or core.default_state(
            self.plan_file, self.workspace.parent
        )
        self.directory = directory or self.workspace / "plans"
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

    def _can_setup(self, key):
        return (
            self._allow_setup
            and key == "main"
            and self.plan_file == core.DEFAULT
            and bootstrap.setup_available(self.setup_root)
        )

    def _local_storage(self, path):
        """Keep implicit project storage out of linked directories and files."""
        if not path.is_relative_to(self.workspace):
            return True
        if ".." in path.parts:
            return False
        for component in (*reversed(path.parents), path):
            try:
                info = component.lstat()
            except FileNotFoundError:
                return True
            except OSError:
                return False
            if (
                stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            ):
                return False
            if not stat.S_ISDIR(info.st_mode):
                return component == path and stat.S_ISREG(info.st_mode) and info.st_nlink == 1
        return True

    def _setup(self, op, data):
        lang = data.get("language")
        en = lang == "en"
        limit = data.get("max_parallel")
        fields = {"key", "language", "max_parallel"}
        if op == "setup-create":
            fields.add("token")
        if (
            data.keys() != fields
            or data.get("key") != "main"
            or lang not in ("en", "zh")
            or type(limit) is not int
            or not 1 <= limit <= 6
        ):
            raise ValueError("Invalid setup options." if en else "初始化参数无效")
        if not self._can_setup("main"):
            raise ValueError(
                "Setup unavailable. Check the project folder, plan and state files."
                if en
                else "无法初始化，请检查项目目录、计划和状态文件"
            )
        if op == "setup-preview":
            plan = bootstrap.generate(self.setup_root, language=lang, max_parallel=limit)
            token = secrets.token_urlsafe(32)
            self._preview = (token, time.monotonic(), deepcopy(plan))
            return dict(plan=plan, analysis=planner.analyze(plan), token=token)

        token = data["token"]
        if (
            not self._preview
            or not isinstance(token, str)
            or not token.isascii()
            or not secrets.compare_digest(token, self._preview[0])
            or time.monotonic() - self._preview[1] >= PREVIEW_TTL
            or self._preview[2]["language"] != lang
            or self._preview[2]["max_parallel"] != limit
        ):
            raise ValueError(
                "Invalid or expired preview. Preview again."
                if en
                else "预览无效或已过期，请重新预览"
            )
        expected = self._preview[2]
        self._preview = None
        dest = self.setup_root / ".workbench" / "plan.json"
        plan = bootstrap.init_plan(
            self.setup_root, dest, language=lang, max_parallel=limit, expected_plan=expected
        )
        self.plan_file = dest
        self.state_file = dest.with_suffix(".state.json")
        return plan

    def _copy_available(self, path):
        try:
            return self._local_storage(path) and catalog.is_local_file(path.lstat())
        except OSError:
            return False

    def choices(self):
        options = {"main": self.plan_file}
        if self._local_storage(self.directory) and self.directory.is_dir():
            for f in sorted(self.directory.glob("*.json")):
                if catalog.is_plan_name(f.name) and self._copy_available(f):
                    options[f.stem] = f
        return options

    def current(self, key):
        # Polls and exports need only the selected plan. Check its key before
        # constructing a path and recheck the file on every request.
        if key == "main" and self._local_storage(self.plan_file):
            path = self.plan_file
        elif isinstance(key, str) and catalog.is_plan_name(key + ".json"):
            path = self.directory / (key + ".json")
            if not self._copy_available(path):
                raise ValueError("找不到计划，请刷新")
        else:
            raise ValueError("找不到计划，请刷新")
        plan = core.read_plan(path)
        dest = self.state_file if key == "main" else core.default_state(path)
        if not self._local_storage(dest):
            if key == "main" and self.plan_file == core.DEFAULT:
                return plan, state.initial(plan), None
            raise ValueError("状态文件无效")
        return plan, state.load(dest, plan), dest

    def _example_receipt(self, demo, lang, plan, snapshot):
        if not demo or self.plan_file != core.DEFAULT:
            raise ValueError(
                "Open the bundled demo to try this example."
                if lang == "en"
                else "请在默认演示计划中试用示例。"
            )
        name = "receipt.en.json" if lang == "en" else "receipt.json"
        return receipts.load_bytes((core.BASE / "examples" / name).read_bytes(), plan, snapshot)

    def handle(self, op, data):
        if not isinstance(data, dict):
            raise ValueError("请求必须为对象")
        with self.lock:
            lang = data.get("language")
            if lang not in (None, "en", "zh"):
                raise ValueError("Unsupported language")
            # A different project can reuse this port, plan and revision. Older clients
            # omit the session ID. It is a freshness check, not an access credential.
            data = data.copy()
            session = data.pop("draft_session", self.draft_session)
            if op != "data" and session != self.draft_session:
                if op == "revision":
                    return {"workspace_changed": True}
                raise ValueError("工作台已更换，请刷新并核对当前计划")
            key = data.get("key", "main")
            if op == "walkthrough":
                return walkthrough.example(lang or "en")
            if op == "setup-preview":
                return self._setup(op, data)
            if not isinstance(key, str):
                raise ValueError("计划编号无效")
            if op in ("validate", "create", "schedule-report"):
                plan = data.get("plan")
                tasks = plan.get("tasks") if isinstance(plan, dict) else None
                if isinstance(tasks, list) and len(tasks) > 200:
                    raise ValueError("工作台每个计划最多容纳 200 项任务")
                if op == "validate":
                    # Both analyses validate the draft before constructing any schedule.
                    if data.get("capacity") is True:
                        report = capacity.analyze(plan)
                        return {
                            **report,
                            "waves": report["scenarios"][plan["max_parallel"] - 1]["waves"],
                        }
                    return planner.analyze(plan)
                planner.validate(plan)
                if op == "schedule-report":
                    return {"html": schedule_report.render(plan, lang or core.locale_for(plan))}
                if not self._local_storage(self.directory):
                    raise ValueError(
                        "Unsafe plan directory." if lang == "en" else "计划目录不安全"
                    )
                payload = json.dumps(plan, ensure_ascii=False, allow_nan=False, indent=2)
                raw = (payload + "\n").encode("utf-8")
                self.directory.mkdir(parents=True, exist_ok=True)
                key = secrets.token_hex(8)
                directory = self.directory
                if not directory.is_relative_to(self.workspace):
                    # An explicit directory may use an OS alias such as /var on macOS.
                    directory = directory.resolve(strict=True)
                storage.create_new(directory / f"{key}.json", raw)
            if op == "setup-create":
                plan = self._setup(op, data)
                s = state.initial(plan)
            else:
                plan, s, dest = self.current(key)
            if op == "revision":
                return {"revision": s["revision"], "fingerprint": s["plan_fingerprint"]}
            # Keep one canonical state and fingerprint across UI language changes.
            demo = key == "main" and self.plan_file in (core.DEFAULT, core.DEMO_EN)
            display = (
                core.read_plan(core.DEMO_EN)
                if demo and lang == "en" and self.plan_file == core.DEFAULT
                else plan
            )
            # Older single-task clients requested the latest brief without a snapshot.
            checked_brief = op == "brief" and ("revision" in data or "fingerprint" in data)
            if checked_brief or op in (
                "html-report",
                "action",
                "briefs",
                "verification-brief",
                "bundle",
                "review",
                "review-example",
                "preview-reviews",
                "record-reviews",
                "finding",
                "decide",
            ):
                if (
                    type(data.get("revision")) is not int
                    or data["revision"] != s["revision"]
                    or data.get("fingerprint") != s["plan_fingerprint"]
                ):
                    raise ValueError("该计划已更新，请刷新后检查最新状态")
                if op == "html-report":
                    return {"html": htmlreport.render(plan, s, lang, display=display)}
                if op == "briefs":
                    return {"briefs": bundle.preview(plan, s, language=lang, display=display)}
                if op == "verification-brief":
                    return {
                        "text": recheck.brief(
                            s, data.get("finding"), core.locale_for(plan, lang)
                        )
                    }
                if op == "bundle":
                    return bundle.build(plan, s, language=lang, display=display)
                if op in ("review", "review-example"):
                    details = data.pop("details", False)
                    if op == "review-example":
                        receipt = self._example_receipt(demo, lang, plan, s)
                    else:
                        receipt = self._review(data, plan, s, lang)
                    if details is True:
                        receipt["receipt_key"] = receipts.fingerprint(receipt)
                        receipt["references"] = {
                            row["id"]: receipts.references(
                                core.get_task(plan, row["id"]), row["answer"]
                            )
                            for row in receipt["results"]
                            if row["status"] == "ok"
                        }
                    return receipt
            if op == "brief":
                source = core.brief_source(plan, display)
                return {"text": core.task_prompt(source, s, data.get("task"), lang)}
            if op in ("preview-reviews", "record-reviews"):
                if dest is None and op == "record-reviews":
                    raise ValueError("状态文件无效")
                # Revalidate the original bytes against this snapshot. Neither the
                # displayed answer nor a client-provided result status is trusted.
                records = data.pop("records", None)
                expected_key = data.pop("receipt_key", None)
                decisions = data.pop("decisions", [])
                preview_key = data.pop("preview_key", None)
                if not isinstance(decisions, list):
                    raise ValueError("请为本次复核涉及的每个问题至多提交一个决定")
                if op == "preview-reviews" and data.pop("example", False) is True:
                    receipt = self._example_receipt(demo, lang, plan, s)
                else:
                    receipt = self._review(data, plan, s, lang)
                receipt_key = receipts.fingerprint(receipt)
                if expected_key is not None and expected_key != receipt_key:
                    raise ValueError(
                        "Receipt changed. Import it again."
                        if lang == "en"
                        else "回执已更改，请重新导入。"
                    )
                receipts.check_records(receipt, records)
                # A preview ID alone can be reused for a different claim after edits.
                # Bind the decision form to these exact drafts and prior evidence.
                if op == "preview-reviews" or decisions:
                    raw = json.dumps([key, s, receipt_key, records], sort_keys=True)
                    expected_preview = hashlib.sha256(raw.encode()).hexdigest()
                    if decisions and preview_key != expected_preview:
                        raise ValueError("复核内容已变化，请重新预览后再决定")
                if op == "preview-reviews":
                    proposed = state.propose_reviews(
                        plan, s, records, receipt_fingerprint=receipt_key, decisions=decisions
                    )
                    return {
                        "findings": findings.changes(s, proposed),
                        "preview_key": expected_preview,
                    }
                s = state.save_reviews(
                    dest, plan, s, records, receipt_fingerprint=receipt_key, decisions=decisions
                )
            elif op in findings.ACTIONS:
                if dest is None:
                    raise ValueError("状态文件无效")
                updated = findings.append(s, op, data.get("fields"))
                state.save(dest, plan, updated, s["revision"])
                s = updated
            elif op == "action":
                if dest is None:
                    raise ValueError("状态文件无效")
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
            elif op not in ("data", "create", "setup-create"):
                raise ValueError("操作无效")
            choices = {}
            for k, path in self.choices().items():
                if k == key:
                    choices[k] = display["title"]
                    continue
                try:
                    choices[k] = core.read_plan(path)["title"]
                except (OSError, ValueError):
                    continue
            dashboard = core.dashboard(plan, s, lang, display)
            if op == "record-reviews":
                dashboard["recorded"] = receipts.recorded_tasks(receipt, s, dashboard["batch"])
            return dict(
                key=key,
                version=__version__,
                draft_session=self.draft_session,
                review_example=demo and self.plan_file == core.DEFAULT,
                custom_target=key == "main" and self.setup_root is None,
                choices=choices,
                notes=self.notes,
                notes_en=self.notes_en,
                templates=self.templates_en if lang == "en" else self.templates,
                usage=usage.localize(self.usage, lang),
                pairs=self.pairs,
                demo=self.demo,
                setup=dict(
                    available=self._can_setup(key),
                    demo=demo,
                    folder=self.setup_root.name if self.setup_root else "",
                ),
                **dashboard,
            )

    @staticmethod
    def _review(data, plan, snapshot, lang):
        # Take bytes, never a client-supplied path. Parse the original JSON on the
        # server so duplicate keys and malformed UTF-8 cannot disappear in transit.
        raw = data.get("content")
        if data.keys() != {
            "key",
            "language",
            "revision",
            "fingerprint",
            "content",
        } or not isinstance(raw, str):
            raise ValueError(
                "Choose a JSON receipt." if lang == "en" else "请选择 JSON 格式的派发回执。"
            )
        try:
            return receipts.load_bytes(base64.b64decode(raw, validate=True), plan, snapshot)
        except ValueError as exc:
            if str(exc) == "Receipt plan fingerprint mismatch.":
                raise ValueError(
                    "This receipt belongs to a different plan. Open the original plan and try again."
                    if lang == "en"
                    else "回执与当前计划不匹配。请打开派发时使用的计划。"
                ) from exc
            raise ValueError(
                "Invalid receipt. Choose the original JSON saved by dispatch --save (up to 512 KiB)."
                if lang == "en"
                else "回执无效。请选择派发时通过 --save 保存的原始 JSON 文件，最大 512 KiB。"
            ) from exc


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        pass

    def respond(self, code, content, kind="application/json"):
        if not isinstance(content, bytes):
            content = json.dumps(content, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header(
            "Content-Type", kind if kind == "application/zip" else kind + "; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(content)))
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'none'",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        try:
            self.end_headers()
            self.wfile.write(content)
        except ConnectionError:
            # Closing a tab can cancel a response after the action already ran.
            self.close_connection = True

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
            if len(body) != size:
                return self.respond(400, {"error": "Incomplete request. 请求内容不完整。"})
        except ConnectionError:
            self.close_connection = True
            return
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
            en = isinstance(data, dict) and data.get("language") == "en"
            return self.respond(
                409,
                {
                    "error": "Cannot read or write the project. Check files and permissions."
                    if en
                    else "无法读写本地计划或状态文件，请检查权限和磁盘空间"
                },
            )
        if isinstance(result, bytes):
            return self.respond(200, result, "application/zip")
        self.respond(200, result)


def make_server(project, port=0):
    if not 0 <= port <= 65535:
        raise ValueError("端口范围为 0 到 65535")
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.project = project
    return server


def serve(args):
    project = Project(
        args.plan,
        args.state,
        logs=args.log,
        pairs=args.pairs,
        setup_root=getattr(args, "setup_root", None),
        workspace_root=getattr(args, "root", None),
    )
    with make_server(project, args.port) as server:
        url = f"http://127.0.0.1:{server.server_address[1]}/"
        print(f"Codex Flow · {url} · Ctrl+C to stop", flush=True)
        if args.open:
            webbrowser.open(url)
        server.serve_forever()
