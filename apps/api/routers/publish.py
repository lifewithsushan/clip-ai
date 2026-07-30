from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database import get_db
from models import User, Pipeline, Clip
from auth import require_user
from services.publish import publish_youtube, publish_tiktok, publish_instagram

router = APIRouter()


class PublishRequest(BaseModel):
    video_id: str
    clip_index: int | None = None
    platform: str  # youtube, tiktok, instagram
    title: str = ""
    description: str = ""
    tags: list[str] = []


@router.post("/")
async def publish(req: PublishRequest, user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Pipeline).where(Pipeline.video_id == req.video_id, Pipeline.user_id == user.id).options(selectinload(Pipeline.clips))
    )
    pipe = result.scalar_one_or_none()
    if not pipe:
        raise HTTPException(404, "Pipeline not found")

    clips = pipe.clips
    if req.clip_index is not None:
        clips = [c for c in clips if c.index == req.clip_index]
        if not clips:
            raise HTTPException(404, "Clip not found")

    results = []
    for clip in clips:
        path = clip.landscape_path or clip.vertical_path
        if not path:
            continue
        title = req.title or pipe.title or f"Clip {clip.index+1}"

        if req.platform == "youtube":
            if not user.google_token:
                raise HTTPException(400, "YouTube not connected")
            r = await publish_youtube(path, title, req.description, req.tags, user.google_token)
        elif req.platform == "tiktok":
            if not user.tiktok_token:
                raise HTTPException(400, "TikTok not connected")
            r = await publish_tiktok(path, title, user.tiktok_token)
        elif req.platform == "instagram":
            if not user.instagram_token:
                raise HTTPException(400, "Instagram not connected")
            r = await publish_instagram(path, title, user.instagram_token)
        else:
            raise HTTPException(400, f"Unknown platform: {req.platform}")
        results.append(r)

    return {"published": results}
