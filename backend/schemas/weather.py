from typing import List

from pydantic import BaseModel


class DailyForecast(BaseModel):
    date: str
    temp_min: float
    temp_max: float
    precipitation_sum: float


class SourceForecast(BaseModel):
    source: str
    daily: List[DailyForecast]


class EnsembleForecast(BaseModel):
    lat: float
    lon: float
    days: int
    sources: List[SourceForecast]
    ensemble: List[DailyForecast]


