"""Unit tests for I-07 primary/secondary API failover, TTFT timeout, breaker, and SFW image backup."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kokoro_link.api.dependencies import get_container, require_admin
from kokoro_link.api.routes.failover_policy import router as failover_router
from kokoro_link.application.services.active_image_provider import (
    PreferenceBackedActiveImageProvider,
)
from kokoro_link.application.services.active_llm_provider import (
    PreferenceBackedActiveLLMProvider,
)
from kokoro_link.application.services.failover_policy_store import (
    IMAGE_POLICY_KEY,
    LLM_POLICY_KEY,
    FailoverTargetSpec,
    ImageFailoverPolicy,
    LlmFailoverPolicy,
)
from kokoro_link.contracts.image_provider import (
    ImageGenerationError,
    ImageTimeoutError,
)
from kokoro_link.domain.value_objects.content_flow import CONTENT_TOLERANCE_COMMUNITY
from kokoro_link.infrastructure.image.failover_provider import (
    FailoverImageProvider,
    ImageFailoverCandidate,
)
from kokoro_link.infrastructure.llm.circuit_breaker import ProviderCircuitBreaker
from kokoro_link.infrastructure.llm.failover_model import (
    FailoverCandidate,
    FailoverChatModel,
)


class _FakeKV:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def set(self, key: str, value: str) -> None:
        self.data[key] = value


class _FakePrefs:
    def __init__(self, data=None) -> None:
        self.data = data or {}

    async def get(self, key: str):
        return self.data.get(key)

    async def get_for_user(self, key: str, user_id: str):
        return self.data.get(key)


class _FakeModel:
    def __init__(
        self,
        provider_id: str,
        *,
        chunks: list[str] | None = None,
        delay_first: float = 0.0,
        fail_exc: Exception | None = None,
        fail_after_first: Exception | None = None,
        supports_vision: bool = True,
        is_single_slot: bool = False,
    ) -> None:
        self.provider_id = provider_id
        self.supports_vision = supports_vision
        self.is_single_slot = is_single_slot
        self.chunks = chunks or ["ok"]
        self.delay_first = delay_first
        self.fail_exc = fail_exc
        self.fail_after_first = fail_after_first
        self.seen_models: list[str | None] = []
        self.closed = False

    async def generate(self, prompt: str, **kwargs) -> str:
        self.seen_models.append(kwargs.get("model"))
        if self.fail_exc:
            raise self.fail_exc
        return "".join(self.chunks)

    async def generate_stream(self, prompt: str, **kwargs):
        self.seen_models.append(kwargs.get("model"))
        try:
            if self.delay_first:
                await asyncio.sleep(self.delay_first)
            if self.fail_exc:
                raise self.fail_exc
            for i, ch in enumerate(self.chunks):
                yield ch
                if i == 0 and self.fail_after_first:
                    raise self.fail_after_first
        finally:
            self.closed = True

    async def list_models(self) -> list[str]:
        return ["m1"]


@pytest.mark.asyncio
async def test_ttft_timeout_fails_over_before_first_token_and_closes_primary():
    primary = _FakeModel("p1", delay_first=0.5, chunks=["slow"])
    backup = _FakeModel("p2", chunks=["hello", " world"])
    breaker = ProviderCircuitBreaker()
    wrapper = FailoverChatModel(
        candidates=[
            FailoverCandidate("p1", primary, model_id="claude-x", is_primary=True),
            FailoverCandidate("p2", backup, model_id="gpt-y", is_primary=False),
        ],
        circuit_breaker=breaker,
        first_token_timeout_seconds=0.08,
    )
    wrapper._ttft_cloud = 0.08

    out = [c async for c in wrapper.generate_stream("hi", model="claude-x")]
    assert "".join(out) == "hello world"
    assert primary.closed is True
    # Fallback strictly receives its own model_id, never primary's!
    assert backup.seen_models == ["gpt-y"]


@pytest.mark.asyncio
async def test_no_failover_after_first_token_emitted():
    primary = _FakeModel(
        "p1",
        chunks=["partial", "rest"],
        fail_after_first=httpx.ReadTimeout("mid-stream drop"),
    )
    backup = _FakeModel("p2", chunks=["SHOULD_NOT_RUN"])
    breaker = ProviderCircuitBreaker()
    wrapper = FailoverChatModel(
        candidates=[
            FailoverCandidate("p1", primary, model_id="m1", is_primary=True),
            FailoverCandidate("p2", backup, model_id="m2", is_primary=False),
        ],
        circuit_breaker=breaker,
    )

    received: list[str] = []
    with pytest.raises(httpx.ReadTimeout):
        async for ch in wrapper.generate_stream("hi"):
            received.append(ch)
    assert received == ["partial"]
    assert backup.seen_models == []


@pytest.mark.asyncio
async def test_circuit_breaker_cooldown_half_open_and_all_open_fail_open():
    t = 100.0
    breaker = ProviderCircuitBreaker(clock=lambda: t)
    k = breaker.key("llm", "p1", "m1")
    assert breaker.is_open(k) is False
    assert breaker.record_failure(k, threshold=2, cooldown_seconds=60.0, reason="timeout") is False
    assert breaker.record_failure(k, threshold=2, cooldown_seconds=60.0, reason="timeout") is True
    assert breaker.is_open(k) is True
    t += 61.0
    assert breaker.is_open(k) is False  # half-open probe
    breaker.record_success(k)
    snap = breaker.snapshot()
    assert snap[0]["status"] == "closed"
    assert snap[0]["consecutive_failures"] == 0

    # When ALL candidates are open, wrapper still attempts primary (fail-open).
    p1 = _FakeModel("p1", chunks=["alive"])
    p2 = _FakeModel("p2", chunks=["b"])
    breaker.record_failure(breaker.key("llm", "p1", "m1"), threshold=1, cooldown_seconds=60.0)
    breaker.record_failure(breaker.key("llm", "p2", "m2"), threshold=1, cooldown_seconds=60.0)
    wrapper = FailoverChatModel(
        candidates=[
            FailoverCandidate("p1", p1, model_id="m1", is_primary=True),
            FailoverCandidate("p2", p2, model_id="m2", is_primary=False),
        ],
        circuit_breaker=breaker,
    )
    assert await wrapper.generate("hi", model="m1") == "alive"


@pytest.mark.asyncio
async def test_nsfw_route_never_falls_back_to_global_sfw_chain():
    class _FakeRegistry:
        def __init__(self, models):
            self._models = models

        def resolve(self, pid: str):
            return self._models[pid]

        def list_ids(self) -> list[str]:
            return list(self._models.keys())

        def has_provider(self, pid: str) -> bool:
            return pid in self._models

    class _FakeNsfwService:
        async def active_target(self, user_id=None):
            return None

        async def configured_target(self, user_id=None):
            return SimpleNamespace(
                llm_provider_id="local_nsfw",
                llm_model_id="abliterated",
                image_profile_id=None,
                reasoning_override=None,
            )

        async def get_global_target(self):
            return await self.configured_target()

    kv = _FakeKV()
    policy = LlmFailoverPolicy(
        enabled=True,
        global_chain=(FailoverTargetSpec(provider_id="frontier_sfw", model_id="gpt-5"),),
        nsfw_chain=(),  # empty -> NEVER fall back
    )
    await kv.set(LLM_POLICY_KEY, json.dumps(policy.to_dict()))

    reg = _FakeRegistry({
        "local_nsfw": _FakeModel("local_nsfw"),
        "frontier_sfw": _FakeModel("frontier_sfw"),
    })
    provider = PreferenceBackedActiveLLMProvider(
        registry=reg,
        preferences=_FakePrefs(),
        default_provider_id="frontier_sfw",
        nsfw_mode_service=_FakeNsfwService(),
        runtime_settings_repository=kv,
    )
    resolved = await provider.resolve(
        "chat",
        character=SimpleNamespace(id="c1", user_id="u1", feature_model_for=lambda k: None),
        content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
    )
    assert not isinstance(resolved, FailoverChatModel)
    assert resolved.provider_id == "local_nsfw"


@pytest.mark.asyncio
async def test_vision_filter_skips_non_vision_fallback():
    p1 = _FakeModel("p1", fail_exc=httpx.ConnectError("down"), supports_vision=True)
    text_only = _FakeModel("p2", chunks=["bad"], supports_vision=False)
    vis_ok = _FakeModel("p3", chunks=["saw image"], supports_vision=True)
    wrapper = FailoverChatModel(
        candidates=[
            FailoverCandidate("p1", p1, model_id="m1", is_primary=True),
            FailoverCandidate("p2", text_only, model_id="m2", is_primary=False),
            FailoverCandidate("p3", vis_ok, model_id="m3", is_primary=False),
        ],
        circuit_breaker=ProviderCircuitBreaker(),
    )
    res = await wrapper.generate("describe", image_urls=("https://example.com/a.png",))
    assert res == "saw image"
    assert text_only.seen_models == []


@pytest.mark.asyncio
async def test_image_failover_and_nsfw_disabled_refusal():
    calls = {"p1": 0, "p2": 0}

    class _ImgP1:
        provider_id = "img1"

        async def generate(self, **kwargs):
            calls["p1"] += 1
            raise ImageTimeoutError("504 gateway timeout")

    class _ImgP2:
        provider_id = "img2"

        async def generate(self, **kwargs):
            calls["p2"] += 1
            return [b"PNGDATA"]

    fw = FailoverImageProvider(
        candidates=[
            ImageFailoverCandidate("prof1", _ImgP1()),
            ImageFailoverCandidate("prof2", _ImgP2()),
        ],
        circuit_breaker=ProviderCircuitBreaker(),
        retry_same_once=True,
        retry_backoff_seconds=0.0,
    )
    assert await fw.generate(positive="cat") == [b"PNGDATA"]
    assert calls == {"p1": 2, "p2": 1}

    # ActiveImageProvider refuses fallback when NSFW image_profile_id is None
    class _ImgReg:
        profile_ids = ("prof1", "prof2")

        def get_profile(self, pid):
            return object() if pid in self.profile_ids else None

        def resolve(self, pid):
            return _ImgP1() if pid == "prof1" else _ImgP2()

    class _NsfwNoneImg:
        async def active_target(self, user_id=None):
            return None

        async def configured_target(self, user_id=None):
            return SimpleNamespace(image_profile_id=None)

    kv = _FakeKV()
    await kv.set(
        IMAGE_POLICY_KEY,
        json.dumps(ImageFailoverPolicy(enabled=True, global_chain=("prof2",)).to_dict()),
    )
    active_img = PreferenceBackedActiveImageProvider(
        registry=_ImgReg(),
        preferences=_FakePrefs({"active_image_profile": {"profile_id": "prof1"}}),
        nsfw_mode_service=_NsfwNoneImg(),
        runtime_settings_repository=kv,
    )
    assert await active_img.resolve("image_feed", content_mode="nsfw") is None


def test_failover_policy_api_roundtrip_and_validation():
    kv = _FakeKV()
    fake_container = SimpleNamespace(
        runtime_settings_repository=kv,
        model_registry=SimpleNamespace(provider_ids=lambda: ["p1", "p2"]),
        image_profile_registry=SimpleNamespace(profile_ids=("img1",)),
        provider_circuit_breaker=ProviderCircuitBreaker(),
    )
    app = FastAPI()
    app.include_router(failover_router, prefix="/api/v1")
    app.dependency_overrides[get_container] = lambda: fake_container
    app.dependency_overrides[require_admin] = lambda: SimpleNamespace(id="admin")
    client = TestClient(app)

    r_get = client.get("/api/v1/system/failover-policy")
    assert r_get.status_code == 200
    assert r_get.json()["llm"]["enabled"] is False

    # Reject unknown provider
    r_bad = client.put(
        "/api/v1/system/failover-policy",
        json={
            "llm": {"enabled": True, "global_chain": [{"provider_id": "ghost"}]},
            "image": {"enabled": False},
        },
    )
    assert r_bad.status_code == 400

    # Valid save
    r_ok = client.put(
        "/api/v1/system/failover-policy",
        json={
            "llm": {
                "enabled": True,
                "first_token_timeout_seconds": 20,
                "global_chain": [{"provider_id": "p2", "model_id": "m2"}],
            },
            "image": {"enabled": True, "retry_same_once": True, "global_chain": ["img1"]},
        },
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["llm"]["enabled"] is True
    assert r_ok.json()["image"]["global_chain"] == ["img1"]
