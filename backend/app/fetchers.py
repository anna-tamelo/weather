import os
from typing import List
import httpx
from datetime import datetime, timedelta
import asyncio
import traceback
import logging

logging.basicConfig(level=logging.INFO)

from .models import DailyForecast, SourceForecast

WEATHERAPI_KEY = os.getenv("WEATHERAPI_API_KEY")

async def fetch_open_meteo(lat: float, lon: float, days: int = 3) -> SourceForecast:
    try:
        start_date = datetime.utcnow().date().isoformat()
        end_date = (datetime.utcnow() + timedelta(days=days-1)).date().isoformat()
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "UTC",
        "start_date": start_date,
        "end_date": end_date,
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            data = r.json()

        logging.info(f"openmeteo returned: {data}")

        dates = data["daily"]["time"]
        tmax = data["daily"]["temperature_2m_max"]
        tmin = data["daily"]["temperature_2m_min"]
        precip = data["daily"].get("precipitation_sum", [0.0] * len(dates))

        daily = []
        for i, d in enumerate(dates):
            daily.append(
                DailyForecast(
                    date=d, 
                    temp_min=float(tmin[i]),
                    temp_max=float(tmax[i]),
                    precipitation_sum=float(precip[i])
                )
            )
        
        return SourceForecast(source="openmeteo", daily=daily[:days])
    except Exception as e:
        print("Open-Meteo fetch failed:", e)
        traceback.print_exc()
        return SourceForecast(source="openmeteo", daily=[])

async def fetch_weatherapi(lat: float, lon: float, days: int = 3) -> SourceForecast:
    try:
        WEATHERAPI_KEY = os.getenv("WEATHERAPI_API_KEY")
        if not WEATHERAPI_KEY:
            print("WeatherAPI key not found in environment variables.")
            return SourceForecast(source="weatherapi", daily=[])

        url = "https://api.weatherapi.com/v1/forecast.json"
        params = {
            "key": WEATHERAPI_KEY,
            "q": f"{lat},{lon}",
            "days": days,
            "aqi": "no",
            "alerts": "no"
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            data = r.json()

        logging.info(f"weatherapi returned: {data}")

        forecast_days = data.get("forecast", {}).get("forecastday", [])
        daily = []

        for day in forecast_days:
            date = day["date"]
            day_info = day["day"]
            tmin = float(day_info["mintemp_c"])
            tmax = float(day_info["maxtemp_c"])
            precip = float(day_info.get("totalprecip_mm", 0.0))

            daily.append(
                DailyForecast(
                    date=date,
                    temp_min=tmin,
                    temp_max=tmax,
                    precipitation_sum=precip
                )
            )

        return SourceForecast(source="weatherapi", daily=daily)

    except Exception as e:
        print("WeatherAPI fetch failed:", e)
        traceback.print_exc()
        return SourceForecast(source="weatherapi", daily=[])

    
async def fetch_all_sources(lat: float, lon: float, days: int = 3) -> List[SourceForecast]:
    try:
        results = await asyncio.gather(
            fetch_open_meteo(lat, lon, days),
            fetch_weatherapi(lat, lon, days),
        )
        return list(results)
    except Exception as e:
        print("Error in fetch_all_sources:", e)
        traceback.print_exc()
        return [SourceForecast(source="error", daily=[])]

