import pytest
from unittest.mock import MagicMock
from services.calibration import calibrate_forecast, load_models
import services.calibration

@pytest.fixture
def mock_joblib(monkeypatch):
    mock = MagicMock()
    monkeypatch.setattr("joblib.load", mock)
    return mock

def test_load_models_success(mock_joblib):
    mock_joblib.return_value = MagicMock()
    assert load_models("dummy_dir") is True
    assert services.calibration._MODEL_TMIN is not None

def test_load_models_fail(mock_joblib):
    mock_joblib.side_effect = Exception("Load failed")
    assert load_models("dummy_dir") is False
    assert services.calibration._MODEL_TMIN is None

def test_calibrate_forecast_no_models():
    # Ensure models are None
    services.calibration._MODEL_TMIN = None
    with pytest.raises(RuntimeError):
        calibrate_forecast({})

def test_calibrate_forecast_flow(mock_joblib):
    # Setup mock models
    mock_model = MagicMock()
    # mock predict returns list of values
    mock_model.predict.return_value = [10.0, 11.0, 12.0]
    
    mock_joblib.return_value = mock_model
    load_models("dummy")

    payload = {
        "lat": 52.0,
        "lon": 21.0,
        "ensemble": [
            {"date": "2023-01-01", "temp_min": 5, "temp_max": 10, "precipitation_sum": 0.1},
            {"date": "2023-01-02", "temp_min": 6, "temp_max": 11, "precipitation_sum": 0.2},
            {"date": "2023-01-03", "temp_min": 7, "temp_max": 12, "precipitation_sum": 0.3},
        ],
        "sources": []
    }

    result = calibrate_forecast(payload)
    
    assert len(result) == 3
    # Check calibrated values come from mock_model.predict
    assert result[0]["tmin_calibrated"] == 10.0
    assert result[0]["tmax_calibrated"] == 10.0 # Same mock used for all
