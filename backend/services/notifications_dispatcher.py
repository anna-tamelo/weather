import os
from services.notification_store import list_emails
from services.notifications_email import send_email
from services.notification_settings_store import get_emails_for_event

async def notify_event(event: str, subject: str, body: str) -> dict:
    if os.getenv("NOTIFICATIONS_ENABLED", "true").lower() in ("0", "false", "no", "off"):
        return {"status": "disabled"}

    emails = await get_emails_for_event(event)
    if not emails:
        return {"status": "no recipients", "event": event}

    await send_email(subject=subject, body=body, to_emails=emails)

    return {"status": "sent", "event": event, "count": len(emails)}