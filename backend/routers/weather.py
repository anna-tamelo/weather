import asyncio

from fastapi import APIRouter, HTTPException, Query

from schemas.weather import EnsembleForecast
from services.ensemble import build_ensemble
from services.open_meteo import fetch_open_meteo
from services.weatherapi import fetch_weatherapi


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

    return EnsembleForecast(
        lat=lat,
        lon=lon,
        days=len(ensemble),
        sources=results,
        ensemble=ensemble,
    )


