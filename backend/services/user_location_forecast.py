import logging
from typing import Any, Dict

from services.supabase import get_forecast_history
from services.forecast_compute import compute_and_store_forecast

logger = logging.getLogger("user_location_forecast")

async def get_or_compute_forecast_for_location(lat: float, lon: float, days: int) -> Dict[str, Any]:
    hist = await get_forecast_history(lat, lon, user_id=None)
    if hist:
        raw = hist[0].get("raw_response")
        if isinstance(raw, dict) and (raw.get("calibrated") or raw.get("ensemble") or (raw.get("base") or {}).get("ensemble")):
            return raw
        logger.warning("History raw_response is not usable, type=%s keys=%s", type(raw), getattr(raw, "keys", lambda: [])())

    return await compute_and_store_forecast(lat, lon, days, user_id=None)