from datetime import datetime, timedelta, timezone

import httpx

from config import settings
from schemas.weather import DailyForecast, SourceForecast


# 7Timer precip_amount is a RATE bucket (mm/hr). We'll use a midpoint estimate.
PREC_RATE_MID_MM_PER_HR = {
    0: 0.0,
    1: 0.125,   # 0 - 0.25
    2: 0.625,   # 0.25 - 1
    3: 2.5,     # 1 - 4
    4: 7.0,     # 4 - 10
    5: 13.0,    # 10 - 16
    6: 23.0,    # 16 - 30
    7: 40.0,    # 30 - 50
    8: 62.5,    # 50 - 75
    9: 80.0,    # 75+
}


async def fetch_7timer(lat: float, lon: float, days: int = 3) -> SourceForecast:
    try:
        url = settings.SEVENTIMER_FORECAST_URL
        params = {
            "lon": f"{lon:.3f}",
            "lat": f"{lat:.3f}",
            "product": "civil",
            "output": "json",
        }

        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            data = r.json()

        init_str = data.get("init")
        series = data.get("dataseries") or []
        if not init_str or not series:
            return SourceForecast(source="7timer", daily=[])

        init_dt = datetime.strptime(init_str, "%Y%m%d%H").replace(tzinfo=timezone.utc)

        series = sorted(series, key=lambda x: int(x.get("timepoint", 0)))

        buckets: dict[str, dict[str, float]] = {}

        for idx, p in enumerate(series):
            tp = int(p.get("timepoint", 0))
            t = init_dt + timedelta(hours=tp)
            date = t.date().isoformat()

            temp = p.get("temp2m")
            if temp is None:
                continue
            temp = float(temp)

            if idx + 1 < len(series):
                next_tp = int(series[idx + 1].get("timepoint", tp + 3))
                step_h = max(1, min(12, next_tp - tp))
            else:
                step_h = 3

            prec_code = p.get("prec_amount", 0)
            try:
                prec_code = int(prec_code)
            except Exception:
                prec_code = 0

            rate_mid = PREC_RATE_MID_MM_PER_HR.get(prec_code, 0.0)
            precip_mm = float(rate_mid) * float(step_h)

            if date not in buckets:
                buckets[date] = {"tmin": temp, "tmax": temp, "prec": 0.0}
            else:
                buckets[date]["tmin"] = min(buckets[date]["tmin"], temp)
                buckets[date]["tmax"] = max(buckets[date]["tmax"], temp)

            buckets[date]["prec"] += precip_mm

        today = datetime.now(timezone.utc).date().isoformat()
        dates_sorted = sorted([d for d in buckets.keys() if d >= today])

        daily: list[DailyForecast] = []
        for d in dates_sorted[:days]:
            row = buckets[d]
            daily.append(
                DailyForecast(
                    date=d,
                    temp_min=float(row["tmin"]),
                    temp_max=float(row["tmax"]),
                    precipitation_sum=float(row["prec"]),
                )
            )

        return SourceForecast(source="7timer", daily=daily[:days])

    except Exception as exc:
        print("7Timer fetch failed:", exc)
        return SourceForecast(source="7timer", daily=[])