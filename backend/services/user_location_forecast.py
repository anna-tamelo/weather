from typing import Any, Dict, Optional

from config import settings
from services.supabase import get_forecast_history
from services.forecast_compute import compute_and_store_forecast


async def get_or_compute_forecast_for_location(lat: float, lon: float, days: int) -> Dict[str, Any]:
    hist = await get_forecast_history(lat, lon, user_id=None)
    if hist:
        raw = hist[0].get("raw_response")
        if isinstance(raw, dict):
            return raw

    return await compute_and_store_forecast(lat, lon, days, user_id=None)