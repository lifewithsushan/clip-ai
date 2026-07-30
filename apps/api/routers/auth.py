from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from auth import hash_password, verify_password, create_token, generate_api_key, require_user
from models import User
from config import settings

router = APIRouter()


class SignupRequest(BaseModel):
    email: str
    password: str
    display_name: str = ""


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/signup")
async def signup(req: SignupRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == req.email))
    if result.scalar_one_or_none():
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(
        email=req.email,
        display_name=req.display_name or req.email.split("@")[0],
        hashed_password=hash_password(req.password),
        api_key=generate_api_key(),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return {
        "token": create_token(user.id),
        "api_key": user.api_key,
        "user": {"id": user.id, "email": user.email, "display_name": user.display_name},
    }


@router.post("/login")
async def login(req: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == req.email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(req.password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    return {
        "token": create_token(user.id),
        "api_key": user.api_key,
        "user": {"id": user.id, "email": user.email, "display_name": user.display_name},
    }


@router.get("/me")
async def me(user: User = Depends(require_user)):
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "api_key": user.api_key,
        "is_pro": bool(user.is_pro),
    }


@router.post("/rotate-key")
async def rotate_api_key(user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    user.api_key = generate_api_key()
    await db.commit()
    return {"api_key": user.api_key}


@router.get("/notifications")
async def get_notifications(user: User = Depends(require_user)):
    return {"email_notifications": bool(user.email_notifications)}


@router.put("/notifications")
async def update_notifications(body: dict, user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    user.email_notifications = 1 if body.get("email_notifications") else 0
    await db.commit()
    return {"email_notifications": bool(user.email_notifications)}


@router.get("/usage")
async def get_usage(user: User = Depends(require_user), db: AsyncSession = Depends(get_db)):
    today = datetime.utcnow().strftime("%Y-%m-%d")
    if user.daily_usage_date != today:
        user.daily_usage = 0
        user.daily_usage_date = today
        await db.commit()
    quota = settings.pro_quota_per_day if user.is_pro else settings.free_quota_per_day
    return {
        "used": user.daily_usage or 0,
        "quota": quota,
        "is_pro": bool(user.is_pro),
    }
