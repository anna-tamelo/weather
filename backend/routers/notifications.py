from fastapi import APIRouter
from pydantic import BaseModel, EmailStr

from services.notification_store import (
    add_email,
    remove_email,
    list_emails,
)
from services.notifications_email import send_email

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
    await send_email(
        subject="Test email",
        body="Email notifications are working",
        to_emails=await list_emails(),
    )
    return {"status": "sent"}