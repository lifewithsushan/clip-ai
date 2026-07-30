import datetime
from database import AsyncSessionLocal
from models import AnalyticsEvent


async def track_event(user_id: int | None, event: str, video_id: str | None = None, metadata: dict | None = None):
    async with AsyncSessionLocal() as db:
        db.add(AnalyticsEvent(
            user_id=user_id,
            event=event,
            video_id=video_id,
            metadata_=metadata,
            created_at=datetime.datetime.utcnow(),
        ))
        await db.commit()
