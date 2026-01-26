from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional, Tuple

from schemas.weather import (
    ComparisonDaily,
    ComparisonMetrics,
    ComparisonResult,
    DailyForecast,
    EnsembleForecast,
)
from services.open_meteo import fetch_open_meteo_history
from services.supabase import get_forecast_history


def _parse_saved_forecast(raw_entry: dict) -> Tuple[Optional[str], Optional[List[DailyForecast]]]:
    """
    Extract timestamp and daily forecast list from a Supabase history row.
    The row is expected to contain:
      - "timestamp": ISO string (created at) – optional but typical in Supabase
      - "raw_response": object compatible with EnsembleForecast or CalibratedForecast
    """
    timestamp = raw_entry.get("timestamp")
    payload = raw_entry.get("raw_response")
    if not isinstance(payload, dict):
        return timestamp, None
    
    # Try CalibratedForecast structure first (has "base" with "ensemble")
    base = payload.get("base")
    if isinstance(base, dict):
        try:
            ef = EnsembleForecast.parse_obj(base)
            return timestamp, ef.ensemble
        except Exception:
            pass
    
    # Try direct EnsembleForecast structure
    try:
        ef = EnsembleForecast.parse_obj(payload)
        return timestamp, ef.ensemble
    except Exception:
        # If parsing fails, fallback to trying sources[0] shape if present
        try:
            sources = payload.get("sources") or []
            if sources and isinstance(sources, list) and isinstance(sources[0], dict):
                daily_raw = sources[0].get("daily") or []
                daily = [DailyForecast.parse_obj(d) for d in daily_raw]
                return timestamp, daily
        except Exception:
            pass
    return timestamp, None


def _build_actuals_index(daily: List[DailyForecast]) -> Dict[str, DailyForecast]:
    return {d.date: d for d in daily}


def _compute_metrics(items: List[ComparisonDaily]) -> ComparisonMetrics:
    def mae(values: List[float]) -> float:
        if not values:
            return 0.0
        return sum(abs(v) for v in values) / len(values)

    temp_min_d = [i.delta_temp_min for i in items if i.delta_temp_min is not None]
    temp_max_d = [i.delta_temp_max for i in items if i.delta_temp_max is not None]
    precip_d = [i.delta_precipitation_sum for i in items if i.delta_precipitation_sum is not None]
    return ComparisonMetrics(
        mae_temp_min=mae(temp_min_d),
        mae_temp_max=mae(temp_max_d),
        mae_precipitation_sum=mae(precip_d),
        count=len(items),
    )


async def compare_forecast_to_actuals(
    lat: float,
    lon: float,
    start: Optional[str] = None,
    end: Optional[str] = None,
    history_id: Optional[str] = None,
) -> ComparisonResult:
    """
    Compare a saved forecast (from Supabase) against Open-Meteo archive actuals.
    Strategy:
      - If history_id is provided, use that entry.
      - Else use the most recent entry for the given lat/lon.
      - Determine the covered dates from the saved forecast's daily items.
      - Fetch actuals for that range from Open-Meteo archive (optionally clipped by start/end).
      - Compute per-day deltas and MAE metrics.
    """
    # Load forecast history list (most recent first due to order in service)
    history_rows = await get_forecast_history(lat, lon)
    if not history_rows:
        return ComparisonResult(
            lat=lat, lon=lon, history_timestamp=None, items=[], metrics=_compute_metrics([])
        )

    selected = None
    if history_id is not None:
        target = str(history_id)
        for row in history_rows:
            if str(row.get("id")) == target:
                selected = row
                break
    if selected is None:
        selected = history_rows[0]

    history_timestamp, forecast_daily = _parse_saved_forecast(selected)
    if not forecast_daily:
        return ComparisonResult(
            lat=lat, lon=lon, history_timestamp=history_timestamp, items=[], metrics=_compute_metrics([])
        )

    # Determine forecast date range
    forecast_dates = [d.date for d in forecast_daily]
    if not forecast_dates:
        return ComparisonResult(
            lat=lat, lon=lon, history_timestamp=history_timestamp, items=[], metrics=_compute_metrics([])
        )
    forecast_start = min(forecast_dates)
    forecast_end = max(forecast_dates)

    # Clip by requested start/end if provided
    range_start = start or forecast_start
    range_end = end or forecast_end
    if range_start > forecast_end or range_end < forecast_start:
        # No overlap
        return ComparisonResult(
            lat=lat, lon=lon, history_timestamp=history_timestamp, items=[], metrics=_compute_metrics([])
        )

    # Fetch actuals for the final range
    actuals_sf = await fetch_open_meteo_history(lat, lon, range_start, range_end)
    actuals_index = _build_actuals_index(actuals_sf.daily)

    # Build comparisons only for overlapping dates
    items: List[ComparisonDaily] = []
    for f in forecast_daily:
        if f.date < range_start or f.date > range_end:
            continue
        a = actuals_index.get(f.date)
        if not a:
            # Still include a record with missing actuals
            items.append(
                ComparisonDaily(
                    date=f.date,
                    forecast_temp_min=f.temp_min,
                    forecast_temp_max=f.temp_max,
                    forecast_precipitation_sum=f.precipitation_sum,
                    actual_temp_min=None,
                    actual_temp_max=None,
                    actual_precipitation_sum=None,
                    delta_temp_min=None,
                    delta_temp_max=None,
                    delta_precipitation_sum=None,
                )
            )
            continue
        items.append(
            ComparisonDaily(
                date=f.date,
                forecast_temp_min=f.temp_min,
                forecast_temp_max=f.temp_max,
                forecast_precipitation_sum=f.precipitation_sum,
                actual_temp_min=a.temp_min,
                actual_temp_max=a.temp_max,
                actual_precipitation_sum=a.precipitation_sum,
                delta_temp_min=a.temp_min - f.temp_min,
                delta_temp_max=a.temp_max - f.temp_max,
                delta_precipitation_sum=a.precipitation_sum - f.precipitation_sum,
            )
        )

    metrics = _compute_metrics(items)
    return ComparisonResult(
        lat=lat,
        lon=lon,
        history_timestamp=history_timestamp,
        items=items,
        metrics=metrics,
    )


