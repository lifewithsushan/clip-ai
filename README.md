# Clip AI

AI-powered video clipping tool. Paste a YouTube URL — AI finds the best moments and creates landscape + vertical (9:16) clips with subtitles.

## Quick Start

### Prerequisites
- [Docker](https://docs.docker.com/engine/install/) + [Docker Compose](https://docs.docker.com/compose/install/)
- NVIDIA GPU with [nvidia-container-toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) (optional, for GPU acceleration)

### Run

```bash
docker compose up -d
```

This starts:
- **Ollama** (AI model server on port 11434)
- **API** (FastAPI backend on port 8000)
- **Web** (Next.js frontend on port 3000)

Navigate to **http://localhost:3000**, sign up, paste a YouTube URL, and click "Clip".

### Environment Variables

Copy `apps/api/.env.example` to `apps/api/.env` and customize:

| Variable | Default | Description |
|---|---|---|
| `JWT_SECRET` | `change-me` | Secret for JWT tokens — **change in production** |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `llama3.2:latest` | Model for clip analysis |
| `WHISPER_MODEL` | `base` | Whisper model size (base/small/medium/large) |
| `WHISPER_DEVICE` | `cpu` | Whisper device (cpu or cuda) |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated allowed origins |
| `MAX_CLIPS` | `10` | Maximum clips per video |
| `CLIP_MIN_DURATION` | `20` | Minimum clip duration (seconds) |
| `CLIP_MAX_DURATION` | `60` | Maximum clip duration (seconds) |

## Architecture

```
                   ┌─────────────────────┐
                   │   Next.js Frontend   │  :3000
                   └──────────┬──────────┘
                              │ HTTP
                   ┌──────────▼──────────┐
                   │  FastAPI Backend     │  :8000
                   │  ─────────────────  │
                   │  Auth · Pipelines   │
                   │  yt-dlp · Whisper   │
                   │  FFmpeg · Ollama    │
                   └──────────┬──────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
  ┌─────▼─────┐       ┌──────▼──────┐       ┌──────▼──────┐
  │  SQLite   │       │   Ollama    │       │  Downloads  │
  │ (persist) │       │  (LLM)      │       │  + Output   │
  └───────────┘       └─────────────┘       └─────────────┘
```

### Pipeline Stages
1. **Downloading** — yt-dlp downloads the video
2. **Transcribing** — faster-whisper transcribes audio to text
3. **Analyzing** — Ollama LLM identifies the best clip moments
4. **Cutting** — FFmpeg creates landscape + vertical clips with subtitles
5. **Done** — Clips ready with SRT/ASS subtitles

## Manual Setup (without Docker)

### Backend

```bash
cd apps/api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

Requires: Python 3.11+, ffmpeg, yt-dlp, Ollama running on localhost:11434.

### Frontend

```bash
cd apps/web
npm install
npm run dev
```

## API

### Auth

```bash
# Sign up
curl -X POST http://localhost:8000/api/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"secret"}'

# Login
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"secret"}'
```

### Clips

```bash
# Start a clip pipeline
curl -X POST http://localhost:8000/api/clips/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{"url":"https://youtube.com/watch?v=..."}'

# Poll for status
curl http://localhost:8000/api/clips/<video_id> \
  -H "Authorization: Bearer <token>"
```

### API Keys

Get your API key from the Settings page or `/api/auth/me`. Use it as a bearer token for programmatic access.

## License

MIT
