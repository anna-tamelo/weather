import os
import smtplib
import logging
from email.message import EmailMessage

logger = logging.getLogger("emailer")
logger.setLevel(logging.INFO)

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "")
SMTP_TLS = os.getenv("SMTP_TLS", "true").lower() in ("1", "true", "yes", "y", "on")


def send_email(to_email: str, subject: str, body: str) -> None:
    """
    Very small SMTP sender.
    If SMTP_HOST is not set, it safely does nothing.
    Designed to be run via FastAPI BackgroundTasks.
    """
    if not SMTP_HOST:
        logger.info("SMTP not configured (SMTP_HOST missing) — skipping email send.")
        return
    if not SMTP_FROM:
        logger.warning("SMTP_FROM missing — skipping email send.")
        return

    msg = EmailMessage()
    msg["From"] = SMTP_FROM
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as smtp:
            if SMTP_TLS:
                smtp.starttls()
            if SMTP_USERNAME:
                smtp.login(SMTP_USERNAME, SMTP_PASSWORD)
            smtp.send_message(msg)

        logger.info(f"Email sent to {to_email} subject={subject!r}")
    except Exception as exc:
        logger.exception(f"Failed to send email to {to_email}: {exc}")