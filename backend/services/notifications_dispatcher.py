import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from config import settings
from services.notification_settings_store import list_settings_for_event, mark_notification_sent
from services.supabase import _request
from services.notifications_email import send_email

from services.user_location_forecast import get_or_compute_forecast_for_location

logger = logging.getLogger("notification_dispatcher")


def _parse_dt(x: Optional[str]) -> Optional[datetime]:
    if not x:
        return None
    try:
        return datetime.fromisoformat(x.replace("Z", "+00:00"))
    except Exception:
        return None


def _is_due(cadence: str, last_sent_at: Optional[str], now: datetime) -> bool:
    last = _parse_dt(last_sent_at)
    if last is None:
        return True

    cadence = (cadence or "daily").lower()

    if cadence == "hourly":
        return now - last >= timedelta(hours=1)
    if cadence == "weekly":
        return now - last >= timedelta(days=7)
    return now - last >= timedelta(days=1)


async def _get_emails_map(user_ids: List[str]) -> Dict[str, str]:
    user_ids = [u for u in user_ids if u]
    if not user_ids:
        return {}

    in_list = ",".join(user_ids)
    resp = await _request(
        "GET",
        "app_users",
        params={"select": "id,email", "id": f"in.({in_list})"},
    )
    if resp.status_code != 200:
        logger.error("Failed to fetch app_users emails: %s %s", resp.status_code, resp.text)
        return {}

    rows = resp.json() or []
    return {r["id"]: r["email"] for r in rows if r.get("id") and r.get("email")}


def _format_email(location_label: str, forecast: Dict[str, Any]) -> tuple[str, str]:
    subject = f"Weather update: {location_label}"

    lines = [f"Weather update for {location_label}", ""]
    days = forecast.get("calibrated") or []

    for d in days[:3]:
        date = d.get("date", "unknown date")
        tmin = d.get("t_min")
        tmax = d.get("t_max")
        pr = d.get("precipitation")
        wind = d.get("wind_speed")
        lines.append(f"{date}: min {tmin}°C, max {tmax}°C, precip {pr} mm, wind {wind} m/s")

    lines.append("")
    lines.append("You can change notification settings in the Settings page.")
    return subject, "\n".join(lines)


async def send_due_notifications() -> Dict[str, Any]:
    if str(getattr(settings, "NOTIFICATIONS_ENABLED", "true")).lower() in ("0", "false", "no", "off"):
        return {"status": "disabled"}

    now = datetime.now(timezone.utc)

    rows = await list_settings_for_event("forecast_updated")
    if not rows:
        return {"status": "no recipients", "sent": 0, "failed": 0}

    due = [r for r in rows if _is_due(r.get("cadence", "daily"), r.get("last_sent_at"), now)]
    if not due:
        return {"status": "none due", "sent": 0, "failed": 0}

    emails_map = await _get_emails_map([r.get("user_id") for r in due])

    sent = 0
    failed = 0

    for r in due:
        user_id = r.get("user_id")
        email = emails_map.get(user_id)
        if not user_id or not email:
            failed += 1
            continue

        label = r.get("location_label") or "Your location"
        lat = float(r.get("location_lat") or 0.0)
        lon = float(r.get("location_lon") or 0.0)

        try:
            forecast = await get_or_compute_forecast_for_location(lat, lon, days=settings.FORECAST_DAYS)
            subject, body = _format_email(label, forecast)
            await send_email(subject=subject, body=body, to_emails=[email])

            await mark_notification_sent(user_id, sent_at=now)
            sent += 1
        except Exception as e:
            logger.exception("Failed to notify user_id=%s: %s", user_id, e)
            failed += 1

    return {"status": "ok", "sent": sent, "failed": failed}