"""Minimal async Groq client (OpenAI-compatible chat API) returning parsed JSON.

Free tier allows about 8,000 tokens per minute per model, so 429 responses are expected: they are
retried after the server's `retry-after` delay. The key never appears in error messages.
"""
from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Any, Self

import httpx

BASE_URL = "https://api.groq.com/openai"
MAX_WAIT_SECONDS = 60.0


class GroqError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class GroqClient:
    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        base_url: str = BASE_URL,
        timeout: float = 60.0,
        max_retries: int = 4,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ):
        if not api_key:
            raise ValueError("a Groq API key is required")
        self.model = model
        self._max_retries = max_retries
        self._sleep = sleep
        self._http = httpx.AsyncClient(
            base_url=base_url, headers={"Authorization": f"Bearer {api_key}"}, timeout=timeout, transport=transport
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def json_chat(self, system: str, user: str, *, model: str | None = None) -> dict[str, Any]:
        """Send a system and a user message, return the model's reply parsed as a JSON object."""
        model = model or self.model
        body: dict[str, Any] = {
            "model": model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if model.startswith("openai/gpt-oss"):
            body["reasoning_effort"] = "low"  # faster and uses fewer of the free-tier tokens
        last = "no attempt made"
        for attempt in range(self._max_retries + 1):
            wait = min(2.0**attempt, MAX_WAIT_SECONDS)
            try:
                response = await self._http.post("/v1/chat/completions", json=body)
            except httpx.HTTPError as exc:
                last = f"network error ({type(exc).__name__})"
            else:
                if response.status_code == 200:
                    parsed = _parse_reply(response)
                    if parsed is not None:
                        return parsed
                    last = "the model did not return a JSON object"
                elif response.status_code == 401:
                    raise GroqError("Groq rejected the API key (check GROQ_API_KEY)", status=401)
                elif response.status_code == 429 or response.status_code >= 500:
                    last = f"Groq returned HTTP {response.status_code}"
                    wait = min(_retry_after(response, wait), MAX_WAIT_SECONDS)
                else:
                    raise GroqError(f"Groq returned HTTP {response.status_code}", status=response.status_code)
            if attempt < self._max_retries:
                await self._sleep(wait)
        raise GroqError(f"Groq failed after {self._max_retries + 1} attempts: {last}")


def _retry_after(response: httpx.Response, default: float) -> float:
    try:
        return max(float(response.headers["retry-after"]), 0.0) + 0.5
    except (KeyError, ValueError):
        return default


def _parse_reply(response: httpx.Response) -> dict[str, Any] | None:
    try:
        content = response.json()["choices"][0]["message"]["content"]
        value = json.loads(content)
    except (KeyError, IndexError, TypeError, ValueError):
        return None
    return value if isinstance(value, dict) else None
