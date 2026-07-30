import asyncio
import subprocess
from pathlib import Path
from config import settings


POSITION_MAP = {"top": 8, "middle": 4, "bottom": 2}
QUALITY_MAP = {"720p": "1280x720", "1080p": "1920x1080", "4K": "3840x2160"}

_HW_ACCEL_CHECKED = None


def _detect_hw_accel() -> str | None:
    global _HW_ACCEL_CHECKED
    if _HW_ACCEL_CHECKED is not None:
        return _HW_ACCEL_CHECKED
    if not settings.enable_hw_accel:
        _HW_ACCEL_CHECKED = None
        return None

    candidates = ["h264_nvenc", "h264_vaapi", "h264_qsv"]
    try:
        out = subprocess.run(["ffmpeg", "-encoders"], capture_output=True, text=True, timeout=5).stdout
        for enc in candidates:
            if enc not in out:
                continue
            test = subprocess.run(
                ["ffmpeg", "-hide_banner", "-loglevel", "error",
                 "-f", "lavfi", "-i", "color=c=black:s=64x64:d=1",
                 "-c:v", enc, "-f", "null", "-"],
                capture_output=True, text=True, timeout=10,
            )
            if test.returncode == 0:
                _HW_ACCEL_CHECKED = enc
                return enc
    except Exception:
        pass
    _HW_ACCEL_CHECKED = None
    return None


def _video_codec(prefs: dict | None = None) -> str:
    hw = _detect_hw_accel()
    if hw:
        return hw
    return "libx264"


def _hex_to_ass(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    if len(h) == 6:
        r, g, b = h[0:2], h[2:4], h[4:6]
        return f"&H00{b}{g}{r}"
    return f"&H00{h}"


def _format_ts(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def _make_ass(subtitles: list[dict], clip_start: float, clip_end: float, prefs: dict | None = None) -> str:
    p = prefs or {}
    font = p.get("font_family", "Arial")
    size = p.get("font_size", 18)
    color = _hex_to_ass(p.get("font_color", "#FFFFFF"))
    outline = _hex_to_ass(p.get("outline_color", "#000000"))
    border = p.get("outline_width", 2)
    align = POSITION_MAP.get(p.get("caption_position", "bottom"), 2)

    lines = [
        "[Script Info]", "Title: Clip AI", "ScriptType: v4.00+", "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Caption,{font},{size},{color},&H000000FF,{outline},&H80000000,0,0,0,0,100,100,0,0,1,{border},1,{align},10,10,30,1", "",
        "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    for seg in subtitles:
        start = max(seg["start"] - clip_start, 0)
        end = seg["end"] - clip_start
        if end < 0:
            continue
        start_s = _format_ts(start).replace(".", ":")
        end_s = _format_ts(end).replace(".", ":")
        lines.append(f"Dialogue: 0,{start_s},{end_s},Caption,,0,0,0,,{seg['text'].replace(chr(10), '\\N')}")

    wm = p.get("watermark_text", "").strip()
    if wm:
        dur = _format_ts(clip_end - clip_start).replace(".", ":")
        lines.append(f"Dialogue: 0,0:00:00.000,{dur},Caption,,0,0,0,,{wm.replace(chr(10), '\\N')}")

    return "\n".join(lines)


async def _run_ffmpeg(cmd: list[str]) -> str | None:
    proc = await asyncio.create_subprocess_exec(*cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        return stderr.decode()
    return None


async def download_audio(url: str, output_path: Path) -> Path | None:
    audio_file = output_path / "bg_music.mp3"
    err = await _run_ffmpeg([
        "yt-dlp", "-x", "--audio-format", "mp3", "-o", str(audio_file), url,
    ])
    if err:
        return None
    return audio_file if audio_file.exists() else None


def _detect_silence(audio_path: Path) -> list[tuple[float, float]]:
    cmd = [
        "ffmpeg", "-i", str(audio_path),
        "-af", "silencedetect=noise=-30dB:d=0.5",
        "-f", "null", "-",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    silences = []
    for line in result.stderr.split("\n"):
        if "silence_start" in line:
            start = float(line.split("silence_start: ")[1])
            silences.append((start, 0))
        elif "silence_end" in line:
            parts = line.split("silence_end: ")[1].split(" | ")
            if silences:
                silences[-1] = (silences[-1][0], float(parts[0]))
    return [(s, e) for s, e in silences if e - s > 0.5]


def _remove_silence(subtitles: list[dict], silences: list[tuple[float, float]]) -> list[dict]:
    if not silences:
        return subtitles
    cleaned = []
    for seg in subtitles:
        start, end = seg["start"], seg["end"]
        shift = 0
        for s, e in silences:
            if e < start:
                shift += e - s
            elif s < start:
                shift += min(e, end) - start
        cleaned.append({**seg, "start": start - shift, "end": end - shift})
    return cleaned


async def cut_clip(
    video_path: Path, clip_index: int, clip_start: float, clip_end: float,
    subtitles: list[dict], vertical: bool = False, square: bool = False,
    prefs: dict | None = None, bg_music_path: Path | None = None,
) -> Path:
    output_dir = settings.output_dir / video_path.parent.stem
    output_dir.mkdir(parents=True, exist_ok=True)

    p = prefs or {}
    if vertical:
        suffix = "_vertical"
    elif square:
        suffix = "_square"
    else:
        suffix = ""
    clip_path = output_dir / f"clip_{clip_index:03d}{suffix}.mp4"

    if p.get("remove_silence") and not bg_music_path:
        silences = _detect_silence(video_path)
        subtitles = _remove_silence(subtitles, silences)

    ass_content = _make_ass(subtitles, clip_start, clip_end, prefs)
    ass_path = output_dir / f"clip_{clip_index:03d}{suffix}.ass"
    ass_path.write_text(ass_content, encoding="utf-8")

    vf_parts = []
    if vertical:
        vf_parts.append("crop=ih*9/16:ih")
    elif square:
        vf_parts.append("crop=min(iw,ih):min(iw,ih)")
    vf_parts.append(f"ass={ass_path}")

    quality = p.get("quality", "720p")
    scale = QUALITY_MAP.get(quality, "1280x720")
    vf_parts.append(f"scale={scale}:flags=lanczos")

    codec = _video_codec(p)

    cmd = [
        "ffmpeg", "-y",
        "-ss", _format_ts(clip_start), "-to", _format_ts(clip_end),
        "-i", str(video_path),
    ]

    if bg_music_path:
        cmd += ["-i", str(bg_music_path)]

    vc_args = ["-c:v", codec]
    if codec == "libx264":
        vc_args += ["-preset", "ultrafast", "-crf", "28"]
    elif codec == "h264_nvenc":
        vc_args += ["-preset", "p1", "-cq", "23"]
    elif codec == "h264_vaapi":
        vc_args += ["-preset", "ultrafast", "-qp", "28"]

    cmd += vc_args + ["-vf", ",".join(vf_parts)]

    if bg_music_path:
        vol = p.get("music_volume", 0.15)
        cmd += [
            "-c:a", "aac", "-b:a", "128k",
            "-filter_complex", f"[0:a][1:a]amix=inputs=2:duration=first:weights=1 {vol}[a]",
            "-map", "0:v", "-map", "[a]",
        ]
    else:
        cmd += ["-c:a", "aac", "-b:a", "128k"]

    cmd.append(str(clip_path))
    err = await _run_ffmpeg(cmd)
    if err:
        raise RuntimeError(f"FFmpeg failed: {err}")
    return clip_path


async def export_gif(video_path: Path, clip_index: int, clip_start: float, clip_end: float, prefs: dict | None = None) -> Path:
    output_dir = settings.output_dir / video_path.parent.stem
    output_dir.mkdir(parents=True, exist_ok=True)
    gif_path = output_dir / f"clip_{clip_index:03d}.gif"

    quality = (prefs or {}).get("quality", "720p")
    scale = QUALITY_MAP.get(quality, "1280x720")
    w = scale.split("x")[0]

    palette = output_dir / f"clip_{clip_index:03d}_palette.png"
    err = await _run_ffmpeg([
        "ffmpeg", "-y",
        "-ss", _format_ts(clip_start), "-to", _format_ts(clip_end),
        "-i", str(video_path),
        "-vf", f"fps=10,scale={w}:-1:flags=lanczos,palettegen=stats_mode=diff",
        str(palette),
    ])
    if err:
        raise RuntimeError(f"Palette failed: {err}")

    err = await _run_ffmpeg([
        "ffmpeg", "-y",
        "-ss", _format_ts(clip_start), "-to", _format_ts(clip_end),
        "-i", str(video_path), "-i", str(palette),
        "-lavfi", f"fps=10,scale={w}:-1:flags=lanczos [x]; [x][1:v] paletteuse=dither=bayer",
        str(gif_path),
    ])
    if err:
        raise RuntimeError(f"GIF failed: {err}")

    palette.unlink(missing_ok=True)
    return gif_path
