import os
from services.notification_store import list_emails
from services.notifications_email import send_email


async def notify_run(summary_text: str) -> dict:
    if os.getenv("NOTIFICATIONS_ENABLED", "true").lower() in ("0", "false"):
        return {"status": "disabled"}

    emails = await list_emails()

    if not emails:
        fallback = os.getenv("NOTIFY_EMAILS", "")
        emails = [e.strip() for e in fallback.split(";") if e.strip()]

    if not emails:
        return {"status": "no subscribers"}

    await send_email(
        subject=os.getenv("NOTIFY_SUBJECT", "Weather forecast update"),
        body=summary_text,
        to_emails=emails,
    )

    return {"status": "sent", "count": len(emails)}