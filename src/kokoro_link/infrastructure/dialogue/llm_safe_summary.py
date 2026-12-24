"""LLM-backed safe-summary generator for restricted messages.

I-47 Phase 4A + 5A:
- Loads single-message wording from ``dialogue/nsfw_safe_summary`` template.
- Retries transient LLM exceptions once with short backoff (still fail-closed).
- Emits structured diagnostic events ``nsfw.safe_summary`` without raw text.
- Supports ``summarize_pair(...)`` to condense user + assistant NSFW messages
  in one JSON call (eliminating the 2-way concurrent burst on single-slot
  local models), falling back serially to single-message calls if JSON fails.
"""

from __future__ import annotations

import asyncio
import logging
import time

from kokoro_link.contracts.llm import ChatModelPort
from kokoro_link.contracts.nsfw_safe_summary import NsfwSafeSummaryPort
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.conversation import (
    Message,
    MessageContentMode,
    MessageRole,
)
from kokoro_link.infrastructure.observability.runtime_diagnostics import event
from kokoro_link.infrastructure.prompts import get_default_loader
from kokoro_link.llm_output import extract_object_outcome

_LOGGER = logging.getLogger(__name__)

_MAX_INPUT_CHARS = 1600
_MAX_SUMMARY_CHARS = 300
_RETRY_BACKOFF_SECONDS = 0.5


class LLMNsfwSafeSummarizer(NsfwSafeSummaryPort):
    async def summarize(
        self,
        *,
        character: Character,
        message: Message,
        model: ChatModelPort | None = None,
        model_id: str | None = None,
    ) -> str:
        text = (message.content or "").strip()
        if message.content_mode is not MessageContentMode.NSFW or not text:
            return ""
        if model is None:
            return ""
        prompt = _build_prompt(character=character, message=message)
        raw, retried, failed, latency_ms = await _call_with_retry(
            model=model, prompt=prompt, model_id=model_id,
        )
        if failed:
            event(
                "nsfw.safe_summary",
                character_id=character.id,
                message_role=message.role.value,
                outcome="failed",
                retried=retried,
                latency_ms=latency_ms,
                mode="single",
            )
            return ""
        summary = _clean_summary(raw)
        event(
            "nsfw.safe_summary",
            character_id=character.id,
            message_role=message.role.value,
            outcome="ok" if summary else "empty",
            retried=retried,
            latency_ms=latency_ms,
            mode="single",
        )
        return summary

    async def summarize_pair(
        self,
        *,
        character: Character,
        user_message: Message | None,
        assistant_message: Message,
        model: ChatModelPort | None = None,
        model_id: str | None = None,
    ) -> tuple[str, str]:
        """Summarize both NSFW messages in one JSON LLM call.

        Returns ``(user_summary, assistant_summary)``. Falls back *serially*
        to single-message :meth:`summarize` if JSON parsing fails so a
        single-slot local model never sees concurrent requests.
        """
        need_user = (
            user_message is not None
            and user_message.content_mode is MessageContentMode.NSFW
            and bool((user_message.content or "").strip())
        )
        need_assistant = (
            assistant_message.content_mode is MessageContentMode.NSFW
            and bool((assistant_message.content or "").strip())
        )
        if model is None or (not need_user and not need_assistant):
            return "", ""
        if not need_user:
            return "", await self.summarize(
                character=character,
                message=assistant_message,
                model=model,
                model_id=model_id,
            )
        if not need_assistant:
            assert user_message is not None
            return (
                await self.summarize(
                    character=character,
                    message=user_message,
                    model=model,
                    model_id=model_id,
                ),
                "",
            )
        assert user_message is not None
        prompt = _build_pair_prompt(
            character=character,
            user_message=user_message,
            assistant_message=assistant_message,
        )
        raw, retried, failed, latency_ms = await _call_with_retry(
            model=model, prompt=prompt, model_id=model_id,
        )
        if not failed:
            parsed = _parse_pair_response(raw)
            if parsed is not None:
                user_sum, assistant_sum = parsed
                event(
                    "nsfw.safe_summary",
                    character_id=character.id,
                    outcome="ok" if (user_sum or assistant_sum) else "empty",
                    retried=retried,
                    latency_ms=latency_ms,
                    mode="batched",
                )
                return user_sum, assistant_sum
        event(
            "nsfw.safe_summary",
            character_id=character.id,
            outcome="failed" if failed else "fallback_single",
            retried=retried,
            latency_ms=latency_ms,
            mode="batched",
        )
        if failed:
            return "", ""
        # Serial fallback — never concurrent.
        user_sum = await self.summarize(
            character=character,
            message=user_message,
            model=model,
            model_id=model_id,
        )
        assistant_sum = await self.summarize(
            character=character,
            message=assistant_message,
            model=model,
            model_id=model_id,
        )
        return user_sum, assistant_sum


async def _call_with_retry(
    *,
    model: ChatModelPort,
    prompt: str,
    model_id: str | None,
) -> tuple[str | None, bool, bool, int]:
    started = time.perf_counter()
    retried = False
    for attempt in range(2):
        try:
            raw = await model.generate(prompt, model=model_id)
            latency_ms = int((time.perf_counter() - started) * 1000)
            return raw, retried, False, latency_ms
        except Exception:
            if attempt == 0:
                retried = True
                _LOGGER.warning("NSFW safe-summary LLM call failed; retrying once")
                await asyncio.sleep(_RETRY_BACKOFF_SECONDS)
                continue
            _LOGGER.exception("NSFW safe-summary LLM call failed after retry")
    latency_ms = int((time.perf_counter() - started) * 1000)
    return None, retried, True, latency_ms


def _sanitize_input(content: str) -> str:
    text = content.strip().replace("\r", " ").replace("\n", " ")
    if len(text) > _MAX_INPUT_CHARS:
        text = text[:_MAX_INPUT_CHARS]
    return text


def _build_prompt(*, character: Character, message: Message) -> str:
    role_label = "使用者" if message.role is MessageRole.USER else character.name
    return get_default_loader().render(
        "dialogue/nsfw_safe_summary",
        character_name=character.name,
        role_label=role_label,
        original_text=_sanitize_input(message.content),
    )


def _build_pair_prompt(
    *,
    character: Character,
    user_message: Message,
    assistant_message: Message,
) -> str:
    return "\n".join([
        "請將以下兩則對話訊息分別改寫成 frontier 模型可安全接收的一句繁體中文摘要。",
        "目標：保留情緒、關係進展、承諾與開放話題；移除露骨或色情細節。",
        "限制：不要加入新事實；不要描述具體性行為、身體部位或挑逗細節。若某則無法安全摘要，該欄位輸出空字串。",
        '請只輸出一個 JSON 物件，不要 markdown 或說明：{"user_summary":"...","assistant_summary":"..."}',
        "",
        f"角色名稱：{character.name}",
        f"使用者原文：{_sanitize_input(user_message.content)}",
        f"{character.name}原文：{_sanitize_input(assistant_message.content)}",
    ])


def _parse_pair_response(raw: str | None) -> tuple[str, str] | None:
    if not raw:
        return None
    outcome = extract_object_outcome(raw)
    obj = outcome.value
    if not isinstance(obj, dict):
        return None
    if "user_summary" not in obj and "assistant_summary" not in obj:
        return None
    user_raw = obj.get("user_summary")
    assistant_raw = obj.get("assistant_summary")
    user_summary = _clean_summary(user_raw) if isinstance(user_raw, str) else ""
    assistant_summary = (
        _clean_summary(assistant_raw) if isinstance(assistant_raw, str) else ""
    )
    return user_summary, assistant_summary


def _clean_summary(raw: str | None) -> str:
    summary = (raw or "").strip().strip('"').strip("'").strip()
    if not summary:
        return ""
    return " ".join(summary.split())[:_MAX_SUMMARY_CHARS]
