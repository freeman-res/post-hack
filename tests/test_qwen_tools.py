"""The Windows preflight script must speak to Ollama and our JWT API."""

import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "verify_qwen.py"


def test_qwen_preflight_full_chain(monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("verify_qwen", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    calls = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def reply(self, payload):
            encoded = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def do_GET(self):
            calls.append(self.path)
            if self.path == "/api/tags":
                return self.reply({"models": [{"name": "qwen2.5:7b"}]})
            assert self.headers["Authorization"] == "Bearer test-token"
            assert self.path == "/api/agent/status"
            self.reply({"configured": True, "model": "qwen2.5:7b"})

        def do_POST(self):
            calls.append(self.path)
            body = self.rfile.read(int(self.headers["Content-Length"]))
            if self.path == "/v1/chat/completions":
                assert json.loads(body)["model"] == "qwen2.5:7b"
                return self.reply({"choices": [{"message": {"content": "готово"}}]})
            if self.path == "/api/auth/login":
                assert b"password=test-password" in body
                return self.reply({"access_token": "test-token"})
            assert self.headers["Authorization"] == "Bearer test-token"
            assert json.loads(body)["date_from"] == "2026-10-01"
            if self.path == "/api/agent/context":
                return self.reply({"overview": {"branch_count": 1}})
            if self.path == "/api/agent/ask":
                return self.reply({"answer": "Одно отделение", "model": "qwen2.5:7b"})
            raise AssertionError(self.path)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(module.getpass, "getpass", lambda _: "test-password")
    try:
        host = f"http://127.0.0.1:{server.server_port}"
        assert module.main(["--base-url", host + "/v1", "--backend-url", host,
                            "--email", "demo1000@post.ru"]) == 0
        assert "Agent answer: OK" in capsys.readouterr().out
        assert calls == ["/api/tags", "/v1/chat/completions", "/api/auth/login",
                         "/api/agent/status", "/api/agent/context", "/api/agent/ask"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
