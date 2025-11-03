import os
import asyncio
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import List
from dotenv import load_dotenv

load_dotenv()

from .models import EnsembleForecast, SourceForecast, DailyForecast
from .fetchers import fetch_open_meteo, fetch_weatherapi

app = FastAPI(title="Weather Ensemble Prototype")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

async def build_ensemble(sources: List[SourceForecast], days: int) -> List[DailyForecast]:
    ensemble = []
    dates = None

    for s in sources:
        if s.daily:
            dates = [d.date for d in s.daily]
            break
    if dates is None:
        return []
    
    for i, date in enumerate(dates[:days]):
        tmin_vals = []
        tmax_vals = []
        precip_vals = []

        for s in sources:
            if len(s.daily) > i and s.daily[i].date == date:
                item = s.daily[i]
                tmin_vals.append(item.temp_min)
                tmax_vals.append(item.temp_max)
                precip_vals.append(item.precipitation_sum)
        if not tmin_vals:
            continue
        ensemble.append(
            DailyForecast(
                date=date, 
                temp_min = sum(tmin_vals) / len(tmin_vals),
                temp_max = sum(tmax_vals) / len(tmax_vals),
                precipitation_sum = sum(precip_vals) / len(precip_vals)
            )
        )

    return ensemble

@app.get("/forecast", response_model=EnsembleForecast)
async def forecast(lat: float = Query(...), lon: float = Query(...), days: int = Query(3, ge=1, le=7)):
    try:
        results = await asyncio.gather(
            fetch_open_meteo(lat, lon, days),
            fetch_weatherapi(lat, lon, days)
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch upstream data: {e}")
    
    sources = [r for r in results if r and r.daily]
    ensemble = await build_ensemble(results, days)

    return EnsembleForecast(
        lat=lat, 
        lon=lon, 
        days=len(ensemble),
        sources=results,
        ensemble=ensemble
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

