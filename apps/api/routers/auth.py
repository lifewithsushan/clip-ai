from datetime import datetime
import secrets
import httpx
from urllib.parse import urlencode
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from auth import hash_password, verify_password, create_token, generate_api_key, require_user
from models import User
from config import settings

router = APIRouter()

_google_states: dict[str, datetime] = {}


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


@router.get("/google")
async def google_login_url():
    if not settings.google_oauth_client_id:
        raise HTTPException(501, "Google OAuth not configured")
    state = secrets.token_urlsafe(32)
    _google_states[state] = datetime.utcnow()
    params = {
        "client_id": settings.google_oauth_client_id,
        "redirect_uri": settings.google_oauth_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    return {"url": f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"}


@router.get("/google/callback")
async def google_callback(code: str, state: str, db: AsyncSession = Depends(get_db)):
    if state not in _google_states:
        raise HTTPException(400, "Invalid OAuth state")
    created = _google_states.pop(state)
    if (datetime.utcnow() - created).total_seconds() > 600:
        raise HTTPException(400, "OAuth state expired")

    if not settings.google_oauth_client_id:
        raise HTTPException(501, "Google OAuth not configured")

    token_resp = await httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": code,
            "client_id": settings.google_oauth_client_id,
            "client_secret": settings.google_oauth_client_secret,
            "redirect_uri": settings.google_oauth_redirect_uri,
            "grant_type": "authorization_code",
        },
        timeout=15,
    )
    if token_resp.status_code != 200:
        raise HTTPException(400, "Failed to exchange Google code")
    access_token = token_resp.json()["access_token"]

    info_resp = await httpx.get(
        "https://openidconnect.googleapis.com/v1/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=15,
    )
    if info_resp.status_code != 200:
        raise HTTPException(400, "Failed to fetch Google profile")
    info = info_resp.json()

    email = info.get("email", "")
    if not email:
        raise HTTPException(400, "Google account has no email")

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user:
        user = User(
            email=email,
            display_name=info.get("name", ""),
            hashed_password=hash_password(secrets.token_urlsafe(24)),
            api_key=generate_api_key(),
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

    frontend_origin = settings.cors_origins.split(",")[0].strip()
    token = create_token(user.id)
    return RedirectResponse(url=f"{frontend_origin}/login?google_token={token}")
