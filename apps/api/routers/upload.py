import asyncio
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File

from database import get_db, AsyncSessionLocal
from models import User, Pipeline as PipelineModel
from auth import require_user
from services.uploader import save_upload
from services.pipeline import _run_pipeline
from config import settings
from sqlalchemy import select

router = APIRouter()


@router.post("/")
async def upload_video(
    file: UploadFile = File(...),
    user: User = Depends(require_user),
):
    if not file.filename or not file.filename.lower().endswith((".mp4", ".mov", ".avi", ".mkv", ".webm")):
        raise HTTPException(400, "Unsupported file type. Accepted: mp4, mov, avi, mkv, webm")

    contents = await file.read()
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(contents) > max_bytes:
        raise HTTPException(413, f"File too large. Max {settings.max_upload_size_mb}MB")

    video_id, filepath = save_upload(contents, file.filename)

    async with AsyncSessionLocal() as db:
        pipe = PipelineModel(
            video_id=video_id,
            url=str(filepath),
            user_id=user.id,
            status="uploaded",
            source_type="upload",
            source_filename=file.filename,
        )
        db.add(pipe)
        await db.commit()

    asyncio.create_task(_run_pipeline(video_id))

    return {"video_id": video_id}
