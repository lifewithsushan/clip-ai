from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from database import AsyncSessionLocal
from models import Clip

router = APIRouter()


@router.get("/{code}")
async def get_shared_clip(code: str):
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Clip).where(Clip.share_code == code).options(selectinload(Clip.pipeline)))
        clip = result.scalar_one_or_none()
        if not clip:
            raise HTTPException(404, "Clip not found")
        return {
            "start": clip.start, "end": clip.end, "reason": clip.reason, "name": clip.name,
            "landscape": clip.landscape_path, "vertical": clip.vertical_path, "gif": clip.gif_path,
            "url": clip.pipeline.url if clip.pipeline else "",
            "title": clip.pipeline.title if clip.pipeline else "",
        }
