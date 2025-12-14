import asyncio

from fastapi import APIRouter, HTTPException, Query

from schemas.weather import EnsembleForecast
from services.ensemble import build_ensemble
from services.open_meteo import fetch_open_meteo, fetch_open_meteo_history
from services.weatherapi import fetch_weatherapi
from services.supabase import save_forecast, get_forecast_history
from services.comparison import compare_forecast_to_actuals
from services.calibration import calibrate_forecast
from schemas.weather import ComparisonResult, CalibratedForecast, CalibratedDaily, EnsembleForecast


router = APIRouter()


@router.get("/forecast", response_model=EnsembleForecast)
async def forecast(lat: float = Query(...), lon: float = Query(...), days: int = Query(3, ge=1, le=7)):
    try:
        results = await asyncio.gather(
            fetch_open_meteo(lat, lon, days),
            fetch_weatherapi(lat, lon, days),
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to fetch upstream data: {exc}")

    ensemble = await build_ensemble(results, days)

    result = EnsembleForecast(
        lat=lat,
        lon=lon,
        days=len(ensemble),
        sources=results,
        ensemble=ensemble,
    )
    await save_forecast(lat, lon, days, result)
    return result

@router.get("/history", response_model=EnsembleForecast)
async def history(lat: float = Query(...), lon: float = Query(...), start: str = Query(...), end: str = Query(...)):
    try:
        result = await fetch_open_meteo_history(lat, lon, start, end)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to fetch upstream data: {exc}")

    return EnsembleForecast(
        lat=lat,
        lon=lon,
        days=len(result.daily),
        sources=[result],
        ensemble=result.daily
    )

@router.get("/forecast-history")
async def forecast_history(lat: float, lon: float):
    try:
        return await get_forecast_history(lat, lon)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.get("/compare", response_model=ComparisonResult)
async def compare(
    lat: float = Query(...),
    lon: float = Query(...),
    start: str | None = Query(None),
    end: str | None = Query(None),
    history_id: str | None = Query(None),
):
    try:
        return await compare_forecast_to_actuals(lat=lat, lon=lon, start=start, end=end, history_id=history_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to compare forecast to actuals: {exc}")


@router.get("/forecast-calibrated", response_model=CalibratedForecast)
async def forecast_calibrated(lat: float = Query(...), lon: float = Query(...), days: int = Query(3, ge=1, le=7)):
    try:
        results = await asyncio.gather(
            fetch_open_meteo(lat, lon, days),
            fetch_weatherapi(lat, lon, days),
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to fetch upstream data: {exc}")

    ensemble_daily = await build_ensemble(results, days)
    base = EnsembleForecast(
        lat=lat,
        lon=lon,
        days=len(ensemble_daily),
        sources=results,
        ensemble=ensemble_daily,
    )

    try:
        payload = base.dict()
        calibrated_rows = calibrate_forecast(payload)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Calibration failed: {exc}")

    return CalibratedForecast(
        lat=lat,
        lon=lon,
        days=len(calibrated_rows),
        calibrated=[CalibratedDaily(**row) for row in calibrated_rows],
        base=base,
    )