import logging
from datetime import datetime, timezone, date as _date
from typing import Any, Dict, List, Optional

from services.supabase import get_forecast_history
from services.forecast_compute import compute_and_store_forecast

logger = logging.getLogger("user_location_forecast")


def _extract_days(raw: Dict[str, Any]) -> List[Dict[str, Any]]:
    calibrated = raw.get("calibrated")
    if isinstance(calibrated, list) and calibrated:
        return calibrated

    base = raw.get("base")
    if isinstance(base, dict):
        ens = base.get("ensemble")
        if isinstance(ens, list) and ens:
            return ens

    ens2 = raw.get("ensemble")
    if isinstance(ens2, list) and ens2:
        return ens2

    return []


def _parse_day_date(v: Any) -> Optional[_date]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, _date) and not isinstance(v, datetime):
        return v
    try:
        s = str(v)
        return _date.fromisoformat(s[:10])
    except Exception:
        return None


def _has_future_days(raw: Dict[str, Any], today: _date) -> bool:
    days = _extract_days(raw)
    if not days:
        return False
    for d in days:
        if not isinstance(d, dict):
            continue
        dt = _parse_day_date(d.get("date"))
        if dt is not None and dt >= today:
            return True
    return False


async def get_or_compute_forecast_for_location(lat: float, lon: float, days: int) -> Dict[str, Any]:
    today = datetime.now(timezone.utc).date()

    hist = await get_forecast_history(lat, lon, user_id=None)
    if hist:
        for row in hist:
            raw = row.get("raw_response")
            if not isinstance(raw, dict):
                continue

            if _has_future_days(raw, today=today):
                return raw

        logger.info("Cached forecasts exist but are stale (no days >= %s); recomputing.", today)

    return await compute_and_store_forecast(lat, lon, days, user_id=None)