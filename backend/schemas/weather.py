from typing import List

from pydantic import BaseModel


class ComparisonDaily(BaseModel):
	date: str
	forecast_temp_min: float
	forecast_temp_max: float
	forecast_precipitation_sum: float
	actual_temp_min: float | None
	actual_temp_max: float | None
	actual_precipitation_sum: float | None
	delta_temp_min: float | None
	delta_temp_max: float | None
	delta_precipitation_sum: float | None


class ComparisonMetrics(BaseModel):
	mae_temp_min: float
	mae_temp_max: float
	mae_precipitation_sum: float
	count: int


class ComparisonResult(BaseModel):
	lat: float
	lon: float
	history_timestamp: str | None
	items: List[ComparisonDaily]
	metrics: ComparisonMetrics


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


class CalibratedDaily(BaseModel):
	date: str
	tmin_calibrated: float
	tmax_calibrated: float
	prec_calibrated: float


class CalibratedForecast(BaseModel):
	lat: float
	lon: float
	days: int
	calibrated: List[CalibratedDaily]
	base: EnsembleForecast