import asyncio
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager

from config import settings
from database import engine
from models import Base
from routers import clips, auth, pipelines, settings as settings_router, publish, share, webhooks
from services.cleanup import cleanup_old_pipelines
from middleware import RateLimitMiddleware

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created")
    task = asyncio.create_task(cleanup_old_pipelines())
    yield
    task.cancel()


app = FastAPI(title="Clip AI", version="0.2.0", lifespan=lifespan)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.add_middleware(RateLimitMiddleware)

app.mount("/output", StaticFiles(directory=str(settings.output_dir)), name="output")

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(clips.router, prefix="/api/clips", tags=["clips"])
app.include_router(pipelines.router, prefix="/api/pipelines", tags=["pipelines"])
app.include_router(settings_router.router, prefix="/api/settings", tags=["settings"])
app.include_router(publish.router, prefix="/api/publish", tags=["publish"])
app.include_router(share.router, prefix="/api/share", tags=["share"])
app.include_router(webhooks.router, prefix="/api/webhooks", tags=["webhooks"])


@app.get("/api/health")
def health():
    return {"status": "ok"}
