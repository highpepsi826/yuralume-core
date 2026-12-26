"""Unit tests for I-54 (Track A): cross-provider sampling guards, SSE resilience, and Studio continuation."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from kokoro_link.contracts.llm import SamplingOverrides
from kokoro_link.infrastructure.llm.anthropic import AnthropicChatModel
from kokoro_link.infrastructure.llm.openai_compatible import (
    OpenAICompatibleChatModel,
    OpenAICompatibleStreamError,
    _iter_openai_stream,
    _parse_sse_error,
)
from kokoro_link.infrastructure.prompt.studio_sampling import (
    generate_with_studio_sampling,
    has_unclosed_code_fence,
    stitch_continuation,
)


def _sse_response(lines: list[str], *, status_code: int = 200) -> httpx.Response:
    body = ("\n".join(lines) + "\n").encode("utf-8")
    req = httpx.Request("POST", "https://example.invalid/v1/chat/completions")
    return httpx.Response(status_code=status_code, content=body, request=req)


def test_anthropic_single_sampler_and_clamp():
    model = AnthropicChatModel(
        api_key="test-key",
        model="claude-sonnet-4-5",
    ).with_sampling_overrides(SamplingOverrides(temperature=1.4, top_p=0.9))
    payload = model._build_payload("hi")
    assert payload["temperature"] == 1.0
    assert "top_p" not in payload

    top_p_only = AnthropicChatModel(
        api_key="test-key",
        model="claude-sonnet-4-5",
    ).with_sampling_overrides(SamplingOverrides(top_p=0.85))
    payload_tp = top_p_only._build_payload("hi")
    assert "temperature" not in payload_tp
    assert payload_tp["top_p"] == 0.85

    thinking = AnthropicChatModel(
        api_key="test-key",
        model="claude-sonnet-4-5",
        thinking_budget_tokens=1024,
    ).with_sampling_overrides(SamplingOverrides(temperature=0.7, top_p=0.9))
    payload_th = thinking._build_payload("hi")
    assert "temperature" not in payload_th
    assert "top_p" not in payload_th
    assert payload_th["thinking"]["type"] == "enabled"


@pytest.mark.asyncio
async def test_anthropic_400_sampling_fallback_memoized():
    model = AnthropicChatModel(
        api_key="test-key",
        model="claude-opus-4-7",
    ).with_sampling_overrides(SamplingOverrides(temperature=0.7))

    calls: list[dict] = []

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, url, *, json, headers):
            calls.append(dict(json))
            req = httpx.Request("POST", url)
            if "temperature" in json:
                return httpx.Response(
                    400,
                    json={"error": {"type": "invalid_request_error", "message": "temperature is deprecated"}},
                    request=req,
                )
            return httpx.Response(
                200,
                json={"content": [{"type": "text", "text": "ok"}], "stop_reason": "end_turn"},
                request=req,
            )

    with patch("kokoro_link.infrastructure.llm.anthropic.httpx.AsyncClient", _FakeClient):
        text, stop_reason = await model.generate_with_finish("hello")
        assert text == "ok"
        assert stop_reason == "end_turn"
        assert len(calls) == 2
        assert "temperature" in calls[0]
        assert "temperature" not in calls[1]

        # Next call skips temperature immediately due to per-model memo
        text2 = await model.generate("hello again")
        assert text2 == "ok"
        assert len(calls) == 3
        assert "temperature" not in calls[2]


@pytest.mark.asyncio
async def test_openai_sse_error_null_ignored_and_real_error_raised():
    assert _parse_sse_error({"error": None}) is None
    err = _parse_sse_error({"error": {"code": "overloaded", "message": "busy", "retry_after_seconds": 1}})
    assert err is not None
    assert err.retryable is True
    assert err.retry_after_seconds == 1.0

    ok_resp = _sse_response([
        "data: " + json.dumps({"error": None, "choices": [{"delta": {"content": "你好"}}]}),
        "data: " + json.dumps({"choices": [{"delta": {"content": "世界"}, "finish_reason": "stop"}]}),
        "data: [DONE]",
    ])
    sink: list[str | None] = []
    chunks = [c async for c in _iter_openai_stream(ok_resp, finish_sink=sink)]
    assert "".join(chunks) == "你好世界"
    assert sink == ["stop"]

    bad_resp = _sse_response([
        "data: " + json.dumps({"error": {"code": "capacity_saturated", "message": "try later"}}),
    ])
    with pytest.raises(OpenAICompatibleStreamError) as exc_info:
        _ = [c async for c in _iter_openai_stream(bad_resp)]
    assert exc_info.value.retryable is True


@pytest.mark.asyncio
async def test_openai_pre_first_token_retry_once_and_no_retry_after_token():
    model = OpenAICompatibleChatModel(
        provider_id="test",
        base_url="https://example.invalid/v1",
        api_key="k",
        model="gpt-4o-mini",
    )

    attempts = {"count": 0}

    class _FakeStreamCtx:
        def __init__(self, resp: httpx.Response):
            self._resp = resp

        async def __aenter__(self):
            return self._resp

        async def __aexit__(self, *args):
            return None

    class _FakeClientPre:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        def stream(self, method, url, *, json, headers):
            attempts["count"] += 1
            if attempts["count"] == 1:
                return _FakeStreamCtx(_sse_response([], status_code=503))
            return _FakeStreamCtx(_sse_response([
                'data: {"choices":[{"delta":{"content":"recovered"},"finish_reason":"stop"}]}',
                "data: [DONE]",
            ]))

    with (
        patch("kokoro_link.infrastructure.llm.openai_compatible.httpx.AsyncClient", _FakeClientPre),
        patch("kokoro_link.infrastructure.llm.openai_compatible.asyncio.sleep", new=AsyncMock()),
    ):
        out = [c async for c in model.generate_stream("hi")]
    assert "".join(out) == "recovered"
    assert attempts["count"] == 2

    # Post-first-token error must NOT retry
    post_attempts = {"count": 0}

    class _FakeClientPost:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        def stream(self, method, url, *, json, headers):
            post_attempts["count"] += 1
            return _FakeStreamCtx(_sse_response([
                'data: {"choices":[{"delta":{"content":"partial"}}]}',
                'data: {"error":{"code":"overloaded","message":"boom"}}',
            ]))

    with (
        patch("kokoro_link.infrastructure.llm.openai_compatible.httpx.AsyncClient", _FakeClientPost),
        patch("kokoro_link.infrastructure.llm.openai_compatible.asyncio.sleep", new=AsyncMock()),
    ):
        received: list[str] = []
        with pytest.raises(OpenAICompatibleStreamError):
            async for c in model.generate_stream("hi"):
                received.append(c)
    assert received == ["partial"]
    assert post_attempts["count"] == 1


def test_code_fence_and_stitch_helpers():
    assert has_unclosed_code_fence("```python\nprint(1)\n") is True
    assert has_unclosed_code_fence("```python\nprint(1)\n```\n") is False
    assert stitch_continuation("她推開門走進房間，", "走進房間，燈光很暗。") == "她推開門走進房間，燈光很暗。"
    assert stitch_continuation("她推開門，", "窗外正下著雨。") == "她推開門，窗外正下著雨。"


@pytest.mark.asyncio
async def test_studio_auto_continue_cloud_vs_single_slot():
    class _FakeCloudModel:
        provider_id = "cloud"
        is_single_slot = False

        def __init__(self):
            self.calls: list[str] = []

        async def generate_with_finish(self, prompt: str, *, model=None):
            self.calls.append(prompt)
            if len(self.calls) == 1:
                return "第一段故事寫到一半，她抬頭看見", "length"
            return "她抬頭看見門口的影子。", "stop"

        async def generate(self, prompt: str, *, model=None):
            text, _ = await self.generate_with_finish(prompt, model=model)
            return text

    class _FakeResolver:
        def __init__(self, m):
            self._m = m

        async def resolve(self, **kwargs):
            return self._m, "test-model"

        async def generate(self, prompt: str, **kwargs):
            return await self._m.generate(prompt)

    cloud_model = _FakeCloudModel()
    result = await generate_with_studio_sampling(
        _FakeResolver(cloud_model),
        "寫一段故事",
        auto_continue_on_truncation=True,
    )
    assert len(cloud_model.calls) == 2
    assert result == "第一段故事寫到一半，她抬頭看見門口的影子。"

    class _FakeLocalModel(_FakeCloudModel):
        provider_id = "local"
        is_single_slot = True

    local_model = _FakeLocalModel()
    local_result = await generate_with_studio_sampling(
        _FakeResolver(local_model),
        "寫一段故事",
        auto_continue_on_truncation=True,
    )
    assert len(local_model.calls) == 1
    assert local_result == "第一段故事寫到一半，她抬頭看見"
