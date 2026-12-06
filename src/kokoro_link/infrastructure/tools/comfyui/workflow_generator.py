"""Generic ComfyUI Workflow :class:`ImageProviderPort` adapter.

Runs any user-supplied ComfyUI API-format workflow JSON (Qwen-Image-2.1,
FLUX, Minimax H3, SDXL, etc.) directly against a ComfyUI server or
Bearer-authenticated ComfyUI gateway.

Supports:
* Text-to-image and image-to-image (reference images loaded from object
  storage / data URIs and uploaded via ``POST /upload/image``; unused
  ``LoadImage`` slots are pruned automatically).
* Natural-language prompts (default, for Qwen / FLUX / Minimax) or
  Danbooru-tag rewriting via ``PromptRewriterPort``.
* Static LoRAs baked into the workflow + optional dynamic per-character
  LoRA injection via ``bindings.loraTarget``.
"""

from __future__ import annotations

import base64
import logging
import mimetypes
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import httpx

from kokoro_link.contracts.image_provider import (
    ImageGenerationError,
    ImageNoOutputError,
    ImageProviderPort,
    ImageTimeoutError,
)
from kokoro_link.infrastructure.image.reference_image_budget import (
    DEFAULT_MAX_REFERENCE_IMAGE_BYTES,
    fit_reference_image,
)
from kokoro_link.infrastructure.prompt.character_identity import (
    render_character_visual_identity_lines,
)
from kokoro_link.infrastructure.prompt.visual_subject import (
    render_character_visual_subject_lines,
    visual_subject_negative_tags,
    visual_subject_positive_tags,
)
from kokoro_link.infrastructure.tools.comfyui.client import (
    AsyncComfyUiClient,
    ComfyUiError,
    ComfyUiTimeout,
)
from kokoro_link.infrastructure.tools.comfyui.workflow import (
    DEFAULT_NEGATIVE_PROMPT,
    LoraSpec,
)
from kokoro_link.infrastructure.tools.comfyui.workflow_runner import (
    build_workflow_prompt,
    detect_workflow_bindings,
    parse_bindings_json,
    parse_workflow_json,
    validate_workflow_and_bindings,
)

if TYPE_CHECKING:
    from kokoro_link.contracts.object_storage import ObjectStoragePort
    from kokoro_link.contracts.prompt_rewriter import PromptRewriterPort
    from kokoro_link.domain.entities.character import Character

_LOGGER = logging.getLogger(__name__)

ASPECT_TO_WH: dict[str, tuple[int, int]] = {
    "portrait": (832, 1216),
    "landscape": (1216, 832),
    "square": (1024, 1024),
}
DEFAULT_ASPECT = "portrait"


class ComfyWorkflowImageGenerator(ImageProviderPort):
    def __init__(
        self,
        *,
        client: AsyncComfyUiClient,
        workflow_json: str | Mapping[str, Any],
        bindings_json: str | Mapping[str, Any] | None = None,
        prompt_mode: str = "natural",
        use_character_reference_images: bool = True,
        default_negative_prompt: str = "",
        prompt_rewriter: "PromptRewriterPort | None" = None,
        object_storage: "ObjectStoragePort | None" = None,
        max_reference_image_bytes: int = DEFAULT_MAX_REFERENCE_IMAGE_BYTES,
    ) -> None:
        self._client = client
        self._workflow = parse_workflow_json(workflow_json)
        parsed_bindings = parse_bindings_json(bindings_json)
        self._bindings = (
            parsed_bindings
            if parsed_bindings
            else detect_workflow_bindings(self._workflow)
        )
        mode = (prompt_mode or "natural").strip().lower()
        self._prompt_mode = mode if mode in {"natural", "danbooru_tags"} else "natural"
        self._use_character_reference_images = bool(use_character_reference_images)
        self._default_negative_prompt = (default_negative_prompt or "").strip()
        self._prompt_rewriter = prompt_rewriter
        self._object_storage = object_storage
        self._max_reference_image_bytes = max(1, int(max_reference_image_bytes))

    async def probe(self) -> tuple[bool, str]:
        """Verify workflow bindings and ComfyUI server reachability + auth."""
        errors = validate_workflow_and_bindings(self._workflow, self._bindings)
        if errors:
            return False, f"Workflow / Bindings 設定錯誤：{'; '.join(errors)}"
        try:
            stats = await self._client.check_system_stats()
        except ComfyUiError as exc:
            return False, f"無法連到 ComfyUI 伺服器：{exc}"
        devices = stats.get("devices") if isinstance(stats, dict) else None
        dev_name = ""
        if isinstance(devices, list) and devices and isinstance(devices[0], dict):
            dev_name = str(devices[0].get("name") or "")
        detail = f"已連線（裝置：{dev_name}）" if dev_name else "已連線並通過驗證"
        return True, detail

    async def generate(
        self,
        *,
        character: "Character",
        positive: str,
        aspect: str = DEFAULT_ASPECT,
        batch: int = 1,
        recent_dialogue: str = "",
        use_runtime_state: bool = True,
        user_attachment_urls: Sequence[str] = (),
    ) -> list[bytes]:
        positive_clean = (positive or "").strip()
        if not positive_clean:
            raise ImageGenerationError("缺少 positive prompt")

        width, height = ASPECT_TO_WH.get(
            (aspect or DEFAULT_ASPECT).lower(),
            ASPECT_TO_WH[DEFAULT_ASPECT],
        )
        full_positive = await self._build_positive(
            character=character,
            positive=positive_clean,
            recent_dialogue=recent_dialogue,
            use_runtime_state=use_runtime_state,
            user_attachment_urls=tuple(user_attachment_urls or ()),
        )
        negative = self._build_negative(character)
        uploaded_refs = await self._upload_reference_images(
            character=character,
            user_attachment_urls=tuple(user_attachment_urls or ()),
        )
        loras = tuple(
            LoraSpec(name=item.name, strength=item.strength)
            for item in (getattr(character, "loras", ()) or ())
        )

        requested_batch = max(1, int(batch or 1))
        has_batch_binding = bool(self._bindings.get("batchSize"))
        runs = 1 if has_batch_binding else requested_batch
        per_run_batch = requested_batch if has_batch_binding else 1

        images: list[bytes] = []
        try:
            for _ in range(runs):
                prompt_payload = build_workflow_prompt(
                    self._workflow,
                    self._bindings,
                    positive=full_positive,
                    negative=negative,
                    width=width,
                    height=height,
                    batch_size=per_run_batch if has_batch_binding else None,
                    seed=None,
                    uploaded_reference_images=uploaded_refs,
                    loras=loras,
                )
                prompt_id = await self._client.queue_prompt(prompt_payload)
                history = await self._client.wait_for_completion(prompt_id)
                images.extend(await self._collect_images(history))
        except ComfyUiTimeout as exc:
            raise ImageTimeoutError(str(exc)) from exc
        except (ComfyUiError, httpx.HTTPError) as exc:
            raise ImageGenerationError(str(exc)) from exc

        if not images:
            raise ImageNoOutputError("ComfyUI workflow completed without image outputs")
        return images

    async def _build_positive(
        self,
        *,
        character: "Character",
        positive: str,
        recent_dialogue: str,
        use_runtime_state: bool,
        user_attachment_urls: Sequence[str],
    ) -> str:
        if self._prompt_mode == "danbooru_tags" and self._prompt_rewriter is not None:
            try:
                rewritten = await self._prompt_rewriter.rewrite(
                    character=character,
                    scene=positive,
                    recent_dialogue=recent_dialogue,
                    use_runtime_state=use_runtime_state,
                    user_attachment_urls=user_attachment_urls,
                )
            except Exception:  # noqa: BLE001 — fall back to natural prompt
                _LOGGER.warning(
                    "prompt rewriter failed for comfyui_workflow; falling back to natural prompt",
                    exc_info=True,
                )
            else:
                if rewritten and rewritten.strip():
                    parts = [
                        "masterpiece, best quality, amazing quality, very aesthetic, absurdres",
                    ]
                    subject_tags = visual_subject_positive_tags(character)
                    if subject_tags:
                        parts.append(subject_tags)
                    parts.append(rewritten.strip())
                    return ", ".join(parts)

        lines: list[str] = []
        name = (getattr(character, "name", "") or "").strip()
        if name:
            lines.append(f"Character: {name}")
        appearance = (getattr(character, "appearance", "") or "").strip()
        if appearance:
            lines.append(f"Appearance: {appearance}")
        lines.extend(render_character_visual_identity_lines(character))
        lines.extend(render_character_visual_subject_lines(character))
        if use_runtime_state:
            emotion = (getattr(character, "current_emotion", "") or "").strip()
            if emotion:
                lines.append(f"Current emotion: {emotion}")
        lines.append(f"Scene: {positive}")
        if recent_dialogue and recent_dialogue.strip():
            lines.append(f"Recent dialogue context: {recent_dialogue.strip()[:500]}")
        return "\n".join(lines)

    def _build_negative(self, character: "Character") -> str | None:
        if not self._bindings.get("negativePrompt"):
            return None
        parts: list[str] = []
        if self._default_negative_prompt:
            parts.append(self._default_negative_prompt)
        elif self._prompt_mode == "danbooru_tags":
            parts.append(DEFAULT_NEGATIVE_PROMPT)
        subject_neg = visual_subject_negative_tags(character)
        if subject_neg:
            parts.append(subject_neg)
        return ", ".join(p for p in parts if p)

    async def _upload_reference_images(
        self,
        *,
        character: "Character",
        user_attachment_urls: Sequence[str],
    ) -> list[str]:
        ref_slots = self._bindings.get("referenceImages")
        if not isinstance(ref_slots, list) or not ref_slots:
            return []
        max_refs = len(ref_slots)
        candidate_urls: list[str] = []
        seen: set[str] = set()

        def _add(url: str) -> None:
            cleaned = (url or "").strip()
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                candidate_urls.append(cleaned)

        # User attachments take priority (e.g. explicit outfit/scene reference),
        # followed by the character's canonical portrait(s).
        for url in user_attachment_urls:
            _add(url)
        if self._use_character_reference_images:
            for url in getattr(character, "image_urls", ()) or ():
                _add(url)

        uploaded: list[str] = []
        for url in candidate_urls:
            if len(uploaded) >= max_refs:
                break
            loaded = await self._load_image_bytes(url)
            if loaded is None:
                continue
            raw_bytes, media_type = loaded
            fitted = fit_reference_image(
                raw_bytes,
                media_type=media_type,
                max_bytes=self._max_reference_image_bytes,
            )
            if fitted is None:
                continue
            ext = mimetypes.guess_extension(fitted.media_type) or ".png"
            if ext == ".jpe":
                ext = ".jpg"
            filename = f"yuralume_ref_{uuid4().hex[:12]}{ext}"
            try:
                remote_name = await self._client.upload_image(
                    fitted.content,
                    filename=filename,
                    content_type=fitted.media_type,
                )
            except ComfyUiError:
                _LOGGER.warning(
                    "failed to upload reference image to ComfyUI; skipping slot",
                    exc_info=True,
                )
                continue
            uploaded.append(remote_name)
        return uploaded

    async def _load_image_bytes(self, url: str) -> tuple[bytes, str] | None:
        if url.startswith("data:"):
            try:
                header, b64_part = url.split(",", 1)
                media_type = header[5:].split(";", 1)[0] or "image/png"
                return base64.b64decode(b64_part), media_type
            except Exception:  # noqa: BLE001
                _LOGGER.warning("invalid data URI reference image; skipping")
                return None

        if self._object_storage is not None:
            try:
                object_key = self._object_storage.object_key_from_url(url)
                if object_key:
                    data = await self._object_storage.get_bytes(object_key=object_key)
                    if data:
                        guessed, _ = mimetypes.guess_type(object_key)
                        return data, guessed or "image/png"
            except Exception:  # noqa: BLE001
                _LOGGER.warning(
                    "could not read reference image from object storage; skipping",
                    exc_info=True,
                )
                return None

        if url.startswith(("http://", "https://")):
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.get(url)
                    resp.raise_for_status()
                    ctype = resp.headers.get("content-type", "image/png").split(";", 1)[0].strip()
                    return resp.content, ctype or "image/png"
            except Exception:  # noqa: BLE001
                _LOGGER.warning(
                    "could not download external reference image; skipping",
                    exc_info=True,
                )
                return None
        return None

    async def _collect_images(self, history: Mapping[str, Any]) -> list[bytes]:
        outputs = history.get("outputs")
        if not isinstance(outputs, Mapping):
            return []
        collected: list[bytes] = []
        for node_output in outputs.values():
            if not isinstance(node_output, Mapping):
                continue
            for item in node_output.get("images") or ():
                if not isinstance(item, Mapping):
                    continue
                filename = str(item.get("filename") or "").strip()
                if not filename:
                    continue
                data = await self._client.download_image(
                    filename=filename,
                    subfolder=str(item.get("subfolder") or ""),
                    folder_type=str(item.get("type") or "output"),
                )
                if data:
                    collected.append(data)
        return collected
