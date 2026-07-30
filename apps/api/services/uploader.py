import uuid
from pathlib import Path
from config import settings


def save_upload(file_bytes: bytes, filename: str) -> tuple[str, Path]:
    video_id = uuid.uuid4().hex[:12]
    upload_dir = settings.upload_dir / video_id
    upload_dir.mkdir(parents=True, exist_ok=True)

    ext = Path(filename).suffix or ".mp4"
    dest = upload_dir / f"source{ext}"
    dest.write_bytes(file_bytes)
    return video_id, dest
