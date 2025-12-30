import pytest

import services.comparison as comparison_module
from schemas.weather import DailyForecast, SourceForecast


def _history_row(
    *,
    row_id: str = "1",
    ts: str = "2025-01-01T00:00:00Z",
    lat: float = 1.0,
    lon: float = 2.0,
    ensemble: list[dict] | None = None,
    sources: list[dict] | None = None,
) -> dict:
    if ensemble is None:
        ensemble = [
            {"date": "2025-01-01", "temp_min": 1.0, "temp_max": 5.0, "precipitation_sum": 0.0},
            {"date": "2025-01-02", "temp_min": 2.0, "temp_max": 6.0, "precipitation_sum": 1.0},
        ]
    if sources is None:
        sources = [{"source": "x", "daily": ensemble}]

    return {
        "id": row_id,
        "timestamp": ts,
        "raw_response": {
            "lat": lat,
            "lon": lon,
            "days": len(ensemble),
            "sources": sources,
            "ensemble": ensemble,
        },
    }


def _actuals_source(daily: list[dict]) -> SourceForecast:
    return SourceForecast(
        source="open-meteo-history",
        daily=[DailyForecast.parse_obj(d) for d in daily],
    )


@pytest.mark.asyncio
async def test_compare_no_history_returns_empty(monkeypatch):
    async def fake_get_forecast_history(lat, lon):
        return []

    monkeypatch.setattr(comparison_module, "get_forecast_history", fake_get_forecast_history)

    res = await comparison_module.compare_forecast_to_actuals(1.0, 2.0)
    assert res.history_timestamp is None
    assert res.items == []
    assert res.metrics.count == 0
    assert res.metrics.mae_temp_min == 0.0
    assert res.metrics.mae_temp_max == 0.0
    assert res.metrics.mae_precipitation_sum == 0.0


@pytest.mark.asyncio
async def test_compare_basic_metrics_and_deltas(monkeypatch):
    async def fake_get_forecast_history(lat, lon):
        return [_history_row(lat=lat, lon=lon)]

    async def fake_fetch_history(lat, lon, start, end):
        return _actuals_source(
            [
                {"date": "2025-01-01", "temp_min": 2.0, "temp_max": 4.0, "precipitation_sum": 0.5},
                {"date": "2025-01-02", "temp_min": 1.0, "temp_max": 7.0, "precipitation_sum": 1.0},
            ]
        )

    monkeypatch.setattr(comparison_module, "get_forecast_history", fake_get_forecast_history)
    monkeypatch.setattr(comparison_module, "fetch_open_meteo_history", fake_fetch_history)

    res = await comparison_module.compare_forecast_to_actuals(1.0, 2.0)

    assert res.history_timestamp == "2025-01-01T00:00:00Z"
    assert res.metrics.count == 2
    assert res.metrics.mae_temp_min == 1.0
    assert res.metrics.mae_temp_max == 1.0
    assert res.metrics.mae_precipitation_sum == 0.25

    d1 = res.items[0]
    assert d1.date == "2025-01-01"
    assert d1.delta_temp_min == 1.0
    assert d1.delta_temp_max == -1.0
    assert d1.delta_precipitation_sum == 0.5


@pytest.mark.asyncio
async def test_compare_clips_by_start_end(monkeypatch):
    async def fake_get_forecast_history(lat, lon):
        return [_history_row(lat=lat, lon=lon)]

    async def fake_fetch_history(lat, lon, start, end):
        assert start == "2025-01-01"
        assert end == "2025-01-01"
        return _actuals_source(
            [
                {"date": "2025-01-01", "temp_min": 2.0, "temp_max": 4.0, "precipitation_sum": 0.5},
            ]
        )

    monkeypatch.setattr(comparison_module, "get_forecast_history", fake_get_forecast_history)
    monkeypatch.setattr(comparison_module, "fetch_open_meteo_history", fake_fetch_history)

    res = await comparison_module.compare_forecast_to_actuals(
        1.0, 2.0, start="2025-01-01", end="2025-01-01"
    )

    assert res.metrics.count == 1
    assert res.metrics.mae_temp_min == 1.0
    assert res.metrics.mae_temp_max == 1.0
    assert res.metrics.mae_precipitation_sum == 0.5


@pytest.mark.asyncio
async def test_compare_no_overlap_returns_empty(monkeypatch):
    async def fake_get_forecast_history(lat, lon):
        return [_history_row(lat=lat, lon=lon)]

    async def fake_fetch_history(*args, **kwargs):
        raise AssertionError("fetch_open_meteo_history should not be called for no-overlap ranges")

    monkeypatch.setattr(comparison_module, "get_forecast_history", fake_get_forecast_history)
    monkeypatch.setattr(comparison_module, "fetch_open_meteo_history", fake_fetch_history)

    res = await comparison_module.compare_forecast_to_actuals(
        1.0, 2.0, start="2025-02-01", end="2025-02-02"
    )
    assert res.items == []
    assert res.metrics.count == 0


@pytest.mark.asyncio
async def test_compare_selects_history_by_id(monkeypatch):
    row1 = _history_row(row_id="1", ts="t1")
    row2 = _history_row(row_id="2", ts="t2")

    async def fake_get_forecast_history(lat, lon):
        return [row1, row2]

    async def fake_fetch_history(lat, lon, start, end):
        return _actuals_source(
            [
                {"date": "2025-01-01", "temp_min": 2.0, "temp_max": 4.0, "precipitation_sum": 0.5},
                {"date": "2025-01-02", "temp_min": 1.0, "temp_max": 7.0, "precipitation_sum": 1.0},
            ]
        )

    monkeypatch.setattr(comparison_module, "get_forecast_history", fake_get_forecast_history)
    monkeypatch.setattr(comparison_module, "fetch_open_meteo_history", fake_fetch_history)

    res = await comparison_module.compare_forecast_to_actuals(1.0, 2.0, history_id="2")
    assert res.history_timestamp == "t2"


@pytest.mark.asyncio
async def test_compare_parse_fallback_sources0_daily_shape(monkeypatch):
    row = {
        "id": "1",
        "timestamp": "t1",
        "raw_response": {
            "sources": [
                {
                    "daily": [
                        {"date": "2025-01-01", "temp_min": 1.0, "temp_max": 5.0, "precipitation_sum": 0.0},
                    ]
                }
            ]
        },
    }

    async def fake_get_forecast_history(lat, lon):
        return [row]

    async def fake_fetch_history(lat, lon, start, end):
        return _actuals_source(
            [
                {"date": "2025-01-01", "temp_min": 2.0, "temp_max": 4.0, "precipitation_sum": 0.5},
            ]
        )

    monkeypatch.setattr(comparison_module, "get_forecast_history", fake_get_forecast_history)
    monkeypatch.setattr(comparison_module, "fetch_open_meteo_history", fake_fetch_history)

    res = await comparison_module.compare_forecast_to_actuals(1.0, 2.0)
    assert res.history_timestamp == "t1"
    assert res.metrics.count == 1
    assert res.items[0].delta_temp_min == 1.0


@pytest.mark.asyncio
async def test_compare_missing_actuals_keeps_item_but_metrics_ignore_null_deltas(monkeypatch):
    async def fake_get_forecast_history(lat, lon):
        return [_history_row(lat=lat, lon=lon)]

    async def fake_fetch_history(lat, lon, start, end):
        return _actuals_source(
            [
                {"date": "2025-01-01", "temp_min": 2.0, "temp_max": 4.0, "precipitation_sum": 0.5},
            ]
        )

    monkeypatch.setattr(comparison_module, "get_forecast_history", fake_get_forecast_history)
    monkeypatch.setattr(comparison_module, "fetch_open_meteo_history", fake_fetch_history)

    res = await comparison_module.compare_forecast_to_actuals(1.0, 2.0)
    assert res.metrics.count == 2
    assert res.metrics.mae_temp_min == 1.0
    assert res.metrics.mae_temp_max == 1.0
    assert res.metrics.mae_precipitation_sum == 0.5

    day2 = [i for i in res.items if i.date == "2025-01-02"][0]
    assert day2.actual_temp_min is None
    assert day2.delta_temp_min is None