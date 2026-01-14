import pytest
from unittest.mock import MagicMock, AsyncMock
from services.scheduler import _run_once
import services.scheduler

@pytest.fixture
def mock_scheduler_deps(monkeypatch):
    # Valid DailyForecast data
    daily_data = [{
        "date": "2023-01-01",
        "temp_min": 1.0,
        "temp_max": 10.0,
        "precipitation_sum": 0.5
    }]

    mocks = {
        "fetch_open_meteo": AsyncMock(return_value={
            "source": "openmeteo",
            "daily": daily_data
        }),
        "fetch_weatherapi": AsyncMock(return_value={
            "source": "weatherapi",
            "daily": daily_data
        }),
        "fetch_metno": AsyncMock(return_value={
            "source": "metno",
            "daily": daily_data
        }),
        "fetch_7timer": AsyncMock(return_value={
            "source": "7timer",
            "daily": daily_data
        }),
        "build_ensemble": AsyncMock(return_value=daily_data),
        "calibrate_forecast": MagicMock(return_value=[{
            "date": "2023-01-01",
            "tmin_calibrated": 1.0,
            "tmax_calibrated": 9.0,
            "prec_calibrated": 0.0
        }]),
        "save_forecast": AsyncMock(),
    }
    
    for name, mock in mocks.items():
        monkeypatch.setattr(f"services.scheduler.{name}", mock)
    
    # Mock settings
    monkeypatch.setattr("config.settings.LOCATIONS_CSV", "52.0,21.0; 1.0,1.0")
    monkeypatch.setattr("config.settings.FORECAST_DAYS", 3)
    
    return mocks

@pytest.mark.asyncio
async def test_run_once_flow(mock_scheduler_deps):
    await _run_once()
    
    mocks = mock_scheduler_deps
    
    # Should call all fetchers twice (once for each location in CSV)
    assert mocks["fetch_open_meteo"].call_count == 2
    assert mocks["build_ensemble"].call_count == 2
    assert mocks["calibrate_forecast"].call_count == 2
    assert mocks["save_forecast"].call_count == 2

@pytest.mark.asyncio
async def test_run_once_resilience(mock_scheduler_deps):
    # If one fetcher fails, others should proceed
    mocks = mock_scheduler_deps
    mocks["fetch_open_meteo"].side_effect = Exception("Boom")
    
    await _run_once()
    
    # Should still try to build ensemble with remaining sources
    assert mocks["build_ensemble"].call_count == 2
