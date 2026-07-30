import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database import get_db
from models import Pipeline, User
from services.pipeline import start_pipeline, start_custom_pipeline
from services.zip_service import create_clips_zip
from auth import require_user

router = APIRouter()


class CreateClipRequest(BaseModel):
    url: str
    language: str | None = None
    duration: int | None = None


class BatchClipRequest(BaseModel):
    urls: list[str]
    language: str | None = None


class CustomClipRequest(BaseModel):
    url: str
    clips: list[dict]
    language: str | None = None


class TranscriptEditRequest(BaseModel):
    segments: list[dict]


class ClipResponse(BaseModel):
    start: float
    end: float
    reason: str
    name: str
    landscape: str | None = None
    vertical: str | None = None
    square: str | None = None
    gif: str | None = None
    share_code: str | None = None


class PipelineStatusResponse(BaseModel):
    video_id: str
    status: str
    progress: int
    error: str | None = None
    title: str | None = None
    hashtags: str | None = None
    clips: list[ClipResponse]


class CreateClipResponse(BaseModel):
    video_id: str


class BatchClipResponse(BaseModel):
    batch_group: str
    video_ids: list[str]


class StatusResponse(BaseModel):
    status: str


@router.post("/", response_model=CreateClipResponse)
async def create_clip(req: CreateClipRequest, user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    today = datetime.utcnow().strftime("%Y-%m-%d")
    if user.daily_usage_date != today:
        user.daily_usage = 0
        user.daily_usage_date = today
    user.daily_usage += 1
    await db.commit()
    video_id = await start_pipeline(req.url, user_id=user.id, language=req.language, clip_duration=req.duration)
    return {"video_id": video_id}


@router.post("/batch", response_model=BatchClipResponse)
async def create_batch(req: BatchClipRequest, user: User = Depends(require_user)):
    batch_group = uuid.uuid4().hex[:8]
    ids = []
    for url in req.urls:
        vid = await start_pipeline(url, user_id=user.id, language=req.language, batch_group=batch_group)
        ids.append(vid)
    return {"batch_group": batch_group, "video_ids": ids}


@router.post("/custom", response_model=CreateClipResponse)
async def create_custom_clip(req: CustomClipRequest, user: User = Depends(require_user)):
    video_id = await start_custom_pipeline(req.url, req.clips, user_id=user.id, language=req.language)
    return CreateClipResponse(video_id=video_id)


@router.put("/{video_id}/transcript")
async def update_transcript(video_id: str, req: TranscriptEditRequest, user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Pipeline).where(Pipeline.video_id == video_id, Pipeline.user_id == user.id))
    pipe = result.scalar_one_or_none()
    if not pipe:
        raise HTTPException(404, "Pipeline not found")
    pipe.transcript_override = req.segments
    await db.commit()
    return StatusResponse(status="ok")


@router.get("/{video_id}/transcript")
async def get_transcript(video_id: str, user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Pipeline).where(Pipeline.video_id == video_id, Pipeline.user_id == user.id))
    pipe = result.scalar_one_or_none()
    if not pipe:
        raise HTTPException(404, "Pipeline not found")
    data = pipe.transcript_override or []
    return {"segments": data}


@router.get("/{video_id}", response_model=PipelineStatusResponse)
async def get_status(video_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Pipeline).where(Pipeline.video_id == video_id).options(selectinload(Pipeline.clips)))
    pipe = result.scalar_one_or_none()
    if not pipe:
        raise HTTPException(404, "Pipeline not found")
    return {
        "video_id": pipe.video_id, "status": pipe.status, "progress": pipe.progress,
        "error": pipe.error, "title": pipe.title, "hashtags": pipe.hashtags,
        "clips": [{
            "start": c.start, "end": c.end, "reason": c.reason, "name": c.name,
            "landscape": c.landscape_path, "vertical": c.vertical_path, "square": c.square_path, "gif": c.gif_path,
            "share_code": c.share_code,
        } for c in pipe.clips],
    }


@router.get("/{video_id}/zip")
async def download_zip(video_id: str, user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Pipeline).where(Pipeline.video_id == video_id, Pipeline.user_id == user.id).options(selectinload(Pipeline.clips)))
    pipe = result.scalar_one_or_none()
    if not pipe:
        raise HTTPException(404, "Pipeline not found")
    paths = []
    for c in pipe.clips:
        if c.landscape_path: paths.append(c.landscape_path)
        if c.vertical_path: paths.append(c.vertical_path)
        if c.square_path: paths.append(c.square_path)
        if c.gif_path: paths.append(c.gif_path)
    buf = create_clips_zip(paths)
    return StreamingResponse(buf, media_type="application/zip", headers={"Content-Disposition": f"attachment; filename={video_id}.zip"})
