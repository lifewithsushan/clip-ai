from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import User
from auth import require_user

router = APIRouter()


class WebhookRequest(BaseModel):
    url: str


@router.put("/")
async def set_webhook(req: WebhookRequest, user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    user.webhook_url = req.url
    await db.commit()
    return {"status": "ok"}


@router.delete("/")
async def delete_webhook(user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    user.webhook_url = None
    await db.commit()
    return {"status": "ok"}


@router.get("/")
async def get_webhook(user: User = Depends(require_user)):
    return {"url": user.webhook_url or ""}
