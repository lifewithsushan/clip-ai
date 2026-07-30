import asyncio
import uuid
import secrets
import subprocess
import logging
import httpx
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from database import AsyncSessionLocal
from models import Pipeline as PipelineModel, Clip as ClipModel, User
from config import settings
from services.downloader import download_video, download_audio_track
from services.transcriber import transcribe
from services.analyzer import analyze, generate_title_hashtags
from services.clipper import cut_clip, export_gif, download_audio
from services.email import send_email
from services.analytics import track_event

logger = logging.getLogger(__name__)


async def start_pipeline(url: str, user_id: int | None = None, language: str | None = None, batch_group: str | None = None, clip_duration: int | None = None, source_type: str = "youtube") -> str:
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(PipelineModel).where(PipelineModel.url == url, PipelineModel.user_id == user_id).order_by(PipelineModel.id.desc()).limit(1))
        pipe = result.scalar_one_or_none()
        if pipe and pipe.status in ("done", "error", "downloading", "transcribing", "analyzing", "cutting"):
            return pipe.video_id

    video_id = uuid.uuid4().hex[:12]
    async with AsyncSessionLocal() as db:
        pipe = PipelineModel(video_id=video_id, url=url, user_id=user_id, batch_group=batch_group, source_type=source_type)
        db.add(pipe)
        await db.commit()
    asyncio.create_task(_run_pipeline(video_id, language=language, clip_duration=clip_duration))
    return video_id


async def start_custom_pipeline(url: str, clips: list[dict], user_id: int | None = None, language: str | None = None) -> str:
    video_id = uuid.uuid4().hex[:12]
    async with AsyncSessionLocal() as db:
        pipe = PipelineModel(video_id=video_id, url=url, user_id=user_id, status="customizing")
        db.add(pipe)
        await db.commit()
    asyncio.create_task(_run_pipeline(video_id, custom_clips=clips, language=language))
    return video_id


async def _fire_webhook(pipe: PipelineModel):
    if not pipe.user_id:
        return
    async with AsyncSessionLocal() as db:
        user = await db.get(User, pipe.user_id)
        if not user or not user.webhook_url:
            return
    payload = {
        "event": "pipeline.completed",
        "video_id": pipe.video_id,
        "status": pipe.status,
        "title": pipe.title,
        "clips": [{"index": c.index, "start": c.start, "end": c.end} for c in pipe.clips],
    }
    try:
        async with httpx.AsyncClient(timeout=settings.webhook_timeout_sec) as client:
            await client.post(user.webhook_url, json=payload)
    except Exception:
        logger.warning(f"Webhook failed for {pipe.video_id}")


async def _send_email_notification(pipe: PipelineModel):
    if not pipe.user_id:
        return
    async with AsyncSessionLocal() as db:
        user = await db.get(User, pipe.user_id)
        if not user or not user.email_notifications:
            return
    text = (
        f"Your clips are ready!\n\n"
        f"Video: {pipe.title or pipe.video_id}\n"
        f"Status: {pipe.status}\n"
        f"Clips: {len(pipe.clips)}\n\n"
        f"View them at: {settings.base_url}/clip/{pipe.video_id}/0"
    )
    await send_email(user.email, "Your clips are ready", text)


async def _extract_audio_from_video(video_path: Path, video_id: str) -> Path:
    output_path = settings.downloads_dir / video_id
    output_path.mkdir(parents=True, exist_ok=True)
    audio_file = output_path / "audio.mp3"
    if audio_file.exists():
        return audio_file
    cmd = [
        "ffmpeg", "-i", str(video_path),
        "-vn", "-acodec", "libmp3lame",
        "-y", str(audio_file),
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"Audio extraction failed: {stderr.decode()}")
    return audio_file


async def _run_pipeline(video_id: str, custom_clips: list[dict] | None = None, language: str | None = None, clip_duration: int | None = None):
    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(PipelineModel).where(PipelineModel.video_id == video_id))
            pipe = result.scalar_one()
            url = pipe.url
            source_type = pipe.source_type
            pipe.status = "downloading"; pipe.progress = 10
            await db.commit()

        video_path: Path
        audio_path: Path

        if source_type == "upload":
            video_path = Path(url)
            logger.info(f"[{video_id}] Processing uploaded file: {video_path.name}")
            audio_path = await _extract_audio_from_video(video_path, video_id)
        else:
            logger.info(f"[{video_id}] Downloading audio + video in parallel")
            audio_task = asyncio.create_task(download_audio_track(url, video_id))
            video_task = asyncio.create_task(download_video(url, video_id))
            audio_path = await audio_task
            video_path = await video_task

        logger.info(f"[{video_id}] Audio ready, starting transcription")

        async with AsyncSessionLocal() as db:
            result = await db.execute(select(PipelineModel).where(PipelineModel.video_id == video_id))
            pipe = result.scalar_one()
            pipe.status = "transcribing"; pipe.progress = 30
            await db.commit()

        transcribe_task = asyncio.create_task(asyncio.to_thread(transcribe, audio_path, language))
        if source_type != "upload":
            video_path = await video_task
        segments = await transcribe_task
        logger.info(f"[{video_id}] Got {len(segments)} segments")

        transcript_override = None
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(PipelineModel).where(PipelineModel.video_id == video_id))
            pipe = result.scalar_one()
            if pipe.transcript_override:
                transcript_override = pipe.transcript_override

        use_segments = transcript_override or segments

        prefs, model, num_moments, export_formats, enable_gif = None, None, 1, ["landscape", "vertical"], False
        if custom_clips:
            raw_clips = custom_clips
        else:
            async with AsyncSessionLocal() as db:
                result = await db.execute(select(PipelineModel).where(PipelineModel.video_id == video_id))
                pipe = result.scalar_one()
                if pipe.user_id:
                    user = await db.get(User, pipe.user_id)
                    if user:
                        prefs = user.get_prefs()
                        model = prefs.get("ollama_model")
                        num_moments = prefs.get("num_moments", settings.clip_num_moments)
                        export_formats = prefs.get("export_formats", ["landscape", "vertical"])
                        enable_gif = prefs.get("enable_gif", settings.enable_gif)

            async with AsyncSessionLocal() as db:
                result = await db.execute(select(PipelineModel).where(PipelineModel.video_id == video_id))
                pipe = result.scalar_one()
                pipe.status = "analyzing"; pipe.progress = 60
                await db.commit()

            logger.info(f"[{video_id}] Analyzing up to {num_moments} moments")
            raw_clips = analyze(use_segments, model=model, clip_duration=clip_duration, num_clips=num_moments)
            logger.info(f"[{video_id}] Found {len(raw_clips)} clips")

            title, hashtags = generate_title_hashtags(use_segments, model=model)
            async with AsyncSessionLocal() as db:
                result = await db.execute(select(PipelineModel).where(PipelineModel.video_id == video_id))
                pipe = result.scalar_one()
                pipe.title = title; pipe.hashtags = hashtags
                await db.commit()

        bg_music_path = None
        if not prefs:
            async with AsyncSessionLocal() as db:
                result = await db.execute(select(PipelineModel).where(PipelineModel.video_id == video_id))
                pipe = result.scalar_one()
                if pipe.user_id:
                    user = await db.get(User, pipe.user_id)
                    if user:
                        prefs = user.get_prefs()
        if prefs and prefs.get("background_music") and prefs.get("music_url"):
            out_dir = settings.downloads_dir / video_id
            bg_music_path = await download_audio(prefs["music_url"], out_dir)

        async with AsyncSessionLocal() as db:
            result = await db.execute(select(PipelineModel).where(PipelineModel.video_id == video_id))
            pipe = result.scalar_one()
            pipe.status = "cutting"; pipe.progress = 80
            await db.commit()

        logger.info(f"[{video_id}] Cutting {len(raw_clips)} clips x {len(export_formats)} formats")
        cut_tasks = []
        for i, c in enumerate(raw_clips):
            if "landscape" in export_formats:
                cut_tasks.append(cut_clip(video_path, i, c["start"], c["end"], use_segments, vertical=False, prefs=prefs, bg_music_path=bg_music_path))
            if "vertical" in export_formats:
                cut_tasks.append(cut_clip(video_path, i, c["start"], c["end"], use_segments, vertical=True, prefs=prefs, bg_music_path=bg_music_path))
            if "square" in export_formats:
                cut_tasks.append(cut_clip(video_path, i, c["start"], c["end"], use_segments, square=True, prefs=prefs, bg_music_path=bg_music_path))

        mp4_results = await asyncio.gather(*cut_tasks)

        gif_future = None
        if enable_gif:
            gif_future = asyncio.create_task(asyncio.gather(*[
                export_gif(video_path, i, c["start"], c["end"], prefs=prefs)
                for i, c in enumerate(raw_clips)
            ]))

        r_idx = 0
        results = []
        for i in range(len(raw_clips)):
            for fmt in export_formats:
                results.append(mp4_results[r_idx])
                r_idx += 1
            results.append(None)

        async with AsyncSessionLocal() as db:
            result = await db.execute(select(PipelineModel).where(PipelineModel.video_id == video_id))
            pipe = result.scalar_one()

            for i, c in enumerate(raw_clips):
                r_offset = i * (len(export_formats) + 1)
                kw = {
                    "pipeline_id": pipe.id, "index": i,
                    "start": c["start"], "end": c["end"], "reason": c.get("reason", ""),
                    "name": c.get("name", f"Clip {i+1}"),
                    "landscape_path": None, "vertical_path": None, "square_path": None,
                    "share_code": secrets.token_hex(6),
                }
                for j, fmt in enumerate(export_formats):
                    kw[f"{fmt}_path"] = str(results[r_offset + j])
                db.add(ClipModel(**kw))

            pipe.status = "done"; pipe.progress = 100
            await db.commit()

        logger.info(f"[{video_id}] Done")

        asyncio.create_task(_fire_webhook(pipe))
        asyncio.create_task(_send_email_notification(pipe))
        asyncio.create_task(track_event(pipe.user_id, "pipeline.completed", video_id, {"source_type": pipe.source_type, "clips": len(raw_clips)}))

        if gif_future:
            gif_results = await gif_future
            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(PipelineModel).where(PipelineModel.video_id == video_id).options(
                        selectinload(PipelineModel.clips)
                    )
                )
                pipe = result.scalar_one()
                for i, gif_path in enumerate(gif_results):
                    if i < len(pipe.clips):
                        pipe.clips[i].gif_path = str(gif_path)
                await db.commit()
            logger.info(f"[{video_id}] GIFs ready")
    except Exception as e:
        logger.exception(f"[{video_id}] Error")
        try:
            async with AsyncSessionLocal() as db:
                result = await db.execute(select(PipelineModel).where(PipelineModel.video_id == video_id))
                pipe = result.scalar_one()
                pipe.status = "error"; pipe.error = str(e)
                await db.commit()
        except Exception:
            logger.exception("Failed to save error state")
