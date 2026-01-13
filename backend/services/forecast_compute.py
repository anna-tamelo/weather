import asyncio
import logging
from typing import Any, Dict, Optional

from schemas.weather import EnsembleForecast, CalibratedForecast, CalibratedDaily
from services.ensemble import build_ensemble
from services.open_meteo import fetch_open_meteo
from services.weatherapi import fetch_weatherapi
from services.metno import fetch_metno
from services.seventimer import fetch_7timer
from services.calibration import calibrate_forecast
from services.supabase import save_forecast

logger = logging.getLogger("forecast_compute")


async def compute_and_store_forecast(
    lat: float,
    lon: float,
    days: int,
    *,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:

    results = await asyncio.gather(
        fetch_open_meteo(lat, lon, days),
        fetch_weatherapi(lat, lon, days),
        fetch_metno(lat, lon, days),
        fetch_7timer(lat, lon, days),
        return_exceptions=True,
    )

    sources = []
    for r in results:
        if isinstance(r, Exception):
            logger.error(f"Upstream fetch error for lat={lat}, lon={lon}: {r}")
        else:
            sources.append(r)

    if not sources:
        raise RuntimeError("No upstream forecasts available")

    ensemble = await build_ensemble(sources, days)
    base = EnsembleForecast(
        lat=lat,
        lon=lon,
        days=len(ensemble),
        sources=sources,
        ensemble=ensemble,
    )

    payload = base.dict()
    calibrated_rows = calibrate_forecast(payload)
    calibrated = CalibratedForecast(
        lat=lat,
        lon=lon,
        days=len(calibrated_rows),
        calibrated=[CalibratedDaily(**row) for row in calibrated_rows],
        base=base,
    )

    await save_forecast(lat, lon, days, calibrated, user_id=user_id)
    return calibrated.dict()