from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database import get_db
from models import User, Pipeline, Clip
from auth import require_user

router = APIRouter()


@router.get("/")
async def list_pipelines(user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Pipeline)
        .where(Pipeline.user_id == user.id)
        .order_by(Pipeline.created_at.desc())
        .limit(50)
    )
    pipes = result.scalars().all()
    return [
        {
            "video_id": p.video_id,
            "url": p.url,
            "status": p.status,
            "progress": p.progress,
            "clip_count": len(p.clips),
            "created_at": p.created_at.isoformat() if p.created_at else None,
        }
        for p in pipes
    ]
