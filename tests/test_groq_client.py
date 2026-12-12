import json

import httpx
import pytest

from rivalbite.llm.groq import GroqClient, GroqError

KEY = "gsk_secret_key_123"


def reply(content, status=200, headers=None):
    body = {"choices": [{"message": {"content": content if isinstance(content, str) else json.dumps(content)}}]}
    return httpx.Response(status, json=body if status == 200 else {"error": "x"}, headers=headers or {})


def make(handler, **kw):
    waits: list[float] = []

    async def sleep(seconds):
        waits.append(seconds)

    client = GroqClient(KEY, "openai/gpt-oss-120b", transport=httpx.MockTransport(handler), sleep=sleep, **kw)
    return client, waits


async def test_sends_json_mode_request_and_returns_parsed_object():
    seen = {}

    def handler(request):
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        seen["path"] = request.url.path
        return reply({"themes": []})

    client, _ = make(handler)
    assert await client.json_chat("sys", "user") == {"themes": []}
    assert seen["path"] == "/openai/v1/chat/completions"
    assert seen["auth"] == f"Bearer {KEY}"
    body = seen["body"]
    assert body["model"] == "openai/gpt-oss-120b" and body["temperature"] == 0
    assert body["response_format"] == {"type": "json_object"}
    assert [m["role"] for m in body["messages"]] == ["system", "user"]
    assert body["reasoning_effort"] == "low"


async def test_model_can_be_overridden_per_call_and_reasoning_only_for_gpt_oss():
    bodies = []

    def handler(request):
        bodies.append(json.loads(request.content))
        return reply({})

    client, _ = make(handler)
    await client.json_chat("s", "u", model="qwen/qwen3.8-27b")
    assert bodies[0]["model"] == "qwen/qwen3.8-27b" and "reasoning_effort" not in bodies[0]


async def test_rate_limit_waits_for_retry_after_then_succeeds():
    calls = []

    def handler(request):
        calls.append(1)
        return reply("", 429, {"retry-after": "7"}) if len(calls) < 3 else reply({"ok": True})

    client, waits = make(handler)
    assert await client.json_chat("s", "u") == {"ok": True}
    assert len(calls) == 3 and waits == [7.5, 7.5]


async def test_retry_wait_is_capped():
    calls = []

    def handler(request):
        calls.append(1)
        return reply("", 429, {"retry-after": "9999"}) if len(calls) < 2 else reply({"ok": 1})

    client, waits = make(handler)
    await client.json_chat("s", "u")
    assert waits == [60.0]


async def test_server_errors_and_bad_json_are_retried_then_give_up():
    client, waits = make(lambda r: reply("not json"), max_retries=2)
    with pytest.raises(GroqError) as err:
        await client.json_chat("s", "u")
    assert "3 attempts" in str(err.value) and len(waits) == 2

    client, _ = make(lambda r: reply("", 503), max_retries=1)
    with pytest.raises(GroqError):
        await client.json_chat("s", "u")


async def test_non_object_json_is_rejected():
    client, _ = make(lambda r: reply("[1, 2, 3]"), max_retries=0)
    with pytest.raises(GroqError):
        await client.json_chat("s", "u")


async def test_bad_key_is_not_retried_and_never_leaks():
    calls = []

    def handler(request):
        calls.append(1)
        return reply("", 401)

    client, _ = make(handler)
    with pytest.raises(GroqError) as err:
        await client.json_chat("s", "u")
    assert err.value.status == 401 and len(calls) == 1 and KEY not in str(err.value)


async def test_network_failure_is_retried():
    calls = []

    def handler(request):
        calls.append(1)
        if len(calls) == 1:
            raise httpx.ConnectTimeout("timeout")
        return reply({"ok": True})

    client, _ = make(handler)
    assert await client.json_chat("s", "u") == {"ok": True}


def test_key_is_required():
    with pytest.raises(ValueError):
        GroqClient("", "m")
