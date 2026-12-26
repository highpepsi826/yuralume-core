"""Creator Studio job status surface (C0 生成體驗).

One tiny read endpoint backing the global "creation in progress"
indicator (studio launcher badge): how many generation pipelines are
currently running. Reads the durable job ledger, so it also reflects
recovery-resumed pipelines after a restart.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from kokoro_link.api.dependencies import (
    get_container,
    get_current_user_id,
)
from kokoro_link.application.dto.studio_writing_style import (
    StudioWritingStylePayload,
)
from kokoro_link.application.services.studio_writing_style_store import (
    read_default_nsfw_studio_writing_style,
    read_default_studio_writing_style,
    write_default_nsfw_studio_writing_style,
    write_default_studio_writing_style,
)
from kokoro_link.bootstrap.container import ServiceContainer


router = APIRouter(tags=["studio-jobs"])


class ActiveStudioJobsResponse(BaseModel):
    running: int


@router.get(
    "/studio/jobs/active",
    response_model=ActiveStudioJobsResponse,
)
async def get_active_studio_jobs(
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> ActiveStudioJobsResponse:
    _ = current_user_id  # auth gate only — jobs are installation-wide
    jobs = getattr(container, "studio_job_repository", None)
    if jobs is None:
        return ActiveStudioJobsResponse(running=0)
    running = await jobs.list_running()
    return ActiveStudioJobsResponse(running=len(running))


@router.get(
    "/studio/writing-style",
    response_model=StudioWritingStylePayload,
)
async def get_studio_writing_style(
    mode: Literal["sfw", "nsfw"] = Query(default="sfw"),
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> StudioWritingStylePayload:
    repo = getattr(container, "runtime_settings_repository", None)
    if mode == "nsfw":
        style = await read_default_nsfw_studio_writing_style(repo, current_user_id)
    else:
        style = await read_default_studio_writing_style(repo, current_user_id)
    return StudioWritingStylePayload.from_domain(style)


@router.put(
    "/studio/writing-style",
    response_model=StudioWritingStylePayload,
)
async def update_studio_writing_style(
    payload: StudioWritingStylePayload,
    mode: Literal["sfw", "nsfw"] = Query(default="sfw"),
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> StudioWritingStylePayload:
    repo = getattr(container, "runtime_settings_repository", None)
    style = payload.to_domain()
    if mode == "nsfw":
        await write_default_nsfw_studio_writing_style(repo, current_user_id, style)
    else:
        await write_default_studio_writing_style(repo, current_user_id, style)
    return StudioWritingStylePayload.from_domain(style)
