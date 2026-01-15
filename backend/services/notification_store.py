import json
import os
from typing import List

STORE_PATH = os.getenv(
    "NOTIFICATIONS_STORE_PATH",
    os.path.join(os.path.dirname(__file__), "..", "notification_emails.json"),
)


def _read() -> List[str]:
    if not os.path.exists(STORE_PATH):
        return []
    with open(STORE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _write(emails: List[str]) -> None:
    with open(STORE_PATH, "w", encoding="utf-8") as f:
        json.dump(sorted(set(emails)), f, indent=2)


async def list_emails() -> List[str]:
    return _read()


async def add_email(email: str) -> List[str]:
    emails = _read()
    if email not in emails:
        emails.append(email)
        _write(emails)
    return emails


async def remove_email(email: str) -> List[str]:
    emails = [e for e in _read() if e != email]
    _write(emails)
    return emails