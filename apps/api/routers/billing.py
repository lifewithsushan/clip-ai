import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from database import get_db, AsyncSessionLocal
from models import User
from auth import require_user
from config import settings

router = APIRouter()


class StripeSessionResponse(BaseModel):
    url: str


@router.post("/create-checkout-session", response_model=StripeSessionResponse)
async def create_checkout_session(user: User = Depends(require_user)):
    if not settings.stripe_secret_key:
        raise HTTPException(501, "Stripe not configured")
    stripe.api_key = settings.stripe_secret_key

    price_id = settings.stripe_price_id or settings.stripe_price_pro_monthly
    if not price_id:
        raise HTTPException(501, "No Stripe price ID configured")

    session = stripe.checkout.Session.create(
        mode="subscription",
        payment_method_types=["card"],
        line_items=[{"price": price_id, "quantity": 1}],
        success_url=f"{settings.base_url}/settings?upgrade=success",
        cancel_url=f"{settings.base_url}/settings?upgrade=cancel",
        metadata={"user_id": str(user.id)},
        client_reference_id=str(user.id),
    )
    return {"url": session.url}


@router.post("/create-portal-session", response_model=StripeSessionResponse)
async def create_portal_session(user: User = Depends(require_user)):
    if not settings.stripe_secret_key:
        raise HTTPException(501, "Stripe not configured")
    stripe.api_key = settings.stripe_secret_key

    if not user.stripe_customer_id:
        raise HTTPException(400, "No Stripe customer found")

    session = stripe.billing_portal.Session.create(
        customer=user.stripe_customer_id,
        return_url=f"{settings.base_url}/settings",
    )
    return {"url": session.url}


@router.post("/webhook")
async def stripe_webhook(request: Request):
    if not settings.stripe_secret_key:
        raise HTTPException(501, "Stripe not configured")
    stripe.api_key = settings.stripe_secret_key

    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")

    try:
        event = stripe.Webhook.construct_event(payload, sig, settings.stripe_webhook_secret)
    except (ValueError, stripe.error.SignatureVerificationError):
        raise HTTPException(400, "Invalid webhook signature")

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        user_id = int(session.get("metadata", {}).get("user_id", 0) or session.get("client_reference_id", 0))
        customer_id = session.get("customer")
        subscription_id = session.get("subscription")

        if user_id:
            async with AsyncSessionLocal() as db:
                user = await db.get(User, user_id)
                if user:
                    user.stripe_customer_id = customer_id
                    user.stripe_subscription_id = subscription_id
                    user.stripe_subscription_status = "active"
                    user.is_pro = 1
                    await db.commit()

    elif event["type"] == "customer.subscription.updated":
        sub = event["data"]["object"]
        customer_id = sub.get("customer")
        status = sub.get("status")
        async with AsyncSessionLocal() as db:
            user = (await db.execute(
                __import__("sqlalchemy").select(User).where(User.stripe_customer_id == customer_id)
            )).scalar_one_or_none()
            if user:
                user.stripe_subscription_status = status
                user.is_pro = 1 if status == "active" else 0
                await db.commit()

    elif event["type"] == "customer.subscription.deleted":
        sub = event["data"]["object"]
        customer_id = sub.get("customer")
        async with AsyncSessionLocal() as db:
            user = (await db.execute(
                __import__("sqlalchemy").select(User).where(User.stripe_customer_id == customer_id)
            )).scalar_one_or_none()
            if user:
                user.stripe_subscription_status = "canceled"
                user.is_pro = 0
                await db.commit()

    return {"status": "ok"}
