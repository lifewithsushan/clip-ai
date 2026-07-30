import time
from datetime import datetime
from collections import defaultdict
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from jose import jwt
from sqlalchemy import select

from config import settings
from database import AsyncSessionLocal
from models import User

_rate_store: dict[str, list[float]] = defaultdict(list)


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if not request.url.path.startswith("/api/") or request.method == "GET":
            return await call_next(request)

        now = time.time()
        minute_ago = now - 60
        day_ago = now - 86400

        user_id = None
        auth = request.headers.get("authorization", "")
        if auth.startswith("Bearer "):
            token = auth[7:]
            try:
                payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
                user_id = int(payload["sub"])
            except Exception:
                async with AsyncSessionLocal() as db:
                    result = await db.execute(select(User).where(User.api_key == token, User.is_active == 1))
                    u = result.scalar_one_or_none()
                    if u:
                        user_id = u.id

        key = str(user_id or request.client.host if request.client else "unknown")

        _rate_store[key] = [t for t in _rate_store[key] if t > minute_ago]
        if len(_rate_store[key]) >= settings.rate_limit_per_minute:
            raise HTTPException(429, "Rate limit exceeded (per minute)")

        day_counts = [t for t in _rate_store[key] if t > day_ago]
        if user_id:
            async with AsyncSessionLocal() as db:
                u = await db.get(User, user_id)
                if u:
                    today = datetime.utcnow().strftime("%Y-%m-%d")
                    if u.daily_usage_date != today:
                        u.daily_usage = 0
                        u.daily_usage_date = today
                        await db.commit()
                    quota = settings.pro_quota_per_day if u.is_pro else settings.free_quota_per_day
                    if u.daily_usage >= quota:
                        raise HTTPException(429, f"Daily quota exceeded ({quota} clips/day)")
        elif len(day_counts) >= settings.rate_limit_per_day:
            raise HTTPException(429, "Rate limit exceeded (per day)")

        _rate_store[key].append(now)

        response = await call_next(request)
        return response
