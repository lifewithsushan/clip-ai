from pathlib import Path
from faster_whisper import WhisperModel
from config import settings

_model = None


def _get_model():
    global _model
    if _model is None:
        _model = WhisperModel(settings.whisper_model, device=settings.whisper_device, download_root=str(settings.models_dir))
    return _model


def transcribe(audio_path: Path, language: str | None = None) -> list[dict]:
    model = _get_model()
    kw = {"language": language} if language else {}
    segments, _ = model.transcribe(str(audio_path), **kw)
    return [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in segments]
