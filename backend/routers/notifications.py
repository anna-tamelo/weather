import os
from fastapi import APIRouter, HTTPException
from services.notifications_email import send_email

router = APIRouter(prefix="/notifications", tags=["notifications"])

@router.post("/email/test")
async def email_test():
    try:
        to = os.getenv("TEST_EMAIL_TO", "").strip()
        if not to:
            raise HTTPException(
                status_code=400,
                detail="TEST_EMAIL_TO is empty. Set it in .env / docker-compose.",
            )

        await send_email(
            subject="ZPRP: test",
            text="If you got this SMTP works.",
            to_emails=[to],
        )
        return {"status": "ok", "sent_to": [to]}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))