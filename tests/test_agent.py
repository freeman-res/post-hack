import httpx
import pytest
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.agent.api import get_provider
from app.agent.provider import OpenAICompatibleProvider, ProviderError
from app.core.config import settings
from app.main import app


PERIOD = {"question": "Сколько отделений доступно?", "date_from": "2026-10-01",
          "date_to": "2026-10-31"}


def test_context_is_authenticated_scoped_and_model_free(api, monkeypatch):
    monkeypatch.setattr(settings, "AI_BASE_URL", None)
    monkeypatch.setattr(settings, "AI_MODEL", None)
    own = api("head", "POST", "/agent/context", json=PERIOD)
    assert own.status_code == 200, own.text
    assert own.json()["overview"]["branch_count"] == 1
    assert own.json()["source_counts"]["consumption"] == 0
    assert api("head", "POST", "/agent/context",
               json={**PERIOD, "branch_id": 2}).status_code == 403
    assert api("head", "GET", "/analytics/overview", params={
        "date_from": PERIOD["date_from"], "date_to": PERIOD["date_to"],
        "branch_id": 2,
    }).status_code == 403
    assert api("head", "POST", "/agent/ask", json=PERIOD).status_code == 503
    assert api("head", "GET", "/agent/status").json() == {
        "configured": False, "model": None,
    }


def test_model_receives_only_allowed_facts(api):
    class FakeProvider:
        model = "demo-model"

        def answer(self, question, context):
            assert question == PERIOD["question"]
            assert context["overview"]["branch_count"] == 1
            assert context["filters"]["branch_id"] == 1
            assert "sql" not in context
            return "Доступно одно отделение."

    app.dependency_overrides[get_provider] = lambda: FakeProvider()
    try:
        response = api("head", "POST", "/agent/ask",
                       json={**PERIOD, "branch_id": 1})
        assert response.status_code == 200, response.text
        assert response.json()["answer"] == "Доступно одно отделение."
        assert response.json()["model"] == "demo-model"
    finally:
        app.dependency_overrides.pop(get_provider, None)


def test_agent_rejects_unbounded_period(api):
    response = api("admin", "POST", "/agent/context",
                   json={**PERIOD, "date_to": "2028-10-31"})
    assert response.status_code == 422


def test_http_provider_contract_and_safe_errors():
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "  Проверить показания.  "}}]
        })

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        provider = OpenAICompatibleProvider("http://localhost:11434/v1", "qwen",
                                            client=client)
        assert provider.answer("Почему рост?", {"overview": {"branch_count": 1}}) == (
            "Проверить показания."
        )
    assert requests[0].url.path == "/v1/chat/completions"
    assert requests[0].method == "POST"
    payload = requests[0].read().decode("utf-8")
    assert json.loads(payload)["max_tokens"] == 400
    assert json.loads(payload)["messages"][-1]["content"].endswith("Почему рост?")

    with httpx.Client(transport=httpx.MockTransport(
            lambda request: httpx.Response(500, text="private-provider-error"))) as client:
        provider = OpenAICompatibleProvider("http://localhost:11434/v1", "qwen",
                                            api_key="secret", client=client)
        with pytest.raises(ProviderError) as caught:
            provider.answer("test", {})
    assert "private-provider-error" not in str(caught.value)
    assert "secret" not in str(caught.value)


def test_local_model_bypasses_environment_socks_proxy(monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            assert self.path == "/v1/chat/completions"
            response = json.dumps({"choices": [{"message": {"content": "OK"}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    for name in ("ALL_PROXY", "HTTP_PROXY", "HTTPS_PROXY"):
        monkeypatch.setenv(name, "socks5://127.0.0.1:9")
    monkeypatch.setenv("NO_PROXY", "")
    try:
        provider = OpenAICompatibleProvider(
            f"http://127.0.0.1:{server.server_port}/v1", "llama3.1:8b"
        )
        assert provider.answer("How many branches?", {"branch_count": 1}) == "OK"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
