import asyncio
import logging
from typing import List, Tuple

from config import settings
from schemas.weather import EnsembleForecast
from services.ensemble import build_ensemble
from services.open_meteo import fetch_open_meteo
from services.weatherapi import fetch_weatherapi
from services.supabase import save_forecast
from services.notifications_dispatcher import notify_event

logger = logging.getLogger("scheduler")

_task = None


def _parse_locations_csv(csv_value: str) -> List[Tuple[float, float]]:
    locations: List[Tuple[float, float]] = []
    if not csv_value:
        return locations
    for part in csv_value.split(";"):
        part = part.strip()
        if not part:
            continue
        try:
            lat_str, lon_str = part.split(",", 1)
            locations.append((float(lat_str.strip()), float(lon_str.strip())))
        except Exception:
            logger.warning(f"Invalid locations entry skipped: {part}")
    return locations


def _get_locations_default() -> List[Tuple[float, float]]:
    return [
        (52.2297, 21.0122),  # Warsaw
        (50.0647, 19.9450),  # Krakow
        (54.3520, 18.6466),  # Gdansk
        (51.1079, 17.0385),  # Wroclaw
        (52.4064, 16.9252),  # Poznan
    ]


async def _run_once():
    locations = _parse_locations_csv(settings.LOCATIONS_CSV) or _get_locations_default()
    days = max(1, min(7, settings.FORECAST_DAYS))

    logger.info(f"Scheduler run: fetching forecasts for {len(locations)} locations, days={days}")

    for lat, lon in locations:
        try:
            results = await asyncio.gather(
                fetch_open_meteo(lat, lon, days),
                fetch_weatherapi(lat, lon, days),
                return_exceptions=True,
            )
            # Filter out exceptions and log them
            cleaned = []
            for r in results:
                if isinstance(r, Exception):
                    logger.error(f"Upstream fetch error for lat={lat}, lon={lon}: {r}")
                else:
                    cleaned.append(r)

            ensemble = await build_ensemble(cleaned, days)
            result = EnsembleForecast(
                lat=lat,
                lon=lon,
                days=len(ensemble),
                sources=cleaned,
                ensemble=ensemble,
            )
            await save_forecast(lat, lon, days, result)
        except Exception as exc:  # noqa: BLE001
            logger.exception(f"Scheduler error for lat={lat}, lon={lon}: {exc}")

    summary = (
        f"Scheduler run finished \n"
        f"Locations: {len(locations)}\n"
        f"Days: {days}\n"
        f"Interval: {settings.SCHEDULE_INTERVAL_HOURS}h\n"
    )
    await notify_event(
        event="forecast_updated",
        subject="Weather Forecasts Updated",
        body=summary,
    )


async def _loop():
    interval_hours = max(1, settings.SCHEDULE_INTERVAL_HOURS)
    interval_seconds = interval_hours * 3600
    logger.info(f"Scheduler started: interval={interval_hours}h")
    while True:
        await _run_once()
        await asyncio.sleep(interval_seconds)


async def start_scheduler():
    global _task
    if not settings.SCHEDULE_ENABLED:
        logger.info("Scheduler is disabled via config.")
        return
    if _task and not _task.done():
        # Already running
        return
    _task = asyncio.create_task(_loop())


async def stop_scheduler():
    global _task
    if _task and not _task.done():
        _task.cancel()
        try:
            await _task
        except asyncio.CancelledError:
            pass
        _task = None


