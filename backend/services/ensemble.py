from typing import List, Optional
from statistics import median

from schemas.weather import DailyForecast, SourceForecast

def _mad(values: List[float]) -> float:
    if not values: return 0.0
    m = median(values)
    return median([abs(v-m) for v in values])

def _robust_weighted_mean(values: List[float], k: float = 2.5, p: float = 2.0) -> float:
    if not values: return 0.0
    if len(values) == 1: return float(values[0])

    m = median(values)
    s = _mad(values)
    eps = 1e-6

    if s < eps: return sum(values) / len(values)

    weights = []
    for x in values:
        r = abs(x-m) / (k*s+eps)
        w = 1.0 / (1.0 + (r**p))
        weights.append(w)

    wsum = sum(weights) + eps
    return sum(x*w for x, w in zip(values, weights)) / wsum

async def build_ensemble(sources: List[SourceForecast], days: int) -> List[DailyForecast]:
    ensemble: List[DailyForecast] = []
    dates: Optional[List[str]] = None

    for source in sources:
        if source.daily:
            dates = [d.date for d in source.daily]
            break
    if dates is None:
        return []

    for i, date in enumerate(dates[:days]):
        temp_min_values = []
        temp_max_values = []
        precipitation_values = []

        for source in sources:
            if len(source.daily) > i and source.daily[i].date == date:
                item = source.daily[i]
                if item.temp_min is not None:
                    temp_min_values.append(float(item.temp_min))
                if item.temp_max is not None:
                    temp_max_values.append(float(item.temp_max))
                if item.precipitation_sum is not None:
                    precipitation_values.append(float(item.precipitation_sum))

        if not (temp_min_values and temp_max_values and precipitation_values):
            continue

        ensemble.append(
            DailyForecast(
                date=date,
                temp_min=_robust_weighted_mean(temp_min_values),
                temp_max=_robust_weighted_mean(temp_max_values),
                precipitation_sum=_robust_weighted_mean(precipitation_values),
            )
        )

    return ensemble