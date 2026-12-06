"""Generic ComfyUI API-format workflow binding runner.

Supports any ComfyUI API workflow JSON (Qwen-Image-2.1, FLUX, Minimax H3,
SDXL, etc.) driven by declarative bindings:

* ``prompt`` / ``negativePrompt`` / ``seed`` / ``width`` / ``height`` /
  ``batchSize``: list of ``{"nodeId": "...", "inputName": "..."}`` targets.
* ``referenceImages``: ordered list of ``LoadImage`` input slots. Filled
  slots receive uploaded ComfyUI filenames; unused slots are pruned along
  with any downstream links referencing them so one workflow works for
  both text-to-image (0 refs) and image-to-image (1..N refs).
* ``loraTarget``: optional ``{"modelNodeId": "...", "modelOutputIndex": 0,
  "clipNodeId": null, "clipOutputIndex": 0}``. When character LoRAs are
  present, splices ``LoraLoader`` (when ``clipNodeId`` is set) or
  ``LoraLoaderModelOnly`` (for UNET-only pipelines like Qwen/FLUX/Minimax)
  without disturbing static LoRAs already baked into the workflow.
"""

from __future__ import annotations

import copy
import json
import random
from collections.abc import Mapping, Sequence
from typing import Any

from kokoro_link.infrastructure.tools.comfyui.workflow import LoraSpec


class WorkflowConfigError(ValueError):
    """Raised when a ComfyUI workflow JSON or bindings config is invalid."""


def parse_workflow_json(raw: str | Mapping[str, Any]) -> dict[str, Any]:
    """Parse and validate a ComfyUI API-format workflow JSON."""
    if isinstance(raw, Mapping):
        data = dict(raw)
    elif isinstance(raw, str):
        text = raw.strip()
        if not text:
            raise WorkflowConfigError("Workflow JSON is required")
        try:
            data = json.loads(text)
        except ValueError as exc:
            raise WorkflowConfigError(f"Workflow JSON is not valid JSON: {exc}") from exc
    else:
        raise WorkflowConfigError("Workflow JSON must be a JSON string or object")

    if not isinstance(data, dict) or not data:
        raise WorkflowConfigError("Workflow JSON must be a non-empty JSON object")

    # Detect ComfyUI UI-format export (has top-level "nodes" list + "links")
    if isinstance(data.get("nodes"), list) and "links" in data:
        raise WorkflowConfigError(
            "Detected ComfyUI UI-format workflow JSON; please export using "
            "'Save (API Format)' in ComfyUI instead.",
        )

    valid_nodes = 0
    for node_id, node in data.items():
        if isinstance(node, dict) and isinstance(node.get("class_type"), str):
            valid_nodes += 1
        elif not isinstance(node, dict):
            raise WorkflowConfigError(
                f"Workflow node {node_id!r} must be a JSON object",
            )
    if valid_nodes == 0:
        raise WorkflowConfigError(
            "Workflow JSON does not contain any ComfyUI API nodes with 'class_type'",
        )
    return data


def parse_bindings_json(raw: str | Mapping[str, Any] | None) -> dict[str, Any]:
    """Parse optional bindings JSON; blank returns an empty dict."""
    if raw is None:
        return {}
    if isinstance(raw, Mapping):
        return dict(raw)
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return {}
        try:
            data = json.loads(text)
        except ValueError as exc:
            raise WorkflowConfigError(f"Bindings JSON is not valid JSON: {exc}") from exc
        if not isinstance(data, dict):
            raise WorkflowConfigError("Bindings JSON must be a JSON object")
        return data
    raise WorkflowConfigError("Bindings JSON must be a JSON string or object")


def _sort_node_ids(node_ids: Sequence[str]) -> list[str]:
    def _key(nid: str) -> tuple[int, int | str]:
        return (0, int(nid)) if nid.isdigit() else (1, nid)

    return sorted(node_ids, key=_key)


def _node_title(node: Mapping[str, Any]) -> str:
    meta = node.get("_meta")
    if isinstance(meta, Mapping):
        return str(meta.get("title") or "").strip()
    return ""


def _is_link(value: Any) -> bool:
    return (
        isinstance(value, (list, tuple))
        and len(value) == 2
        and isinstance(value[0], (str, int))
        and isinstance(value[1], int)
    )


def detect_workflow_bindings(workflow: Mapping[str, Any]) -> dict[str, Any]:
    """Heuristically detect bindings from a ComfyUI API workflow JSON."""
    prompt_targets: list[dict[str, Any]] = []
    negative_targets: list[dict[str, Any]] = []
    seed_targets: list[dict[str, Any]] = []
    width_targets: list[dict[str, Any]] = []
    height_targets: list[dict[str, Any]] = []
    batch_targets: list[dict[str, Any]] = []
    ref_image_ids: list[str] = []
    lora_target: dict[str, Any] | None = None

    # Find nodes wired into sampler negative inputs so we don't misclassify
    # negative CLIPTextEncode as positive.
    negative_source_ids: set[str] = set()
    for node in workflow.values():
        if not isinstance(node, Mapping):
            continue
        inputs = node.get("inputs")
        if isinstance(inputs, Mapping):
            neg_in = inputs.get("negative")
            if _is_link(neg_in):
                negative_source_ids.add(str(neg_in[0]))

    for node_id in _sort_node_ids(list(workflow.keys())):
        node = workflow[node_id]
        if not isinstance(node, Mapping):
            continue
        cls = str(node.get("class_type") or "")
        cls_lower = cls.lower()
        title_lower = _node_title(node).lower()
        inputs = node.get("inputs")
        if not isinstance(inputs, Mapping):
            inputs = {}

        # 1. Text / prompt encoders
        if "prompt" in inputs and isinstance(inputs.get("prompt"), str):
            prompt_targets.append(
                {"nodeId": node_id, "inputName": "prompt", "valueType": "string"},
            )
            if "negative_prompt" in inputs and isinstance(
                inputs.get("negative_prompt"), str,
            ):
                negative_targets.append(
                    {
                        "nodeId": node_id,
                        "inputName": "negative_prompt",
                        "valueType": "string",
                    },
                )
        elif (
            "cliptextencode" in cls_lower
            or "textencode" in cls_lower
        ) and isinstance(inputs.get("text"), str):
            is_neg = (
                node_id in negative_source_ids
                or "negative" in title_lower
                or "負面" in title_lower
                or "负面" in title_lower
                or "反向" in title_lower
            )
            target = {"nodeId": node_id, "inputName": "text", "valueType": "string"}
            if is_neg:
                negative_targets.append(target)
            else:
                prompt_targets.append(target)

        # 2. Samplers / noise seeds
        if "sampler" in cls_lower or "noise" in cls_lower:
            if "seed" in inputs and not _is_link(inputs.get("seed")):
                seed_targets.append(
                    {"nodeId": node_id, "inputName": "seed", "valueType": "integer"},
                )
            elif "noise_seed" in inputs and not _is_link(inputs.get("noise_seed")):
                seed_targets.append(
                    {
                        "nodeId": node_id,
                        "inputName": "noise_seed",
                        "valueType": "integer",
                    },
                )

        # 3. Latent dimensions / batch size
        if "latent" in cls_lower and "empty" in cls_lower:
            if "width" in inputs and not _is_link(inputs.get("width")):
                width_targets.append(
                    {"nodeId": node_id, "inputName": "width", "valueType": "integer"},
                )
            if "height" in inputs and not _is_link(inputs.get("height")):
                height_targets.append(
                    {"nodeId": node_id, "inputName": "height", "valueType": "integer"},
                )
            if "batch_size" in inputs and not _is_link(inputs.get("batch_size")):
                batch_targets.append(
                    {
                        "nodeId": node_id,
                        "inputName": "batch_size",
                        "valueType": "integer",
                    },
                )

        # 4. Reference image loaders
        if cls == "LoadImage" and "image" in inputs:
            ref_image_ids.append(node_id)

        # 5. Primary model loader for optional dynamic LoRA injection
        if lora_target is None:
            if cls == "CheckpointLoaderSimple":
                lora_target = {
                    "modelNodeId": node_id,
                    "modelOutputIndex": 0,
                    "clipNodeId": node_id,
                    "clipOutputIndex": 1,
                }
            elif cls in {
                "UNETLoader",
                "UnetLoaderGGUF",
                "DiffusionModelLoader",
                "LoadDiffusionModel",
            }:
                lora_target = {
                    "modelNodeId": node_id,
                    "modelOutputIndex": 0,
                    "clipNodeId": None,
                    "clipOutputIndex": 0,
                }

    bindings: dict[str, Any] = {}
    if prompt_targets:
        bindings["prompt"] = prompt_targets
    if negative_targets:
        bindings["negativePrompt"] = negative_targets
    if seed_targets:
        bindings["seed"] = seed_targets
    if width_targets:
        bindings["width"] = width_targets
    if height_targets:
        bindings["height"] = height_targets
    if batch_targets:
        bindings["batchSize"] = batch_targets
    if ref_image_ids:
        bindings["referenceImages"] = [
            {
                "nodeId": nid,
                "inputName": "image",
                "valueType": "uploaded_image_slot",
                "index": idx,
            }
            for idx, nid in enumerate(ref_image_ids)
        ]
    if lora_target is not None:
        bindings["loraTarget"] = lora_target
    return bindings


def validate_workflow_and_bindings(
    workflow: Mapping[str, Any],
    bindings: Mapping[str, Any],
) -> list[str]:
    """Return human-readable validation errors for workflow + bindings."""
    errors: list[str] = []
    if not bindings.get("prompt"):
        errors.append("bindings missing 'prompt' target")

    for section in (
        "prompt",
        "negativePrompt",
        "seed",
        "width",
        "height",
        "batchSize",
        "referenceImages",
    ):
        entries = bindings.get(section)
        if entries is None:
            continue
        if not isinstance(entries, list):
            errors.append(f"bindings.{section} must be a list")
            continue
        for idx, entry in enumerate(entries):
            if not isinstance(entry, Mapping):
                errors.append(f"bindings.{section}[{idx}] must be an object")
                continue
            nid = str(entry.get("nodeId") or "").strip()
            input_name = str(entry.get("inputName") or "").strip()
            if not nid or not input_name:
                errors.append(
                    f"bindings.{section}[{idx}] requires nodeId and inputName",
                )
                continue
            if nid not in workflow:
                errors.append(
                    f"bindings.{section}[{idx}] references missing nodeId {nid!r}",
                )

    lora_target = bindings.get("loraTarget")
    if lora_target is not None:
        if not isinstance(lora_target, Mapping):
            errors.append("bindings.loraTarget must be an object")
        else:
            model_nid = str(lora_target.get("modelNodeId") or "").strip()
            if model_nid and model_nid not in workflow:
                errors.append(
                    f"bindings.loraTarget.modelNodeId {model_nid!r} not in workflow",
                )
            clip_nid = str(lora_target.get("clipNodeId") or "").strip()
            if clip_nid and clip_nid not in workflow:
                errors.append(
                    f"bindings.loraTarget.clipNodeId {clip_nid!r} not in workflow",
                )

    return errors


def _set_binding_targets(
    workflow: dict[str, Any],
    entries: Any,
    value: Any,
) -> None:
    if not isinstance(entries, list):
        return
    for entry in entries:
        if not isinstance(entry, Mapping):
            continue
        nid = str(entry.get("nodeId") or "").strip()
        input_name = str(entry.get("inputName") or "").strip()
        if not nid or not input_name or nid not in workflow:
            continue
        node = workflow[nid]
        if not isinstance(node, dict):
            continue
        inputs = node.setdefault("inputs", {})
        if isinstance(inputs, dict):
            inputs[input_name] = value


def _prune_nodes(workflow: dict[str, Any], pruned_ids: set[str]) -> None:
    """Remove unused nodes and disconnect downstream links pointing to them."""
    if not pruned_ids:
        return
    for nid in pruned_ids:
        workflow.pop(nid, None)
    for node in workflow.values():
        if not isinstance(node, dict):
            continue
        inputs = node.get("inputs")
        if not isinstance(inputs, dict):
            continue
        stale_keys = [
            key
            for key, val in inputs.items()
            if _is_link(val) and str(val[0]) in pruned_ids
        ]
        for key in stale_keys:
            del inputs[key]


def _next_synthetic_node_id(workflow: Mapping[str, Any]) -> int:
    max_id = 999
    for key in workflow.keys():
        if isinstance(key, str) and key.isdigit():
            max_id = max(max_id, int(key))
    return max_id + 1


def _inject_dynamic_loras(
    workflow: dict[str, Any],
    lora_target: Mapping[str, Any],
    loras: Sequence[LoraSpec],
) -> None:
    """Splice ``LoraLoader`` or ``LoraLoaderModelOnly`` after ``loraTarget``."""
    model_nid = str(lora_target.get("modelNodeId") or "").strip()
    if not model_nid or model_nid not in workflow or not loras:
        return
    model_out_idx = int(lora_target.get("modelOutputIndex", 0) or 0)
    clip_nid = str(lora_target.get("clipNodeId") or "").strip() or None
    clip_out_idx = int(lora_target.get("clipOutputIndex", 0) or 0)
    if clip_nid and clip_nid not in workflow:
        clip_nid = None

    next_id = _next_synthetic_node_id(workflow)
    prev_model: list[Any] = [model_nid, model_out_idx]
    prev_clip: list[Any] | None = [clip_nid, clip_out_idx] if clip_nid else None
    injected_ids: set[str] = set()

    for lora in loras:
        nid = str(next_id)
        next_id += 1
        injected_ids.add(nid)
        if prev_clip is not None:
            workflow[nid] = {
                "class_type": "LoraLoader",
                "inputs": {
                    "lora_name": lora.name,
                    "strength_model": float(lora.strength),
                    "strength_clip": float(lora.strength),
                    "model": prev_model,
                    "clip": prev_clip,
                },
                "_meta": {"title": f"Dynamic LoRA {lora.name}"},
            }
            prev_model = [nid, 0]
            prev_clip = [nid, 1]
        else:
            workflow[nid] = {
                "class_type": "LoraLoaderModelOnly",
                "inputs": {
                    "lora_name": lora.name,
                    "strength_model": float(lora.strength),
                    "model": prev_model,
                },
                "_meta": {"title": f"Dynamic LoRA {lora.name}"},
            }
            prev_model = [nid, 0]

    # Rewire every pre-existing consumer node that pointed at the original
    # model / clip output so it now reads from the tail LoRA node.
    orig_model_link = (model_nid, model_out_idx)
    orig_clip_link = (clip_nid, clip_out_idx) if clip_nid else None
    for nid, node in workflow.items():
        if nid in injected_ids or not isinstance(node, dict):
            continue
        inputs = node.get("inputs")
        if not isinstance(inputs, dict):
            continue
        for key, val in list(inputs.items()):
            if not _is_link(val):
                continue
            ref = (str(val[0]), int(val[1]))
            if ref == orig_model_link:
                inputs[key] = list(prev_model)
            elif orig_clip_link is not None and ref == orig_clip_link and prev_clip is not None:
                inputs[key] = list(prev_clip)


def build_workflow_prompt(
    template: Mapping[str, Any],
    bindings: Mapping[str, Any],
    *,
    positive: str,
    negative: str | None = None,
    width: int | None = None,
    height: int | None = None,
    batch_size: int | None = None,
    seed: int | None = None,
    uploaded_reference_images: Sequence[str] = (),
    loras: Sequence[LoraSpec] = (),
) -> dict[str, Any]:
    """Return a fresh ComfyUI API prompt dict with all bindings applied."""
    workflow: dict[str, Any] = copy.deepcopy(dict(template))

    _set_binding_targets(workflow, bindings.get("prompt"), positive)
    if negative is not None:
        _set_binding_targets(workflow, bindings.get("negativePrompt"), negative)

    actual_seed = seed if seed is not None else random.randint(0, 2**63 - 1)
    _set_binding_targets(workflow, bindings.get("seed"), int(actual_seed))

    if width is not None:
        _set_binding_targets(workflow, bindings.get("width"), int(width))
    if height is not None:
        _set_binding_targets(workflow, bindings.get("height"), int(height))
    if batch_size is not None:
        _set_binding_targets(workflow, bindings.get("batchSize"), int(batch_size))

    # Reference images: bind available uploaded filenames and prune unused slots.
    ref_slots = bindings.get("referenceImages")
    if isinstance(ref_slots, list) and ref_slots:
        indexed_slots: list[tuple[int, Mapping[str, Any]]] = []
        for fallback_idx, slot in enumerate(ref_slots):
            if not isinstance(slot, Mapping):
                continue
            slot_idx = slot.get("index")
            idx = int(slot_idx) if isinstance(slot_idx, int) else fallback_idx
            indexed_slots.append((idx, slot))
        indexed_slots.sort(key=lambda item: item[0])

        pruned_ids: set[str] = set()
        for idx, slot in indexed_slots:
            nid = str(slot.get("nodeId") or "").strip()
            input_name = str(slot.get("inputName") or "image").strip()
            if not nid or nid not in workflow:
                continue
            if idx < len(uploaded_reference_images):
                node = workflow[nid]
                if isinstance(node, dict):
                    node.setdefault("inputs", {})[input_name] = uploaded_reference_images[idx]
            else:
                pruned_ids.add(nid)
        _prune_nodes(workflow, pruned_ids)

    lora_target = bindings.get("loraTarget")
    if loras and isinstance(lora_target, Mapping):
        _inject_dynamic_loras(workflow, lora_target, loras)

    return workflow
