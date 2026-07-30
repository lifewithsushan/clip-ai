import asyncio
import os
import hashlib
import json
import subprocess
from pathlib import Path
from config import settings

CACHE_FILE = settings.downloads_dir / ".url_cache.json"
COOKIES_FILE = os.path.expanduser(settings.cookies_file) if settings.cookies_file else None


def _url_cache_key(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def _load_cache() -> dict:
    if CACHE_FILE.exists():
        try:
            return json.loads(CACHE_FILE.read_text())
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def _save_cache(cache: dict):
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(json.dumps(cache))


async def _resolve_cached(url: str, video_id: str) -> Path | None:
    cache = _load_cache()
    key = _url_cache_key(url)
    if key in cache:
        cached_id = cache[key]
        cached_path = settings.downloads_dir / cached_id / "video.mp4"
        if cached_path.exists():
            out_dir = settings.downloads_dir / video_id
            out_dir.mkdir(parents=True, exist_ok=True)
            link = out_dir / "video.mp4"
            if not link.exists():
                os.symlink(cached_path, link)
            return cached_path
    return None


def _update_cache(url: str, video_id: str):
    cache = _load_cache()
    cache[_url_cache_key(url)] = video_id
    _save_cache(cache)


def _deno_path() -> str | None:
    for p in [os.path.expanduser("~/.deno/bin"), "/usr/local/bin", "/usr/bin"]:
        candidate = os.path.join(p, "deno")
        if os.path.isfile(candidate):
            return p
    return None


async def download_video(url: str, video_id: str) -> Path:
    cached = await _resolve_cached(url, video_id)
    if cached:
        return cached

    output_path = settings.downloads_dir / video_id
    output_path.mkdir(parents=True, exist_ok=True)

    video_file = output_path / "video.mp4"

    if video_file.exists():
        return video_file

    cmd = [
        "yt-dlp",
        "-f", "bestvideo+bestaudio/best",
        "--output", str(output_path / "video.%(ext)s"),
        "--merge-output-format", "mp4",
        "--extractor-retries", "3",
        "--retries", "10",
        "--fragment-retries", "10",
        "--remote-components", "ejs:github",
    ]

    if _deno_path():
        cmd.extend(["--js-runtimes", "deno"])

    if COOKIES_FILE and os.path.isfile(COOKIES_FILE):
        cmd.extend(["--cookies", COOKIES_FILE])

    cmd.append(url)

    env = os.environ.copy()
    deno_dir = _deno_path()
    if deno_dir:
        env["PATH"] = f"{deno_dir}:{env['PATH']}"

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )
    _, stderr = await proc.communicate()

    if proc.returncode != 0:
        raise RuntimeError(f"yt-dlp failed: {stderr.decode()}")

    _update_cache(url, video_id)
    return video_file


async def download_audio_track(url: str, video_id: str) -> Path:
    output_path = settings.downloads_dir / video_id
    output_path.mkdir(parents=True, exist_ok=True)

    audio_file = output_path / "audio.mp3"

    if audio_file.exists():
        return audio_file

    cmd = [
        "yt-dlp",
        "-x", "--audio-format", "mp3",
        "--output", str(output_path / "audio.%(ext)s"),
        "--extractor-retries", "3",
        "--retries", "10",
        "--fragment-retries", "10",
        "--remote-components", "ejs:github",
    ]

    if _deno_path():
        cmd.extend(["--js-runtimes", "deno"])

    if COOKIES_FILE and os.path.isfile(COOKIES_FILE):
        cmd.extend(["--cookies", COOKIES_FILE])

    cmd.append(url)

    env = os.environ.copy()
    deno_dir = _deno_path()
    if deno_dir:
        env["PATH"] = f"{deno_dir}:{env['PATH']}"

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )
    _, stderr = await proc.communicate()

    if proc.returncode != 0:
        raise RuntimeError(f"yt-dlp audio download failed: {stderr.decode()}")

    return audio_file
