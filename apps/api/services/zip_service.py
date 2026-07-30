import zipfile
import io
from pathlib import Path


def create_clips_zip(clip_paths: list[str]) -> io.BytesIO:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in clip_paths:
            p = Path(path)
            if p.exists():
                zf.write(p, p.name)
    buf.seek(0)
    return buf
