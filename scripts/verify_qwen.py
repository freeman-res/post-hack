"""Check existing Ollama Qwen and the project's authenticated agent API.

Run from the project root with backend/.venv/Scripts/python.exe. No extra
packages are required; the script only uses the Python standard library.
"""

import argparse
import getpass
import json
import sys
from datetime import date
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def request_json(url, *, data=None, token=None, timeout=120, form=False):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is None:
        request = Request(url, headers=headers)
    else:
        if form:
            body = urlencode(data).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(url, data=body, headers=headers, method="POST")
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} from {url}") from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"Cannot reach {url}: {exc.reason if isinstance(exc, URLError) else exc}") from exc
    except (ValueError, UnicodeError) as exc:
        raise RuntimeError(f"Invalid JSON from {url}") from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:11434/v1",
                        help="Ollama OpenAI-compatible base URL, ending in /v1")
    parser.add_argument("--model", help="Exact model name from ollama list")
    parser.add_argument("--backend-url", help="Optional running FastAPI URL, e.g. http://127.0.0.1:8000")
    parser.add_argument("--email", help="Demo user email for optional backend check; password is prompted")
    parser.add_argument("--date-from", default="2026-10-01")
    parser.add_argument("--date-to", default="2026-11-30")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args(argv)

    base = args.base_url.rstrip("/")
    if not base.endswith("/v1"):
        parser.error("--base-url must end in /v1")
    if bool(args.backend_url) != bool(args.email):
        parser.error("--backend-url and --email must be supplied together")
    try:
        start, end = date.fromisoformat(args.date_from), date.fromisoformat(args.date_to)
    except ValueError:
        parser.error("Dates must be YYYY-MM-DD")
    if end < start or (end - start).days > 366:
        parser.error("Select a nonempty period of at most 366 days")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")

    ollama = base[:-3]
    models = request_json(ollama + "/api/tags", timeout=args.timeout).get("models", [])
    names = [item["name"] for item in models if isinstance(item, dict) and item.get("name")]
    if not names:
        raise RuntimeError("Ollama is reachable but has no installed models")
    print("Available models: " + ", ".join(names))
    model = args.model
    if model is None:
        qwen = [name for name in names if "qwen" in name.lower()]
        if len(qwen) != 1:
            raise RuntimeError("Pass --model with the exact name shown above (zero or multiple Qwen models)")
        model = qwen[0]
    if model not in names:
        raise RuntimeError(f"Model {model!r} is not installed in this Ollama instance")

    response = request_json(base + "/chat/completions", data={
        "model": model, "stream": False,
        "messages": [{"role": "user", "content": "Ответь одним словом: готово"}],
    }, timeout=args.timeout)
    try:
        reply = response["choices"][0]["message"]["content"]
        if not isinstance(reply, str) or not reply.strip():
            raise ValueError("empty model reply")
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError("Model returned no answer in OpenAI chat completions format") from exc
    print("Ollama chat: OK (" + reply.strip()[:120] + ")")
    print("Set AI_BASE_URL=" + base + " and AI_MODEL=" + model + " in .env")

    if args.backend_url:
        backend = args.backend_url.rstrip("/")
        password = getpass.getpass("Demo user password: ")
        auth = request_json(backend + "/api/auth/login", data={
            "username": args.email, "password": password,
        }, timeout=args.timeout, form=True)
        token = auth.get("access_token")
        if not token:
            raise RuntimeError("Login returned no access_token")
        status = request_json(backend + "/api/agent/status", token=token, timeout=args.timeout)
        if not status.get("configured") or status.get("model") != model:
            raise RuntimeError(f"Backend model settings do not match Ollama: {status}")
        print("Backend login and agent status: OK")
        query = {"question": "Сколько отделений доступно и что можно улучшить?",
                 "date_from": args.date_from, "date_to": args.date_to}
        context = request_json(backend + "/api/agent/context", data=query,
                               token=token, timeout=args.timeout)
        if "overview" not in context:
            raise RuntimeError("Agent context has no overview")
        print("Authenticated analytics context: OK")
        answer = request_json(backend + "/api/agent/ask", data=query,
                              token=token, timeout=args.timeout)
        if not answer.get("answer") or answer.get("model") != model:
            raise RuntimeError("Agent returned an empty answer or a wrong model")
        print("Agent answer: OK (" + answer["answer"][:300] + ")")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as exc:
        print("CHECK FAILED: " + str(exc), file=sys.stderr)
        sys.exit(1)
