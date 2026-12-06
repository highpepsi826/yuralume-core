"""Unit tests for the generic ComfyUI Workflow (comfyui_workflow) image provider."""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from typing import Any

import httpx
import pytest

from kokoro_link.contracts.image_provider import (
    ImageGenerationError,
    ImageTimeoutError,
)
from kokoro_link.contracts.provider_settings import ProviderConnection
from kokoro_link.infrastructure.image.profile_registry import ImageProfileRegistry
from kokoro_link.infrastructure.provider_settings import adapter_builders
from kokoro_link.infrastructure.provider_settings.catalog import catalog_by_id
from kokoro_link.infrastructure.tools.comfyui.client import AsyncComfyUiClient
from kokoro_link.infrastructure.tools.comfyui.workflow import LoraSpec
from kokoro_link.infrastructure.tools.comfyui.workflow_generator import (
    ComfyWorkflowImageGenerator,
)
from kokoro_link.infrastructure.tools.comfyui.workflow_runner import (
    WorkflowConfigError,
    build_workflow_prompt,
    detect_workflow_bindings,
    parse_workflow_json,
    validate_workflow_and_bindings,
)

# Minimal Qwen-Image-2.1-shaped API workflow with 2 LoadImage slots
_QWEN_WORKFLOW: dict[str, Any] = {
    "1": {
        "class_type": "UNETLoader",
        "inputs": {"unet_name": "qwen-image-2.1.safetensors", "weight_dtype": "default"},
    },
    "2": {
        "class_type": "CLIPLoader",
        "inputs": {"clip_name": "qwen3vl.safetensors", "type": "qwen_image"},
    },
    "3": {
        "class_type": "VAELoader",
        "inputs": {"vae_name": "qwen_vae.safetensors"},
    },
    "5": {
        "class_type": "TextEncodeQwenImage21",
        "inputs": {
            "clip": ["2", 0],
            "vae": ["3", 0],
            "prompt": "placeholder",
            "negative_prompt": "",
            "images.image_1": ["10", 0],
            "images.image_2": ["11", 0],
        },
    },
    "6": {
        "class_type": "EmptySD3LatentImage",
        "inputs": {"width": 1024, "height": 1024, "batch_size": 1},
    },
    "7": {
        "class_type": "KSampler",
        "inputs": {
            "model": ["1", 0],
            "positive": ["5", 0],
            "negative": ["5", 1],
            "latent_image": ["6", 0],
            "seed": 0,
            "steps": 20,
            "cfg": 1.0,
            "sampler_name": "euler",
            "scheduler": "simple",
            "denoise": 1.0,
        },
    },
    "8": {
        "class_type": "VAEDecode",
        "inputs": {"samples": ["7", 0], "vae": ["3", 0]},
    },
    "9": {
        "class_type": "SaveImage",
        "inputs": {"images": ["8", 0], "filename_prefix": "yuralume/qwen"},
    },
    "10": {"class_type": "LoadImage", "inputs": {"image": "example.png"}},
    "11": {"class_type": "LoadImage", "inputs": {"image": "example.png"}},
}


@dataclass
class _StubLora:
    name: str
    strength: float = 0.8


@dataclass
class _StubCharacter:
    name: str = "Mira"
    appearance: str = "silver hair, amber eyes"
    current_emotion: str = "calm"
    image_urls: tuple[str, ...] = ()
    loras: tuple[_StubLora, ...] = ()
    visual_gender_presentation: str = ""
    gender_identity: str = ""
    visual_subject_type: str = ""


class _FakeStorage:
    def __init__(self, blobs: dict[str, bytes]) -> None:
        self._blobs = blobs

    def object_key_from_url(self, url: str) -> str | None:
        if url.startswith("/uploads/"):
            return url[len("/uploads/"):]
        return None

    async def get_bytes(self, *, object_key: str) -> bytes | None:
        return self._blobs.get(object_key)


class _FakeComfyClient:
    def __init__(
        self,
        *,
        images: list[bytes] | None = None,
        stats: dict[str, Any] | None = None,
    ) -> None:
        self.uploaded: list[tuple[str, bytes]] = []
        self.queued: list[dict[str, Any]] = []
        self._images = images if images is not None else [b"PNG-DATA"]
        self._stats = stats if stats is not None else {"devices": [{"name": "RTX 4090"}]}

    async def check_system_stats(self) -> dict[str, Any]:
        return self._stats

    async def upload_image(
        self,
        data: bytes,
        *,
        filename: str,
        content_type: str = "image/png",
        subfolder: str = "",
        overwrite: bool = True,
    ) -> str:
        self.uploaded.append((filename, data))
        return f"uploaded_{len(self.uploaded)}.png"

    async def queue_prompt(self, prompt: dict[str, Any]) -> str:
        self.queued.append(prompt)
        return f"job-{len(self.queued)}"

    async def wait_for_completion(self, prompt_id: str) -> dict[str, Any]:
        return {
            "outputs": {
                "9": {
                    "images": [
                        {"filename": f"{prompt_id}.png", "subfolder": "", "type": "output"}
                    ],
                },
            },
        }

    async def download_image(
        self,
        *,
        filename: str,
        subfolder: str,
        folder_type: str,
    ) -> bytes:
        return self._images[0]


def test_parse_workflow_rejects_ui_format() -> None:
    with pytest.raises(WorkflowConfigError, match="Save \\(API Format\\)"):
        parse_workflow_json(json.dumps({"nodes": [], "links": []}))


def test_detect_workflow_bindings_qwen_shape() -> None:
    bindings = detect_workflow_bindings(_QWEN_WORKFLOW)
    assert bindings["prompt"] == [{"nodeId": "5", "inputName": "prompt", "valueType": "string"}]
    assert bindings["negativePrompt"] == [
        {"nodeId": "5", "inputName": "negative_prompt", "valueType": "string"}
    ]
    assert bindings["seed"] == [{"nodeId": "7", "inputName": "seed", "valueType": "integer"}]
    assert bindings["width"] == [{"nodeId": "6", "inputName": "width", "valueType": "integer"}]
    assert bindings["height"] == [{"nodeId": "6", "inputName": "height", "valueType": "integer"}]
    assert [s["nodeId"] for s in bindings["referenceImages"]] == ["10", "11"]
    assert bindings["loraTarget"]["modelNodeId"] == "1"
    assert bindings["loraTarget"]["clipNodeId"] is None
    assert validate_workflow_and_bindings(_QWEN_WORKFLOW, bindings) == []


def test_build_workflow_prunes_unused_reference_images_and_links() -> None:
    bindings = detect_workflow_bindings(_QWEN_WORKFLOW)

    # 0 reference images → both LoadImage nodes & downstream links pruned
    t2i = build_workflow_prompt(
        _QWEN_WORKFLOW,
        bindings,
        positive="sunny cafe",
        seed=42,
        width=832,
        height=1216,
        uploaded_reference_images=(),
    )
    assert "10" not in t2i and "11" not in t2i
    assert "images.image_1" not in t2i["5"]["inputs"]
    assert "images.image_2" not in t2i["5"]["inputs"]
    assert t2i["5"]["inputs"]["prompt"] == "sunny cafe"
    assert t2i["7"]["inputs"]["seed"] == 42

    # 1 reference image → slot 0 filled, slot 1 pruned
    i2i = build_workflow_prompt(
        _QWEN_WORKFLOW,
        bindings,
        positive="sunny cafe",
        seed=43,
        uploaded_reference_images=("char_ref.png",),
    )
    assert i2i["10"]["inputs"]["image"] == "char_ref.png"
    assert "11" not in i2i
    assert i2i["5"]["inputs"]["images.image_1"] == ["10", 0]
    assert "images.image_2" not in i2i["5"]["inputs"]


def test_build_workflow_injects_dynamic_lora_model_only() -> None:
    bindings = detect_workflow_bindings(_QWEN_WORKFLOW)
    out = build_workflow_prompt(
        _QWEN_WORKFLOW,
        bindings,
        positive="portrait",
        loras=(LoraSpec(name="style_a.safetensors", strength=0.75),),
    )
    # Injected LoraLoaderModelOnly node should sit between node 1 and KSampler node 7
    lora_nodes = [
        (nid, node)
        for nid, node in out.items()
        if node.get("class_type") == "LoraLoaderModelOnly"
    ]
    assert len(lora_nodes) == 1
    lora_id, lora_node = lora_nodes[0]
    assert lora_node["inputs"]["lora_name"] == "style_a.safetensors"
    assert lora_node["inputs"]["model"] == ["1", 0]
    assert out["7"]["inputs"]["model"] == [lora_id, 0]


@pytest.mark.asyncio
async def test_generator_uploads_refs_and_runs_t2i_and_i2i() -> None:
    tiny_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00"
        b"\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    data_uri = "data:image/png;base64," + base64.b64encode(tiny_png).decode("ascii")
    storage = _FakeStorage({"char/mira.png": tiny_png})
    client = _FakeComfyClient()
    gen = ComfyWorkflowImageGenerator(
        client=client,  # type: ignore[arg-type]
        workflow_json=_QWEN_WORKFLOW,
        prompt_mode="natural",
        use_character_reference_images=True,
        object_storage=storage,  # type: ignore[arg-type]
    )
    char = _StubCharacter(
        image_urls=("/uploads/char/mira.png",),
        loras=(_StubLora("char_mira.safetensors", 0.9),),
    )
    out = await gen.generate(
        character=char,  # type: ignore[arg-type]
        positive="holding coffee by window",
        aspect="portrait",
        batch=1,
        user_attachment_urls=(data_uri,),
    )
    assert out == [b"PNG-DATA"]
    assert len(client.uploaded) == 2
    queued = client.queued[0]
    assert queued["10"]["inputs"]["image"] == "uploaded_1.png"
    assert queued["11"]["inputs"]["image"] == "uploaded_2.png"
    assert "Character: Mira" in queued["5"]["inputs"]["prompt"]
    assert "Scene: holding coffee by window" in queued["5"]["inputs"]["prompt"]

    ok, detail = await gen.probe()
    assert ok is True
    assert "RTX 4090" in detail


@pytest.mark.asyncio
async def test_client_falls_back_to_api_jobs_on_history_403_and_retries_429(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, str, str | None]] = []
    prompt_attempts = 0
    job_polls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal prompt_attempts, job_polls
        calls.append((request.method, request.url.path, request.headers.get("Authorization")))
        if request.url.path == "/prompt":
            prompt_attempts += 1
            if prompt_attempts == 1:
                return httpx.Response(429, headers={"Retry-After": "0.01"})
            return httpx.Response(200, json={"prompt_id": "abc-123"})
        if request.url.path == "/history/abc-123":
            return httpx.Response(403, json={"code": "forbidden"})
        if request.url.path == "/api/jobs/abc-123":
            job_polls += 1
            if job_polls == 1:
                return httpx.Response(200, json={"id": "abc-123", "status": "in_progress"})
            return httpx.Response(
                200,
                json={
                    "id": "abc-123",
                    "status": "completed",
                    "outputs": {
                        "9": {"images": [{"filename": "out.png", "subfolder": "", "type": "output"}]}
                    },
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def _patched_async_client(*args: Any, **kwargs: Any) -> httpx.AsyncClient:
        kwargs["transport"] = transport
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", _patched_async_client)

    client = AsyncComfyUiClient(
        server="https://comfy.example.com",
        poll_interval=0.01,
        generation_timeout=5.0,
        headers={"Authorization": "Bearer secret-token"},
    )
    pid = await client.queue_prompt({"1": {}})
    assert pid == "abc-123"
    assert prompt_attempts == 2

    entry = await client.wait_for_completion(pid)
    assert entry["outputs"]["9"]["images"][0]["filename"] == "out.png"
    assert all(auth == "Bearer secret-token" for _, _, auth in calls)


def test_catalog_builder_and_registry_wire_comfyui_workflow() -> None:
    entry = catalog_by_id().get("comfyui_workflow")
    assert entry is not None
    assert "image" in entry.capabilities

    row = ProviderConnection(
        id="conn-1",
        provider="comfyui_workflow",
        label="Qwen 2.1",
        enabled=True,
        capabilities=("image",),
        config={
            "server": "https://comfy.tototoproject.com",
            "workflow_json": json.dumps(_QWEN_WORKFLOW),
            "bindings_json": "",
            "prompt_mode": "natural",
            "use_character_reference_images": True,
            "timeout_seconds": 300,
        },
    )
    secret = {
        "api_key": "tok-xyz",
        "extra_headers": json.dumps({"X-Custom": "yes"}),
    }
    profile = adapter_builders.build_comfyui_workflow_profile(row, secret)
    assert profile.kind == "comfyui_workflow"
    assert profile.comfyui_workflow is not None
    headers = dict(profile.comfyui_workflow.headers)
    assert headers["Authorization"] == "Bearer tok-xyz"
    assert headers["X-Custom"] == "yes"

    reg = ImageProfileRegistry([profile])
    provider = reg.resolve(profile.id)
    assert isinstance(provider, ComfyWorkflowImageGenerator)
