from typing import List

from schemas.weather import DailyForecast, SourceForecast


async def build_ensemble(sources: List[SourceForecast], days: int) -> List[DailyForecast]:
    ensemble: List[DailyForecast] = []
    dates = None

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
                temp_min_values.append(item.temp_min)
                temp_max_values.append(item.temp_max)
                precipitation_values.append(item.precipitation_sum)
        if not temp_min_values:
            continue
        ensemble.append(
            DailyForecast(
                date=date,
                temp_min=sum(temp_min_values) / len(temp_min_values),
                temp_max=sum(temp_max_values) / len(temp_max_values),
                precipitation_sum=sum(precipitation_values) / len(precipitation_values),
            )
        )

    return ensemble


