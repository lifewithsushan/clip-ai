from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import User, Pipeline, Clip, AnalyticsEvent
from auth import require_user

router = APIRouter()


@router.get("/")
async def get_analytics(user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    if not user.is_pro:
        raise HTTPException(403, "Pro subscription required")

    total_clips = await db.scalar(select(func.count(Clip.id)))
    total_pipelines = await db.scalar(select(func.count(Pipeline.id)))
    total_users = await db.scalar(select(func.count(User.id)))
    pro_users = await db.scalar(select(func.count(User.id)).where(User.is_pro == 1))

    recent = await db.execute(
        select(Pipeline).order_by(Pipeline.created_at.desc()).limit(10)
    )
    recent_pipelines = [
        {
            "video_id": p.video_id,
            "status": p.status,
            "source_type": p.source_type,
            "created_at": str(p.created_at),
        }
        for p in recent.scalars()
    ]

    return {
        "total_clips": total_clips or 0,
        "total_pipelines": total_pipelines or 0,
        "total_users": total_users or 0,
        "pro_users": pro_users or 0,
        "recent_pipelines": recent_pipelines,
    }


@router.get("/events")
async def get_analytics_events(user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    if not user.is_pro:
        raise HTTPException(403, "Pro subscription required")

    result = await db.execute(
        select(AnalyticsEvent.event, func.count(AnalyticsEvent.id).label("count"))
        .group_by(AnalyticsEvent.event)
        .order_by(func.count(AnalyticsEvent.id).desc())
    )
    return [{"event": row[0], "count": row[1]} for row in result]
