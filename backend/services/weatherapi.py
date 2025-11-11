import os

import httpx
from config import settings

from schemas.weather import DailyForecast, SourceForecast


async def fetch_weatherapi(lat: float, lon: float, days: int = 3) -> SourceForecast:
    try:
        api_key = os.getenv("WEATHERAPI_API_KEY")
        if not api_key:
            print("WeatherAPI key not found in environment variables.")
            return SourceForecast(source="weatherapi", daily=[])

        url = settings.WEATHERAPI_FORECAST_URL
        params = {
            "key": api_key,
            "q": f"{lat},{lon}",
            "days": days,
            "aqi": "no",
            "alerts": "no",
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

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
                    precipitation_sum=precip,
                )
            )

        return SourceForecast(source="weatherapi", daily=daily)
    except Exception as exc:
        print("WeatherAPI fetch failed:", exc)
        return SourceForecast(source="weatherapi", daily=[])