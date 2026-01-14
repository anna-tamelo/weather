import asyncio

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query

from schemas.weather import (
    EnsembleForecast,
    ComparisonResult,
    CalibratedForecast,
    CalibratedDaily,
)
from services.ensemble import build_ensemble
from services.open_meteo import fetch_open_meteo, fetch_open_meteo_history
from services.weatherapi import fetch_weatherapi
from services.metno import fetch_metno
from services.seventimer import fetch_7timer
from services.comparison import compare_forecast_to_actuals
from services.calibration import calibrate_forecast
from services.supabase import save_forecast, get_forecast_history

from services.auth import get_current_user_optional
from services.emailer import send_email

router = APIRouter()


@router.get("/forecast", response_model=CalibratedForecast)
async def forecast_calibrated(
    background_tasks: BackgroundTasks,
    user=Depends(get_current_user_optional),
    lat: float = Query(...),
    lon: float = Query(...),
    days: int = Query(3, ge=1, le=7),
    notify_email: bool = Query(
        False,
        description="If true and user is logged in, send this forecast by email",
    ),
):
    try:
        results = await asyncio.gather(
            fetch_open_meteo(lat, lon, days),
            fetch_weatherapi(lat, lon, days),
            fetch_metno(lat, lon, days),
            fetch_7timer(lat, lon, days),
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

    result = CalibratedForecast(
        lat=lat,
        lon=lon,
        days=len(calibrated_rows),
        calibrated=[CalibratedDaily(**row) for row in calibrated_rows],
        base=base,
    )
    await save_forecast(lat, lon, days, result, user_id=user.get("id") if user else None)

    if notify_email:
        if not user or not user.get("email"):
            raise HTTPException(status_code=401, detail="Login required for notify_email=true")

        try:
            pretty = result.model_dump_json(indent=2)  # pydantic v2
        except AttributeError:
            pretty = result.json(indent=2)  # pydantic v1


        body = (
            f"Forecast for lat={lat}, lon={lon}, days={days}\n\n"
            f"{pretty}"
        )
        background_tasks.add_task(send_email, user["email"], "Your weather forecast", body)

    return result

@router.get("/history", response_model=EnsembleForecast)
async def history(
    lat: float = Query(...),
    lon: float = Query(...),
    start: str = Query(...),
    end: str = Query(...),
):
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
async def forecast_history(
    lat: float,
    lon: float,
    mine: bool = Query(False),
    user=Depends(get_current_user_optional),
):
    if mine:
        if not user or not user.get("id"):
            raise HTTPException(status_code=401, detail="Login required for mine=true")
        return await get_forecast_history(lat, lon, user_id=user["id"])
    return await get_forecast_history(lat, lon)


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