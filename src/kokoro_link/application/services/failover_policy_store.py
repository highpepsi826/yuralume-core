"""Zero-migration KV store for primary/secondary API failover policies (I-07).

Stores policies under ``failover_policy:llm`` and ``failover_policy:image``
in ``app_runtime_settings``. Disabled by default so existing deployments
keep identical zero-overhead routing until an operator explicitly opts in.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from kokoro_link.contracts.runtime_settings import RuntimeSettingsRepositoryPort

_LOGGER = logging.getLogger(__name__)

LLM_POLICY_KEY: Final[str] = "failover_policy:llm"
IMAGE_POLICY_KEY: Final[str] = "failover_policy:image"

MAX_CHAIN_LENGTH: Final[int] = 8
MAX_FALLBACKS_CEILING: Final[int] = 5


def _clamp_float(value: object, default: float, lo: float, hi: float) -> float:
    try:
        num = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    if num != num:  # NaN
        return default
    return max(lo, min(hi, num))


def _clamp_int(value: object, default: int, lo: int, hi: int) -> int:
    try:
        num = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, num))


@dataclass(frozen=True, slots=True)
class FailoverTargetSpec:
    """One ordered fallback candidate target."""

    provider_id: str
    model_id: str | None = None
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "provider_id": self.provider_id,
            "enabled": self.enabled,
        }
        if self.model_id:
            out["model_id"] = self.model_id
        return out

    @classmethod
    def from_dict(cls, raw: object) -> "FailoverTargetSpec | None":
        if not isinstance(raw, Mapping):
            return None
        pid = str(raw.get("provider_id") or "").strip()
        if not pid:
            return None
        mid_raw = raw.get("model_id")
        mid = str(mid_raw).strip() if isinstance(mid_raw, str) and mid_raw.strip() else None
        enabled = bool(raw.get("enabled", True))
        return cls(provider_id=pid, model_id=mid, enabled=enabled)


def _parse_chain(raw: object) -> tuple[FailoverTargetSpec, ...]:
    if not isinstance(raw, list):
        return ()
    out: list[FailoverTargetSpec] = []
    seen: set[tuple[str, str | None]] = set()
    for entry in raw:
        spec = FailoverTargetSpec.from_dict(entry)
        if spec is None:
            continue
        key = (spec.provider_id, spec.model_id)
        if key in seen:
            continue
        seen.add(key)
        out.append(spec)
        if len(out) >= MAX_CHAIN_LENGTH:
            break
    return tuple(out)


def _parse_profile_chain(raw: object) -> tuple[str, ...]:
    if not isinstance(raw, list):
        return ()
    out: list[str] = []
    seen: set[str] = set()
    for entry in raw:
        pid = str(entry).strip() if isinstance(entry, str) else ""
        if not pid or pid in seen:
            continue
        seen.add(pid)
        out.append(pid)
        if len(out) >= MAX_CHAIN_LENGTH:
            break
    return tuple(out)


@dataclass(frozen=True, slots=True)
class LlmFailoverPolicy:
    """Operator-configured LLM failover & TTFT deadline policy."""

    enabled: bool = False
    first_token_timeout_seconds: float = 25.0
    local_first_token_timeout_seconds: float = 90.0
    breaker_failure_threshold: int = 2
    breaker_cooldown_seconds: float = 60.0
    max_fallbacks: int = 2
    global_chain: tuple[FailoverTargetSpec, ...] = ()
    feature_chains: dict[str, tuple[FailoverTargetSpec, ...]] = field(default_factory=dict)
    nsfw_chain: tuple[FailoverTargetSpec, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "first_token_timeout_seconds": self.first_token_timeout_seconds,
            "local_first_token_timeout_seconds": self.local_first_token_timeout_seconds,
            "breaker_failure_threshold": self.breaker_failure_threshold,
            "breaker_cooldown_seconds": self.breaker_cooldown_seconds,
            "max_fallbacks": self.max_fallbacks,
            "global_chain": [t.to_dict() for t in self.global_chain],
            "feature_chains": {
                k: [t.to_dict() for t in v]
                for k, v in self.feature_chains.items()
            },
            "nsfw_chain": [t.to_dict() for t in self.nsfw_chain],
        }

    @classmethod
    def from_dict(cls, raw: object) -> "LlmFailoverPolicy":
        if not isinstance(raw, Mapping):
            return cls()
        feature_chains: dict[str, tuple[FailoverTargetSpec, ...]] = {}
        raw_features = raw.get("feature_chains")
        if isinstance(raw_features, Mapping):
            for k, v in raw_features.items():
                key = str(k or "").strip()
                if not key:
                    continue
                chain = _parse_chain(v)
                if chain:
                    feature_chains[key] = chain
        return cls(
            enabled=bool(raw.get("enabled", False)),
            first_token_timeout_seconds=_clamp_float(
                raw.get("first_token_timeout_seconds"), 25.0, 5.0, 300.0,
            ),
            local_first_token_timeout_seconds=_clamp_float(
                raw.get("local_first_token_timeout_seconds"), 90.0, 10.0, 600.0,
            ),
            breaker_failure_threshold=_clamp_int(
                raw.get("breaker_failure_threshold"), 2, 1, 10,
            ),
            breaker_cooldown_seconds=_clamp_float(
                raw.get("breaker_cooldown_seconds"), 60.0, 10.0, 600.0,
            ),
            max_fallbacks=_clamp_int(
                raw.get("max_fallbacks"), 2, 0, MAX_FALLBACKS_CEILING,
            ),
            global_chain=_parse_chain(raw.get("global_chain")),
            feature_chains=feature_chains,
            nsfw_chain=_parse_chain(raw.get("nsfw_chain")),
        )


@dataclass(frozen=True, slots=True)
class ImageFailoverPolicy:
    """Operator-configured SFW image retry & backup profile policy (I-43 synergy)."""

    enabled: bool = False
    retry_same_once: bool = True
    timeout_seconds: float = 90.0
    global_chain: tuple[str, ...] = ()
    feature_chains: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "retry_same_once": self.retry_same_once,
            "timeout_seconds": self.timeout_seconds,
            "global_chain": list(self.global_chain),
            "feature_chains": {k: list(v) for k, v in self.feature_chains.items()},
        }

    @classmethod
    def from_dict(cls, raw: object) -> "ImageFailoverPolicy":
        if not isinstance(raw, Mapping):
            return cls()
        feature_chains: dict[str, tuple[str, ...]] = {}
        raw_features = raw.get("feature_chains")
        if isinstance(raw_features, Mapping):
            for k, v in raw_features.items():
                key = str(k or "").strip()
                if not key:
                    continue
                chain = _parse_profile_chain(v)
                if chain:
                    feature_chains[key] = chain
        return cls(
            enabled=bool(raw.get("enabled", False)),
            retry_same_once=bool(raw.get("retry_same_once", True)),
            timeout_seconds=_clamp_float(raw.get("timeout_seconds"), 90.0, 15.0, 300.0),
            global_chain=_parse_profile_chain(raw.get("global_chain")),
            feature_chains=feature_chains,
        )


@dataclass(frozen=True, slots=True)
class FailoverPolicyBundle:
    llm: LlmFailoverPolicy = field(default_factory=LlmFailoverPolicy)
    image: ImageFailoverPolicy = field(default_factory=ImageFailoverPolicy)


async def read_llm_failover_policy(
    repo: RuntimeSettingsRepositoryPort | None,
) -> LlmFailoverPolicy:
    if repo is None:
        return LlmFailoverPolicy()
    try:
        raw = await repo.get(LLM_POLICY_KEY)
    except Exception:
        _LOGGER.debug("failover_policy: failed reading %s", LLM_POLICY_KEY, exc_info=True)
        return LlmFailoverPolicy()
    if not raw:
        return LlmFailoverPolicy()
    try:
        return LlmFailoverPolicy.from_dict(json.loads(raw))
    except Exception:
        _LOGGER.warning("failover_policy: invalid JSON in %s; defaulting disabled", LLM_POLICY_KEY)
        return LlmFailoverPolicy()


async def read_image_failover_policy(
    repo: RuntimeSettingsRepositoryPort | None,
) -> ImageFailoverPolicy:
    if repo is None:
        return ImageFailoverPolicy()
    try:
        raw = await repo.get(IMAGE_POLICY_KEY)
    except Exception:
        _LOGGER.debug("failover_policy: failed reading %s", IMAGE_POLICY_KEY, exc_info=True)
        return ImageFailoverPolicy()
    if not raw:
        return ImageFailoverPolicy()
    try:
        return ImageFailoverPolicy.from_dict(json.loads(raw))
    except Exception:
        _LOGGER.warning("failover_policy: invalid JSON in %s; defaulting disabled", IMAGE_POLICY_KEY)
        return ImageFailoverPolicy()


async def read_failover_policy(
    repo: RuntimeSettingsRepositoryPort | None,
) -> FailoverPolicyBundle:
    llm = await read_llm_failover_policy(repo)
    image = await read_image_failover_policy(repo)
    return FailoverPolicyBundle(llm=llm, image=image)


async def write_failover_policy(
    repo: RuntimeSettingsRepositoryPort,
    bundle: FailoverPolicyBundle,
) -> FailoverPolicyBundle:
    await repo.set(
        LLM_POLICY_KEY,
        json.dumps(bundle.llm.to_dict(), ensure_ascii=False, separators=(",", ":")),
    )
    await repo.set(
        IMAGE_POLICY_KEY,
        json.dumps(bundle.image.to_dict(), ensure_ascii=False, separators=(",", ":")),
    )
    return bundle
