import os
from email.message import EmailMessage
import aiosmtplib


def _split_emails(value: str | None) -> list[str]:
    if not value:
        return []
    return [x.strip() for x in value.split(";") if x.strip()]


async def send_email(subject: str, text: str, to_emails: list[str]) -> None:
    host = os.getenv("SMTP_HOST")
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER")
    password = os.getenv("SMTP_PASS")
    sender = os.getenv("SMTP_FROM") or user

    if not host or not sender:
        raise RuntimeError("SMTP is not configured: SMTP_HOST/SMTP_FROM missing")

    if not to_emails:
        return

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = ", ".join(to_emails)
    msg["Subject"] = subject
    msg.set_content(text)

    await aiosmtplib.send(
        msg,
        hostname=host,
        port=port,
        username=user,
        password=password,
        start_tls=True,
        timeout=15,
    )