import json
import re
import httpx
from config import settings


CLIP_PROMPT = """Pick the {num_clips} best clip-worthy moments from a transcript.

Rules:
- Find the {num_clips} most engaging, viral-worthy moments
- Each clip must be {min_sec}–{max_sec} seconds long
- Start where the hook begins, end after the payoff
- Return ONLY JSON with a "clips" array: {{"clips": [{{"start": NUM, "end": NUM, "reason": "..."}}]}}
- If nothing is interesting, return {{"clips": []}}

Example: {{"clips": [{{"start": 12.5, "end": 42.0, "reason": "Powerful storytelling hook"}}, {{"start": 85.0, "end": 115.0, "reason": "Great punchline"}}]}}"""

TITLE_PROMPT = """Generate a short title and 3-5 hashtags from this transcript.

Return ONLY JSON: {{"title": "short title here", "hashtags": ["#tag1", "#tag2", "#tag3"]}}"""


def build_transcript_text(segments: list[dict]) -> str:
    return "\n".join(f"[{s['start']:.1f} - {s['end']:.1f}] {s['text']}" for s in segments)


def _find_best_segment(segments: list[dict], max_sec: int | None = None) -> list[dict]:
    if not segments:
        return []
    max_dur = max_sec or settings.clip_max_duration
    total = segments[-1]["end"] - segments[0]["start"]
    if total <= max_dur:
        return [{"start": segments[0]["start"], "end": segments[-1]["end"], "reason": "Best moment"}]
    scored = [(len(s["text"].split()) / max(s["end"] - s["start"], 0.1), s) for s in segments]
    scored.sort(key=lambda x: -x[0])
    top = scored[0][1]
    end = min(top["start"] + max_dur, segments[-1]["end"])
    return [{"start": round(top["start"], 1), "end": round(end, 1), "reason": "Most engaging moment"}]


def _call_ollama(system: str, prompt: str, model: str | None = None) -> str | None:
    try:
        resp = httpx.post(
            f"{settings.ollama_base_url}/api/generate",
            json={"model": model or settings.ollama_model, "system": system, "prompt": prompt, "stream": False, "format": "json"},
            timeout=settings.ollama_timeout,
        )
        resp.raise_for_status()
        return resp.json()["response"]
    except (httpx.TimeoutException, httpx.RequestError, KeyError, ValueError):
        return None


def _extract_json(raw: str):
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{[^{}]*\}", raw)
        return json.loads(m.group(0)) if m else None


def analyze(segments: list[dict], model: str | None = None, clip_duration: int | None = None, num_clips: int = 1) -> list[dict]:
    if not segments:
        return []

    min_sec = clip_duration if clip_duration else settings.clip_min_duration
    max_sec = clip_duration if clip_duration else settings.clip_max_duration

    txt = build_transcript_text(segments)
    prompt = CLIP_PROMPT.format(num_clips=num_clips, min_sec=min_sec, max_sec=max_sec)
    raw = _call_ollama(prompt, txt, model)
    if not raw:
        return _find_best_segment(segments, max_sec=max_sec)

    data = _extract_json(raw)
    if isinstance(data, dict):
        if "clips" in data and isinstance(data["clips"], list) and data["clips"]:
            clips = []
            for c in data["clips"][:num_clips]:
                if "start" in c and "end" in c:
                    s, e = float(c["start"]), float(c["end"])
                    if e - s >= settings.clip_min_duration:
                        clips.append({"start": s, "end": e, "reason": c.get("reason", "Best moment")})
            if clips:
                return clips
        if "start" in data and "end" in data:
            s, e = float(data["start"]), float(data["end"])
            if e - s >= settings.clip_min_duration:
                return [{"start": s, "end": e, "reason": data.get("reason", "Best moment")}]
        for k in ("segments", "moments", "results", "highlights"):
            items = data.get(k, [])
            if isinstance(items, list) and items:
                clips = []
                for c in items[:num_clips]:
                    if "start" in c and "end" in c:
                        clips.append({"start": float(c["start"]), "end": float(c["end"]), "reason": c.get("reason", "Best moment")})
                if clips:
                    return clips
    return _find_best_segment(segments, max_sec=max_sec)


def generate_title_hashtags(segments: list[dict], model: str | None = None) -> tuple[str, str]:
    txt = build_transcript_text(segments)
    raw = _call_ollama(TITLE_PROMPT, txt, model)
    if not raw:
        return "", ""
    data = _extract_json(raw)
    if isinstance(data, dict):
        title = data.get("title", "")
        tags = data.get("hashtags", [])
        if isinstance(tags, list):
            return title, " ".join(tags)
    return "", ""
