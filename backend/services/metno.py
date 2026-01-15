import os
from datetime import datetime, timedelta, timezone

import httpx

from config import settings
from schemas.weather import DailyForecast, SourceForecast


def _pick_precip_amount(data: dict) -> float:
    for key in ("next_1_hours", "next_6_hours", "next_12_hours"):
        block = data.get(key)
        if not isinstance(block, dict):
            continue
        details = block.get("details") or {}
        if "precipitation_amount" in details:
            try:
                return float(details["precipitation_amount"])
            except Exception:
                return 0.0
    return 0.0


async def fetch_metno(lat: float, lon: float, days: int = 3) -> SourceForecast:
    try:
        ua = os.getenv("METNO_USER_AGENT", "").strip()
        if not ua:
            ua = "zprp-z25-pogoda/1.0 (contact: set METNO_USER_AGENT env)"

        url = settings.METNO_FORECAST_URL
        params = {"lat": f"{lat:.4f}", "lon": f"{lon:.4f}"}
        headers = {"User-Agent": ua, "Accept": "application/json"}

        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.get(url, params=params, headers=headers)
            r.raise_for_status()
            data = r.json()

        timeseries = (data.get("properties") or {}).get("timeseries") or []
        if not timeseries:
            return SourceForecast(source="metno", daily=[])

        buckets: dict[str, dict[str, float]] = {}
        for ts in timeseries:
            t = ts.get("time")
            d = ts.get("data") or {}
            if not t or "instant" not in d:
                continue

            date = t[:10]  # YYYY-MM-DD
            inst = (d["instant"].get("details") or {})
            if "air_temperature" not in inst:
                continue

            temp = float(inst["air_temperature"])
            precip = _pick_precip_amount(d)

            if date not in buckets:
                buckets[date] = {"tmin": temp, "tmax": temp, "prec": 0.0}
            else:
                buckets[date]["tmin"] = min(buckets[date]["tmin"], temp)
                buckets[date]["tmax"] = max(buckets[date]["tmax"], temp)

            buckets[date]["prec"] += float(precip)

        today = datetime.now(timezone.utc).date()
        daily: list[DailyForecast] = []
        for i in range(days):
            d = (today + timedelta(days=i)).isoformat()
            if d not in buckets:
                continue
            row = buckets[d]
            daily.append(
                DailyForecast(
                    date=d,
                    temp_min=float(row["tmin"]),
                    temp_max=float(row["tmax"]),
                    precipitation_sum=float(row["prec"]),
                )
            )

        return SourceForecast(source="metno", daily=daily[:days])

    except Exception as exc:  # noqa: BLE001
        print("MET Norway fetch failed:", exc)
        return SourceForecast(source="metno", daily=[])