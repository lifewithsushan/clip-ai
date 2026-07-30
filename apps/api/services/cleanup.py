import asyncio
import shutil
import logging
from datetime import datetime, timedelta
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database import AsyncSessionLocal
from models import Pipeline

logger = logging.getLogger(__name__)


async def cleanup_old_pipelines():
    while True:
        try:
            cutoff = datetime.utcnow() - timedelta(days=settings.cleanup_max_age_days)
            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(Pipeline).where(Pipeline.created_at < cutoff)
                )
                old = result.scalars().all()
                for pipe in old:
                    pipe_dir = settings.downloads_dir / pipe.video_id
                    out_dir = settings.output_dir / pipe.video_id
                    if pipe_dir.exists():
                        shutil.rmtree(pipe_dir)
                    if out_dir.exists():
                        shutil.rmtree(out_dir)
                    await db.delete(pipe)
                if old:
                    await db.commit()
                    logger.info(f"Cleaned {len(old)} old pipelines")
        except Exception:
            logger.exception("Cleanup error")
        await asyncio.sleep(3600)
