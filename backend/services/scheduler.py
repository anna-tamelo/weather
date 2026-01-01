import asyncio
import logging
from typing import List, Tuple

from config import settings
from schemas.weather import EnsembleForecast, CalibratedForecast, CalibratedDaily
from services.ensemble import build_ensemble
from services.open_meteo import fetch_open_meteo
from services.weatherapi import fetch_weatherapi
from services.supabase import save_forecast
from services.notifications_dispatcher import notify_event
from services.metno import fetch_metno
from services.seventimer import fetch_7timer
from services.calibration import calibrate_forecast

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
                fetch_metno(lat, lon, days),
                fetch_7timer(lat, lon, days),
                return_exceptions=True,
            )
            # Filter out exceptions and log them
            cleaned = []
            for r in results:
                if isinstance(r, Exception):
                    logger.error(f"Upstream fetch error for lat={lat}, lon={lon}: {r}")
                else:
                    cleaned.append(r)

            if not cleaned:
                logger.warning(f"No upstream results for lat={lat}, lon={lon}; skipping.")
                continue

            ensemble = await build_ensemble(cleaned, days)
            base = EnsembleForecast(
                lat=lat,
                lon=lon,
                days=len(ensemble),
                sources=cleaned,
                ensemble=ensemble,
            )
            
            # Match /forecast endpoint behavior: calibrate + save CalibratedForecast
            try:
                payload = base.dict()
                calibrated_rows = calibrate_forecast(payload)
                calibrated = CalibratedForecast(
                    lat=lat,
                    lon=lon,
                    days=len(calibrated_rows),
                    calibrated=[CalibratedDaily(**row) for row in calibrated_rows],
                    base=base,
                )
                await save_forecast(lat, lon, days, calibrated)
            except Exception as exc:  # noqa: BLE001
                # Scheduler should be resilient: log and still save the uncalibrated base.
                logger.exception(
                    f"Calibration failed for lat={lat}, lon={lon}; saving base forecast instead: {exc}"
                )
                await save_forecast(lat, lon, days, base)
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


