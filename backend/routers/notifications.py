from fastapi import APIRouter
from pydantic import BaseModel, EmailStr

from services.notification_store import (
    add_email,
    remove_email,
    list_emails,
)
from services.notifications_email import send_email
from services.notifications_dispatcher import notify_event
from services.notification_settings_store import get_emails_for_event

router = APIRouter(prefix="/notifications", tags=["notifications"])


class EmailRequest(BaseModel):
    email: EmailStr


@router.get("/email/subscribers")
async def subscribers():
    return {"emails": await list_emails()}


@router.post("/email/subscribe")
async def subscribe(req: EmailRequest):
    return {"emails": await add_email(req.email)}


@router.post("/email/unsubscribe")
async def unsubscribe(req: EmailRequest):
    return {"emails": await remove_email(req.email)}


@router.post("/email/test")
async def test_email():
    return await notify_event(
        event="forecast_updated",
        subject="TEST: forecast_updated",
        body="this is a test email for the forecast_updated event.",
    )


@router.get("/debug/recipients")
async def debug_recipients(event: str = "forecast_updated"):
    emails = await get_emails_for_event(event)
    return {
        "event": event,
        "count": len(emails),
        "emails": emails,
    }