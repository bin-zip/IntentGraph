"""Local Python application. Run: python app/server.py --demo"""

import argparse
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from app.backends import FixtureBackend, ModuleBackend
from app.acemap import AcemapBackend
from app.workflow import METHODS, StateError, Workflow
from app.translation import LocalTranslator
from intentgraph.retrieval import PROFILES
from intentgraph.clarification import DEFAULT as DEFAULT_CLARIFIER

ASSETS = {"/": ("index.html", "text/html; charset=utf-8"),
          "/style.css": ("style.css", "text/css; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8")}


def source_version():
    digest = sha256()
    for folder in (ROOT / "app", ROOT / "src" / "intentgraph"):
        for path in sorted(folder.rglob("*")):
            if path.suffix in (".py", ".js", ".css", ".html"):
                digest.update(path.relative_to(ROOT).as_posix().encode())
                digest.update(path.read_bytes())
    return "source-sha256:" + digest.hexdigest()


def make_server(workflow, address=("127.0.0.1", 8765)):
    class Handler(BaseHTTPRequestHandler):
        server_version = "IntentGraphLocal/0.1"

        def log_message(self, format, *args):
            # Avoid logging user queries or response bodies to the console.
            pass

        def _send(self, status, payload, content_type="application/json; charset=utf-8", filename=None):
            data = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

        def _host_ok(self):
            port = self.server.server_address[1]
            host = self.headers.get("Host", "")
            accepted = {f"localhost:{port}", f"127.0.0.1:{port}"}
            return host in accepted

        def do_GET(self):
            if not self._host_ok():
                return self._send(403, {"error": "请通过本机 localhost 地址访问。"})
            path = urlsplit(self.path).path
            try:
                if path in ASSETS:
                    file, mime = ASSETS[path]
                    return self._send(200, (ROOT / "app" / "static" / file).read_bytes(), mime)
                if path == "/api/config":
                    backend = workflow.backend
                    return self._send(200, {"mode": backend.mode, "label": backend.label,
                        "dataset_version": backend.dataset_version, "examples": backend.examples,
                        "retrieval_profile": workflow.retrieval_profile,
                        "sources": [{"id": item.mode, "label": item.label, "examples": item.examples}
                                    for item in workflow.backends.values()],
                        "translation_ready": bool(workflow.translator and workflow.translator.ready),
                        "methods": list(METHODS), "evaluation_export": bool(backend.pools_sha256),
                        "clarifier_profile": DEFAULT_CLARIFIER.profile})
                if path == "/api/health":
                    return self._send(200, {"status": "ok", "mode": workflow.backend.mode})
                if path.startswith("/api/log/"):
                    run = workflow.get(path.removeprefix("/api/log/"))
                    return self._send(200, run, filename="intentgraph-" + run["run_id"] + ".json")
                if path.startswith("/api/insight/"):
                    return self._send(200, workflow.insight(path.removeprefix("/api/insight/")))
                if path.startswith("/api/evaluation/"):
                    run_id = path.removeprefix("/api/evaluation/")
                    result = workflow.export_evaluation(run_id)
                    return self._send(200, result, filename="intentgraph-evaluation-" + run_id + ".json")
                return self._send(404, {"error": "页面不存在。"})
            except StateError as error:
                self._send(409, {"error": str(error)})
            except OSError:
                self._send(500, {"error": "读取文件失败，请检查应用文件及访问权限。"})

        def do_POST(self):
            if not self._host_ok():
                return self._send(403, {"error": "不接受外部主机请求。"})
            origin = self.headers.get("Origin")
            if origin and origin != "http://" + self.headers.get("Host"):
                return self._send(403, {"error": "请求来源与本机页面不一致。"})
            if self.headers.get_content_type() != "application/json":
                return self._send(415, {"error": "请求必须为 JSON。"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 16384:
                    return self._send(413, {"error": "请求为空或过大。"})
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValueError("请求必须是 JSON 对象。")
                path = urlsplit(self.path).path
                if path == "/api/search":
                    if set(body) - {"text", "method", "previous_run_id", "source"}:
                        raise ValueError("请求包含未约定字段。")
                    previous = body.get("previous_run_id")
                    if previous is not None and not isinstance(previous, str):
                        raise ValueError("previous_run_id 必须是字符串。")
                    result = workflow.begin(body.get("text"), body.get("method", "selective"), previous, source=body.get("source"))
                elif path == "/api/choice":
                    if set(body) - {"run_id", "action", "option_id"} or not isinstance(body.get("run_id"), str):
                        raise ValueError("无效的交互请求。")
                    result = workflow.choose(body["run_id"], body.get("action"), body.get("option_id"))
                else:
                    return self._send(404, {"error": "接口不存在。"})
                return self._send(200, result)
            except StateError as error:
                self._send(409, {"error": str(error)})
            except (ValueError, UnicodeDecodeError) as error:
                self._send(400, {"error": str(error)})
            except OSError:
                self._send(500, {"error": "运行记录保存失败，请检查日志目录权限后重试。"})

    return ThreadingHTTPServer(address, Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=False)
    source.add_argument("--demo", action="store_true", help="explicit synthetic interface samples")
    source.add_argument("--papers", type=Path, help="A's normalized papers.jsonl; requires agreed A/B implementation")
    source.add_argument("--pool", type=Path, help="A's frozen pool directory; requires B implementation")
    parser.add_argument("--acemap", action="store_true", help="enable online Acemap search, optionally alongside --papers")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--profile", choices=PROFILES, help="BM25 profile for --papers only")
    parser.add_argument("--logs", type=Path, default=ROOT / "results" / "c_runs")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or not 1 <= args.limit <= 100:
        parser.error("port must be 1–65535 and limit must be 1–100")
    if not (args.demo or args.papers or args.pool or args.acemap):
        parser.error("choose --demo, --papers, --pool, or --acemap")
    if args.acemap and (args.demo or args.pool):
        parser.error("--acemap may be used alone or with --papers")
    if args.profile and not args.papers:
        parser.error("--profile requires --papers")
    try:
        online = AcemapBackend(args.limit) if args.acemap else None
        backend = (FixtureBackend(ROOT / "examples" / "flow.json") if args.demo else
                   ModuleBackend(papers=args.papers, pool=args.pool, limit=args.limit, profile=args.profile)
                   if args.papers or args.pool else online)
        translator = LocalTranslator()
        workflow = Workflow(backend, args.logs, code_version=source_version(), translator=translator,
                            online_backend=online)
        server = make_server(workflow, ("127.0.0.1", args.port))
        if translator.ready:
            threading.Thread(target=translator.warm_up, daemon=True).start()
    except (OSError, ValueError, KeyError, ImportError) as error:
        parser.exit(1, f"启动失败：{error}\n")
    print(f"IntentGraph: http://127.0.0.1:{args.port}", flush=True)
    print(backend.label, flush=True)
    print(f"运行记录：{args.logs.resolve()}\n按 Ctrl+C 停止。", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
