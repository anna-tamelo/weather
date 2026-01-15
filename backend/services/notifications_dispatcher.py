import logging
from datetime import datetime, timedelta, timezone
from datetime import date as _date
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from config import settings
from services.notification_settings_store import list_settings_for_event, mark_notification_sent
from services.supabase import _request
from services.notifications_email import send_email

from services.user_location_forecast import get_or_compute_forecast_for_location

logger = logging.getLogger("notification_dispatcher")

_models_loaded = False

def _ensure_calibration_models_loaded() -> None:
    global _models_loaded
    if _models_loaded:
        return

    from services.calibration import load_models  # local import to avoid import cycles
    load_models()
    _models_loaded = True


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

def _fmt(x: Any, ndigits: int = 1) -> str:
    try:
        return f"{float(x):.{ndigits}f}"
    except Exception:
        return str(x)

def _future_days(days: List[Dict[str, Any]], limit: int=3) -> List[Dict[str, Any]]:
    if not isinstance(days, list) or not days:
        return []
    today = datetime.now(timezone.utc).date()

    def parse_day(v) -> Optional[_date]:
        v = d.get("date")
        if v is None:
            return None
        if isinstance(v, _date) and not isinstance(v, datetime):
            return v
        if isinstance(v, datetime):
            return v.date()
        try:
            s = str(v)
            s10 = s[:10]
            return _date.fromisoformat(s10)
        except Exception:
            return None

    parsed = []
    for d in days:
        if not isinstance(d, dict):
            continue
        dt = parse_day(d.get("date"))
        if dt is not None:
            parsed.append((dt, d))


    parsed.sort(key=lambda x: x[0])
    future = [d for dt, d in parsed if dt >= today]
    return future[:limit]

def _format_email(location_label: str, forecast: Dict[str, Any]) -> tuple[str, str]:
    subject = f"Weather update: {location_label}"
    lines: List[str] = [f"Weather update for: {location_label}", ""]

    if not isinstance(forecast, dict):
        lines.append("(No forecast data available.)")
        return subject, "\n".join(lines)

    calibrated = forecast.get("calibrated")
    days_for_email = _future_days(calibrated, limit=3)
    if isinstance(calibrated, list) and calibrated:
        if not days_for_email:
            lines.append("(No forecast data available.)")
            return subject, "\n".join(lines)
        lines.append("Forecast (calibrated):")
        for d in _future_days(calibrated, limit=3):
            date = d.get("date", "unknown")
            tmin = d.get("tmin_calibrated")
            tmax = d.get("tmax_calibrated")
            pr = d.get("prec_calibrated")
            lines.append(
                f"{date}: min {_fmt(tmin)}°C, max {_fmt(tmax)}°C, precip {_fmt(pr)} mm"
            )
        return subject, "\n".join(lines)

    base = forecast.get("base") if isinstance(forecast.get("base"), dict) else None
    ensemble = (base or {}).get("ensemble")
    days_for_email = _future_days(ensemble, limit=3)
    if isinstance(ensemble, list) and ensemble:
        if not days_for_email:
            lines.append("(No forecast data available.)")
            return subject, "\n".join(lines)
        lines.append("Forecast (ensemble):")
        for d in _future_days(ensemble, limit=3):
            date = d.get("date", "unknown")
            tmin = d.get("temp_min")
            tmax = d.get("temp_max")
            pr = d.get("precipitation_sum")
            lines.append(
                f"{date}: min {_fmt(tmin)}°C, max {_fmt(tmax)}°C, precip {_fmt(pr)} mm"
            )
        return subject, "\n".join(lines)

    ensemble2 = forecast.get("ensemble")
    days_for_email = _future_days(ensemble2, limit=3)
    if isinstance(ensemble2, list) and ensemble2:
        if not days_for_email:
            lines.append("(No forecast data available.)")
            return subject, "\n".join(lines)
        lines.append("Forecast (ensemble):")
        for d in _future_days(ensemble2, limit=3):
            date = d.get("date", "unknown")
            tmin = d.get("temp_min")
            tmax = d.get("temp_max")
            pr = d.get("precipitation_sum")
            lines.append(
                f"{date}: min {_fmt(tmin)}°C, max {_fmt(tmax)}°C, precip {_fmt(pr)} mm"
            )
        return subject, "\n".join(lines)

    lines.append("(No forecast data available.)")
    return subject, "\n".join(lines)


async def send_due_notifications() -> Dict[str, Any]:
    if str(getattr(settings, "NOTIFICATIONS_ENABLED", "true")).lower() in ("0", "false", "no", "off"):
        return {"status": "disabled"}

    try:
        _ensure_calibration_models_loaded()
    except Exception as e:
        logger.exception("Calibration models not loaded: %s", e)
        return {"status": "error", "sent": 0, "failed": 0, "message": "Calibration models not loaded"}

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


async def notify_event(event: str, subject: str, body: str) -> Dict[str, Any]:
    """
    Manually trigger an event notification to all subscribers.
    Useful for testing.
    """
    rows = await list_settings_for_event(event)
    if not rows:
        return {"status": "no recipients", "count": 0}

    user_ids = [r["user_id"] for r in rows]
    emails_map = await _get_emails_map(user_ids)

    sent = 0
    failed = 0
    
    for uid, email in emails_map.items():
        if not email:
            failed += 1
            continue
        try:
            await send_email(subject=subject, body=body, to_emails=[email])
            sent += 1
        except Exception as e:
            logger.exception("Failed to notify user_id=%s via notify_event: %s", uid, e)
            failed += 1
            
    return {"status": "ok", "sent": sent, "failed": failed}