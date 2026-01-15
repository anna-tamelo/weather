from typing import List, Any, Dict, Optional
from datetime import datetime, timezone

from services.supabase import _request, get_user_by_id


DEFAULT_EVENTS = ["forecast_updated"]
DEFAULT_SETTINGS: Dict[str, Any] = {
    "email_enabled": True,
    "cadence": "daily",
    "location_label": "Warsaw",
    "location_lat": 52.2297,
    "location_lon": 21.0122,
    "events": DEFAULT_EVENTS,
}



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
        **DEFAULT_SETTINGS
    }
    await _request("POST", "notification_settings", json_body=payload, prefer_return="minimal")

async def get_notification_settings(user_id: str) -> Optional[Dict[str, Any]]:
    await ensure_notification_settings(user_id)

    resp = await _request(
        "GET",
        "notification_settings",
        params={"user_id": f"eq.{user_id}", "select": "*", "limit": "1"},
    )
    if resp.status_code != 200:
        return None

    rows = resp.json() or []
    return rows[0] if rows else None


async def upsert_notification_settings(user_id: str, patch: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    payload = {"user_id": user_id, **(patch or {})}
    payload["user_id"] = user_id

    resp = await _request(
        "POST",
        "notification_settings",
        params=None,
        json_body=payload,
        prefer_return="representation, resolution=merge-duplicates",
    )

    if resp.status_code not in (200, 201):
        raise RuntimeError("UPSERT failed:", resp.status_code, resp.text)

    rows = resp.json() or []
    if not rows:
        raise RuntimeError("Supabase upsert returned empty body", resp.status_code, resp.text)
    return rows[0]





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

async def list_settings_for_event(event: str) -> List[Dict[str, Any]]:

    params = {
        "select": "user_id,email_enabled,events,cadence,location_label,location_lat,location_lon,last_sent_at",
        "email_enabled": "eq.true",
        "events": f'cs.["{event}"]',
    }
    resp = await _request("GET", "notification_settings", params=params)
    if resp.status_code != 200:
        return []
    return resp.json() or []


async def mark_notification_sent(user_id: str, sent_at: Optional[datetime] = None) -> bool:
    if sent_at is None:
        sent_at = datetime.now(timezone.utc)

    resp = await _request(
        "PATCH",
        "notification_settings",
        params={"user_id": f"eq.{user_id}"},
        json_body={"last_sent_at": sent_at.isoformat()},
        prefer_return="minimal",
    )
    return resp.status_code in (200, 204)