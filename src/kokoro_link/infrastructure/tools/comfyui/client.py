"""Async ComfyUI client.

Ported from ``ComfyGenPicture.clients.comfyui`` with two changes:

1. **httpx.AsyncClient** instead of urllib — keeps the chat event
   loop happy during the 10-60s an Illustrious generation takes.
2. **Poll /history** instead of the websocket-based wait_for_completion.
   One fewer dependency; the difference in latency-to-return is
   bounded by ``poll_interval`` (default 1 s) which is well below the
   generation time itself.

The client is stateless — no per-request credentials or session
warm-up are needed; ComfyUI runs locally with no auth by default.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import httpx

_LOGGER = logging.getLogger(__name__)


class ComfyUiError(Exception):
    """Raised when ComfyUI returns an unexpected response."""


class ComfyUiTimeout(ComfyUiError):
    """Raised when a generation doesn't finish within the timeout."""


class AsyncComfyUiClient:
    def __init__(
        self,
        server: str,
        *,
        http_timeout: float = 10.0,
        poll_interval: float = 1.0,
        generation_timeout: float = 180.0,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        # Accept either ``host:port`` or full ``http://host:port``.
        if not server.startswith(("http://", "https://")):
            server = f"http://{server}"
        self._base_url = server.rstrip("/")
        self._client_id = str(uuid.uuid4())
        self._http_timeout = http_timeout
        self._poll_interval = poll_interval
        self._generation_timeout = generation_timeout
        self._headers: dict[str, str] = {
            str(k): str(v) for k, v in (headers or {}).items() if str(k).strip()
        }

    async def check_system_stats(self) -> dict[str, Any]:
        """Call ``GET /system_stats`` to verify connectivity and auth."""
        try:
            async with httpx.AsyncClient(
                timeout=self._http_timeout,
                headers=self._headers,
            ) as client:
                resp = await client.get(f"{self._base_url}/system_stats")
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as exc:
            raise ComfyUiError(
                f"ComfyUI /system_stats returned HTTP {exc.response.status_code}",
            ) from exc
        except (httpx.RequestError, ValueError) as exc:
            raise ComfyUiError(f"ComfyUI /system_stats failed: {exc}") from exc
        if not isinstance(data, dict):
            raise ComfyUiError("ComfyUI /system_stats returned non-object JSON")
        return data

    async def upload_image(
        self,
        data: bytes,
        *,
        filename: str,
        content_type: str = "image/png",
        subfolder: str = "",
        overwrite: bool = True,
    ) -> str:
        """Upload an input image via ``POST /upload/image``.

        Returns the reference path ComfyUI ``LoadImage`` expects (either
        ``filename`` or ``subfolder/filename``).
        """
        form_data: dict[str, str] = {
            "type": "input",
            "overwrite": "true" if overwrite else "false",
        }
        if subfolder:
            form_data["subfolder"] = subfolder
        try:
            async with httpx.AsyncClient(
                timeout=max(self._http_timeout * 3, 30.0),
                headers=self._headers,
            ) as client:
                resp = await client.post(
                    f"{self._base_url}/upload/image",
                    files={"image": (filename, data, content_type)},
                    data=form_data,
                )
                resp.raise_for_status()
                payload = resp.json()
        except httpx.HTTPStatusError as exc:
            raise ComfyUiError(
                f"ComfyUI /upload/image returned HTTP {exc.response.status_code}",
            ) from exc
        except (httpx.RequestError, ValueError) as exc:
            raise ComfyUiError(f"ComfyUI /upload/image failed: {exc}") from exc
        name = str(payload.get("name") or "").strip() if isinstance(payload, dict) else ""
        if not name:
            raise ComfyUiError(f"upload_image missing name: {payload}")
        resp_subfolder = str(payload.get("subfolder") or "").strip("/")
        return f"{resp_subfolder}/{name}" if resp_subfolder else name

    async def queue_prompt(self, prompt: dict) -> str:
        deadline = asyncio.get_event_loop().time() + self._generation_timeout
        async with httpx.AsyncClient(
            timeout=self._http_timeout,
            headers=self._headers,
        ) as client:
            while True:
                resp = await client.post(
                    f"{self._base_url}/prompt",
                    json={"prompt": prompt, "client_id": self._client_id},
                )
                if resp.status_code == 429:
                    if asyncio.get_event_loop().time() >= deadline:
                        raise ComfyUiTimeout(
                            "ComfyUI busy (HTTP 429) beyond generation timeout",
                        )
                    retry_after = _parse_retry_after(
                        resp.headers.get("Retry-After"),
                        default=max(self._poll_interval * 2.0, 2.0),
                    )
                    await asyncio.sleep(min(retry_after, 10.0))
                    continue
                resp.raise_for_status()
                data = resp.json()
                break
        prompt_id = data.get("prompt_id")
        if not prompt_id:
            raise ComfyUiError(f"queue_prompt missing prompt_id: {data}")
        return prompt_id

    async def list_checkpoints(self) -> list[str]:
        """Return the checkpoint filenames ComfyUI advertises.

        Reads ``/object_info/CheckpointLoaderSimple`` and pulls the enum
        of ``ckpt_name`` values (the same list the ComfyUI web UI shows
        in its checkpoint dropdown). Any transport / shape error raises
        ``ComfyUiError`` so the caller can degrade the admin field to a
        plain text input rather than blocking the whole provider form.
        """
        async with httpx.AsyncClient(
            timeout=self._http_timeout,
            headers=self._headers,
        ) as client:
            resp = await client.get(
                f"{self._base_url}/object_info/CheckpointLoaderSimple",
            )
            resp.raise_for_status()
            data = resp.json()
        try:
            info = data["CheckpointLoaderSimple"]["input"]["required"]
            names = info["ckpt_name"][0]
        except (KeyError, IndexError, TypeError) as exc:
            raise ComfyUiError(
                f"object_info missing ckpt_name enum: {exc}",
            ) from exc
        if not isinstance(names, list):
            raise ComfyUiError("ckpt_name enum is not a list")
        return [str(name) for name in names]

    async def wait_for_completion(self, prompt_id: str) -> dict:
        """Poll ``/history/{id}`` (falling back to ``/api/jobs/{id}`` on 403).

        Returns a history-shaped dict containing ``outputs`` so callers can
        walk node outputs uniformly regardless of whether ComfyUI is reached
        directly or behind a narrow-allowlist gateway that exposes only
        ``/api/jobs/{id}``.
        """
        deadline = asyncio.get_event_loop().time() + self._generation_timeout
        use_jobs_api = False
        async with httpx.AsyncClient(
            timeout=self._http_timeout,
            headers=self._headers,
        ) as client:
            while True:
                if not use_jobs_api:
                    try:
                        resp = await client.get(
                            f"{self._base_url}/history/{prompt_id}",
                        )
                    except httpx.RequestError as exc:
                        _LOGGER.warning("comfyui poll failed: %s", exc)
                    else:
                        if resp.status_code in {403, 404, 405}:
                            use_jobs_api = True
                            continue
                        if resp.status_code == 200:
                            data = resp.json()
                            entry = data.get(prompt_id) if isinstance(data, dict) else None
                            if entry is not None:
                                return entry
                else:
                    try:
                        resp = await client.get(
                            f"{self._base_url}/api/jobs/{prompt_id}",
                        )
                    except httpx.RequestError as exc:
                        _LOGGER.warning("comfyui /api/jobs poll failed: %s", exc)
                    else:
                        if resp.status_code == 200:
                            job = resp.json()
                            if isinstance(job, dict):
                                status = str(job.get("status") or "").strip().lower()
                                if status == "completed":
                                    return _normalise_job_to_history(job)
                                if status in {"failed", "cancelled", "error"}:
                                    err = job.get("execution_error") or {}
                                    detail = (
                                        err.get("exception_message")
                                        if isinstance(err, dict)
                                        else str(err)
                                    ) or status
                                    raise ComfyUiError(
                                        f"ComfyUI job {prompt_id} {status}: {detail}",
                                    )
                if asyncio.get_event_loop().time() > deadline:
                    raise ComfyUiTimeout(
                        f"prompt {prompt_id} did not finish in "
                        f"{self._generation_timeout:.0f}s",
                    )
                await asyncio.sleep(self._poll_interval)

    async def download_image(
        self,
        *,
        filename: str,
        subfolder: str,
        folder_type: str,
    ) -> bytes:
        async with httpx.AsyncClient(
            timeout=self._http_timeout * 3,
            headers=self._headers,
        ) as client:
            resp = await client.get(
                f"{self._base_url}/view",
                params={
                    "filename": filename,
                    "subfolder": subfolder,
                    "type": folder_type,
                },
            )
            resp.raise_for_status()
            return resp.content

    async def save_images(
        self,
        prompt_id: str,
        output_dir: Path,
        *,
        history_entry: dict | None = None,
    ) -> list[Path]:
        """Write every image from the completed prompt to disk.

        ``history_entry`` may be passed in when the caller already has
        it (from ``wait_for_completion``); otherwise we fetch once
        more.
        """
        if history_entry is None:
            async with httpx.AsyncClient(
                timeout=self._http_timeout,
                headers=self._headers,
            ) as client:
                resp = await client.get(
                    f"{self._base_url}/history/{prompt_id}",
                )
                resp.raise_for_status()
                history_entry = resp.json().get(prompt_id) or {}

        output_dir.mkdir(parents=True, exist_ok=True)
        saved: list[Path] = []
        outputs = history_entry.get("outputs", {})
        for node_output in outputs.values():
            for image in node_output.get("images", []) or []:
                content = await self.download_image(
                    filename=image["filename"],
                    subfolder=image.get("subfolder", ""),
                    folder_type=image.get("type", "output"),
                )
                safe_name = str(image["filename"]).replace("/", "_").replace(
                    "\\", "_",
                )
                target = output_dir / safe_name
                target.write_bytes(content)
                saved.append(target)
        return saved


def _parse_retry_after(value: str | None, *, default: float) -> float:
    if not value:
        return default
    try:
        parsed = float(value.strip())
    except ValueError:
        return default
    return max(0.5, parsed)


def _normalise_job_to_history(job: dict[str, Any]) -> dict[str, Any]:
    """Adapt ComfyUI ``/api/jobs/{id}`` payload into ``/history/{id}`` shape."""
    outputs = job.get("outputs")
    if not isinstance(outputs, dict) or not outputs:
        preview = job.get("preview_output")
        if isinstance(preview, dict) and preview.get("filename"):
            outputs = {"_preview": {"images": [preview]}}
        else:
            outputs = {}
    return {
        "outputs": outputs,
        "status": {
            "status_str": "success",
            "completed": True,
        },
        "job": job,
    }
