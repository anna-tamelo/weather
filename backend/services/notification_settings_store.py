from typing import List

from services.supabase import _request, get_user_by_id


DEFAULT_EVENTS = ["forecast_updated"]


async def ensure_notification_settings(user_id: str) -> None:
    resp = await _request(
        "GET",
        "notification_settings",
        params={"user_id": f"eq.{user_id}", "select": "user_id", "limit": "1"},
    )
    if resp.status_code != 200:
        return

    rows = resp.json()
    if rows:
        return

    payload = {
        "user_id": user_id,
        "email_enabled": True,
        "events": DEFAULT_EVENTS,
    }
    await _request("POST", "notification_settings", json_body=payload, prefer_return="minimal")


async def get_emails_for_event(event: str) -> List[str]:
    params = {
        "select": "user_id",
        "email_enabled": "eq.true",
        "events": f'cs.["{event}"]',
    }
    resp = await _request("GET", "notification_settings", params=params)
    if resp.status_code != 200:
        return []

    rows = resp.json() or []
    user_ids = [r["user_id"] for r in rows if r.get("user_id")]
    if not user_ids:
        return []

    in_list = ",".join(user_ids)
    resp2 = await _request(
        "GET",
        "app_users",
        params={"select": "email", "id": f"in.({in_list})"},
    )
    if resp2.status_code != 200:
        return []

    rows2 = resp2.json() or []
    emails = [r["email"] for r in rows2 if r.get("email")]
    return sorted(set(emails))