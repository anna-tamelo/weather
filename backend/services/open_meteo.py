from datetime import datetime, timedelta, timezone

import httpx
from config import settings

from schemas.weather import DailyForecast, SourceForecast


async def fetch_open_meteo(lat: float, lon: float, days: int = 3) -> SourceForecast:
    try:
        start_date = datetime.now(timezone.utc).date().isoformat()
        end_date = (datetime.now(timezone.utc) + timedelta(days=days - 1)).date().isoformat()
        url = settings.OPENMETEO_FORECAST_URL
        params = {
            "latitude": lat,
            "longitude": lon,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
            "timezone": "UTC",
            "start_date": start_date,
            "end_date": end_date,
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

        dates = data["daily"]["time"]
        tmax = data["daily"]["temperature_2m_max"]
        tmin = data["daily"]["temperature_2m_min"]
        precip = data["daily"].get("precipitation_sum", [0.0] * len(dates))

        daily = [
            DailyForecast(
                date=dates[i],
                temp_min=float(tmin[i]),
                temp_max=float(tmax[i]),
                precipitation_sum=float(precip[i]),
            )
            for i in range(len(dates))
        ]

        return SourceForecast(source="openmeteo", daily=daily[:days])
    except Exception as exc:  # noqa: BLE001
        print("Open-Meteo fetch failed:", exc)
        return SourceForecast(source="openmeteo", daily=[])
    
async def fetch_open_meteo_history(lat: float, lon: float, start: str, end: str) -> SourceForecast:
    try:
        url = settings.OPENMETEO_HISTORY_URL
        params = {
            "latitude": lat,
            "longitude": lon,
            "start_date": start,
            "end_date": end,
            "daily": "temperature_2m_min,temperature_2m_max,precipitation_sum",
            "timezone": "UTC",
        }

        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            data = r.json()

        dates = data["daily"]["time"]
        tmin = data["daily"]["temperature_2m_min"]
        tmax = data["daily"]["temperature_2m_max"]
        precip = data["daily"]["precipitation_sum"]

        daily = [
            DailyForecast(
                date=dates[i],
                temp_min=float(tmin[i]),
                temp_max=float(tmax[i]),
                precipitation_sum=float(precip[i]),
            )
            for i in range(len(dates))
        ]

        return SourceForecast(source="open-meteo-history", daily=daily)

    except Exception as e:
        print("Open-Meteo history error:", e)
        return SourceForecast(source="open-meteo-history", daily=[])