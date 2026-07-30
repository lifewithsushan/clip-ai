from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import User, DEFAULT_PREFS
from auth import require_user

router = APIRouter()


class PreferencesUpdate(BaseModel):
    font_family: str | None = None
    font_size: int | None = None
    font_color: str | None = None
    outline_color: str | None = None
    outline_width: int | None = None
    caption_position: str | None = None
    watermark_text: str | None = None
    language: str | None = None
    quality: str | None = None
    ollama_model: str | None = None
    background_music: bool | None = None
    music_url: str | None = None
    music_volume: float | None = None
    remove_silence: bool | None = None
    active_template: str | None = None


class TemplateSave(BaseModel):
    name: str
    prefs: dict


@router.get("/")
async def get_settings(user: User = Depends(require_user)):
    return user.get_prefs()


@router.put("/")
async def update_settings(prefs: PreferencesUpdate, user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    current = user.get_prefs()
    update = prefs.model_dump(exclude_none=True)
    current.update(update)
    user.preferences = current
    await db.commit()
    return current


@router.get("/templates")
async def get_templates(user: User = Depends(require_user)):
    return user.templates or []


@router.post("/templates")
async def save_template(t: TemplateSave, user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    tmpls = user.templates or []
    tmpls.append({"name": t.name, "prefs": t.prefs})
    user.templates = tmpls
    await db.commit()
    return tmpls


@router.delete("/templates/{name}")
async def delete_template(name: str, user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    tmpls = user.templates or []
    user.templates = [t for t in tmpls if t.get("name") != name]
    await db.commit()
    return user.templates


@router.post("/templates/apply")
async def apply_template(body: dict, user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    name = body.get("name")
    if not name:
        raise HTTPException(400, "Template name required")
    tmpls = user.templates or []
    found = next((t for t in tmpls if t.get("name") == name), None)
    if not found:
        raise HTTPException(404, "Template not found")
    current = user.get_prefs()
    current.update(found.get("prefs", {}))
    user.preferences = current
    await db.commit()
    return current
