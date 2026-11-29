"""Optional OpenAI-compatible chat endpoint (local or approved remote model)."""

import json

import httpx

from app.core.config import settings


class ProviderError(Exception):
    pass


SYSTEM_PROMPT = (
    "Ты помощник по энергоэффективности отделений почтовой связи. "
    "Отвечай на русском языке только по предоставленным синтетическим данным. "
    "Указывай период и единицы измерения. Не выдумывай показания, причины или экономию: "
    "отделяй наблюдение от гипотезы, называй экономию оценкой. "
    "Если данных не хватает или список усечён, прямо скажи об этом. "
    "Никаких действий в БД и произвольных SQL-запросов."
)


class OpenAICompatibleProvider:
    def __init__(self, base_url: str, model: str, api_key: str | None = None,
                 timeout_seconds: float = 30, client: httpx.Client | None = None):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.client = client

    def answer(self, question: str, context: dict) -> str:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {
            "model": self.model,
            "temperature": 0.1,
            "stream": False,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": (
                    "Вопрос: " + question + "\nДанные (JSON): "
                    + json.dumps(context, ensure_ascii=False)
                )},
            ],
        }
        client = self.client or httpx.Client()
        try:
            response = client.post(
                f"{self.base_url}/chat/completions", headers=headers,
                json=payload, timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            answer = response.json()["choices"][0]["message"]["content"]
            if not isinstance(answer, str) or not answer.strip():
                raise ProviderError("Model returned an empty answer")
            return answer.strip()
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
            # Do not include response bodies or request headers in the API error.
            raise ProviderError("Model endpoint failed or returned an invalid response") from exc
        finally:
            if self.client is None:
                client.close()


def configured() -> bool:
    return bool(settings.AI_BASE_URL and settings.AI_MODEL)


def create_provider() -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        settings.AI_BASE_URL, settings.AI_MODEL,
        settings.AI_API_KEY, settings.AI_TIMEOUT_SECONDS,
    )
