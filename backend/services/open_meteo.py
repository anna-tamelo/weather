from datetime import datetime, timedelta

import httpx

from schemas.weather import DailyForecast, SourceForecast


async def fetch_open_meteo(lat: float, lon: float, days: int = 3) -> SourceForecast:
    try:
        start_date = datetime.utcnow().date().isoformat()
        end_date = (datetime.utcnow() + timedelta(days=days - 1)).date().isoformat()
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


