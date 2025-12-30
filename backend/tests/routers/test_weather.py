import asyncio
import pytest

import routers.weather as weather_module
from services.auth import get_current_user_optional
from schemas.weather import SourceForecast


def _calibrated_row(date: str) -> dict:
    return {
        "date": date,
        "tmin_calibrated": 1.0,
        "tmax_calibrated": 2.0,
        "prec_calibrated": 0.5,
    }


def _fake_source(source: str, dates=("2025-01-01", "2025-01-02")) -> dict:
    return {
        "source": source,
        "daily": [
            {"date": dates[0], "temp_min": 1.0, "temp_max": 3.0, "precipitation_sum": 0.0},
            {"date": dates[1], "temp_min": 2.0, "temp_max": 4.0, "precipitation_sum": 1.0},
        ],
    }


@pytest.mark.asyncio
async def test_forecast_success_4_sources_saves_history(client, monkeypatch):
    async def fake_open_meteo(lat, lon, days): return _fake_source("openmeteo")
    async def fake_weatherapi(lat, lon, days): return _fake_source("weatherapi")
    async def fake_metno(lat, lon, days): return _fake_source("metno")
    async def fake_7timer(lat, lon, days): return _fake_source("7timer")

    async def fake_build_ensemble(results, days):
        assert len(results) == 4
        return [
            {"date": "2025-01-01", "temp_min": 1.5, "temp_max": 3.5, "precipitation_sum": 0.2},
            {"date": "2025-01-02", "temp_min": 2.5, "temp_max": 4.5, "precipitation_sum": 0.8},
        ]

    def fake_calibrate_forecast(payload):
        assert "sources" in payload
        return [_calibrated_row("2025-01-01"), _calibrated_row("2025-01-02")]

    saved = {"called": False, "user_id": "unset"}

    async def fake_save_forecast(lat, lon, days, result, user_id=None):
        saved["called"] = True
        saved["user_id"] = user_id

    monkeypatch.setattr(weather_module, "fetch_open_meteo", fake_open_meteo)
    monkeypatch.setattr(weather_module, "fetch_weatherapi", fake_weatherapi)
    monkeypatch.setattr(weather_module, "fetch_metno", fake_metno)
    monkeypatch.setattr(weather_module, "fetch_7timer", fake_7timer)
    monkeypatch.setattr(weather_module, "build_ensemble", fake_build_ensemble)
    monkeypatch.setattr(weather_module, "calibrate_forecast", fake_calibrate_forecast)
    monkeypatch.setattr(weather_module, "save_forecast", fake_save_forecast)

    resp = await client.get("/forecast", params={"lat": 52.2297, "lon": 21.0122, "days": 3})
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["lat"] == 52.2297
    assert data["lon"] == 21.0122
    assert "base" in data and "sources" in data["base"]
    assert len(data["base"]["sources"]) == 4
    assert len(data["calibrated"]) == 2

    assert saved["called"] is True
    assert saved["user_id"] is None


@pytest.mark.asyncio
async def test_forecast_upstream_failure_returns_502(client, monkeypatch):
    async def boom(*args, **kwargs):
        raise Exception("upstream down")

    monkeypatch.setattr(weather_module, "fetch_open_meteo", boom)
    monkeypatch.setattr(weather_module, "fetch_weatherapi", boom)
    monkeypatch.setattr(weather_module, "fetch_metno", boom)
    monkeypatch.setattr(weather_module, "fetch_7timer", boom)

    resp = await client.get("/forecast", params={"lat": 1, "lon": 2, "days": 3})
    assert resp.status_code == 502
    assert "Failed to fetch upstream data" in resp.text


@pytest.mark.asyncio
async def test_forecast_calibration_runtime_error_returns_500(client, monkeypatch):
    async def ok_provider(*args, **kwargs):
        return _fake_source("x", dates=("2025-01-01", "2025-01-02"))

    async def fake_build_ensemble(results, days):
        return []

    def fake_calibrate_forecast(payload):
        raise RuntimeError("models not loaded")

    async def fake_save_forecast(*args, **kwargs):
        raise AssertionError("save_forecast should not be called on calibration failure")

    monkeypatch.setattr(weather_module, "fetch_open_meteo", ok_provider)
    monkeypatch.setattr(weather_module, "fetch_weatherapi", ok_provider)
    monkeypatch.setattr(weather_module, "fetch_metno", ok_provider)
    monkeypatch.setattr(weather_module, "fetch_7timer", ok_provider)
    monkeypatch.setattr(weather_module, "build_ensemble", fake_build_ensemble)
    monkeypatch.setattr(weather_module, "calibrate_forecast", fake_calibrate_forecast)
    monkeypatch.setattr(weather_module, "save_forecast", fake_save_forecast)

    resp = await client.get("/forecast", params={"lat": 1, "lon": 2, "days": 3})
    assert resp.status_code == 500
    assert "models not loaded" in resp.text


@pytest.mark.asyncio
async def test_forecast_notify_email_requires_login_returns_401(client, monkeypatch):
    async def ok_provider(*args, **kwargs):
        return _fake_source("x")

    async def fake_build_ensemble(results, days):
        return [{"date": "2025-01-01", "temp_min": 1, "temp_max": 2, "precipitation_sum": 0}]

    def fake_calibrate_forecast(payload):
        return [_calibrated_row("2025-01-01")]

    async def fake_save_forecast(*args, **kwargs):
        return None

    async def fake_send_email(*args, **kwargs):
        raise AssertionError("send_email should not be scheduled for anonymous notify_email")

    monkeypatch.setattr(weather_module, "fetch_open_meteo", ok_provider)
    monkeypatch.setattr(weather_module, "fetch_weatherapi", ok_provider)
    monkeypatch.setattr(weather_module, "fetch_metno", ok_provider)
    monkeypatch.setattr(weather_module, "fetch_7timer", ok_provider)
    monkeypatch.setattr(weather_module, "build_ensemble", fake_build_ensemble)
    monkeypatch.setattr(weather_module, "calibrate_forecast", fake_calibrate_forecast)
    monkeypatch.setattr(weather_module, "save_forecast", fake_save_forecast)
    monkeypatch.setattr(weather_module, "send_email", fake_send_email)

    resp = await client.get(
        "/forecast",
        params={"lat": 1, "lon": 2, "days": 3, "notify_email": "true"},
    )
    assert resp.status_code == 401
    assert "Login required" in resp.text


@pytest.mark.asyncio
async def test_forecast_notify_email_logged_in_schedules_email(app, client, monkeypatch):
    async def fake_user():
        return {"id": "u1", "email": "user@example.com", "login": "user"}

    app.dependency_overrides[get_current_user_optional] = fake_user

    async def ok_provider(*args, **kwargs):
        return _fake_source("x")

    async def fake_build_ensemble(results, days):
        return [{"date": "2025-01-01", "temp_min": 1, "temp_max": 2, "precipitation_sum": 0}]

    def fake_calibrate_forecast(payload):
        return [_calibrated_row("2025-01-01")]

    async def fake_save_forecast(*args, **kwargs):
        return None

    email_called = {"called": False, "to": None, "subject": None, "body": None}
    ev = asyncio.Event()

    async def fake_send_email(to_email: str, subject: str, body: str):
        email_called["called"] = True
        email_called["to"] = to_email
        email_called["subject"] = subject
        email_called["body"] = body
        ev.set()

    monkeypatch.setattr(weather_module, "fetch_open_meteo", ok_provider)
    monkeypatch.setattr(weather_module, "fetch_weatherapi", ok_provider)
    monkeypatch.setattr(weather_module, "fetch_metno", ok_provider)
    monkeypatch.setattr(weather_module, "fetch_7timer", ok_provider)
    monkeypatch.setattr(weather_module, "build_ensemble", fake_build_ensemble)
    monkeypatch.setattr(weather_module, "calibrate_forecast", fake_calibrate_forecast)
    monkeypatch.setattr(weather_module, "save_forecast", fake_save_forecast)
    monkeypatch.setattr(weather_module, "send_email", fake_send_email)

    resp = await client.get(
        "/forecast",
        params={"lat": 1, "lon": 2, "days": 3, "notify_email": "true"},
    )
    assert resp.status_code == 200, resp.text

    await asyncio.wait_for(ev.wait(), timeout=2.0)
    assert email_called["called"] is True
    assert email_called["to"] == "user@example.com"
    assert email_called["subject"] == "Your weather forecast"
    assert "Forecast for lat=1" in email_called["body"]


@pytest.mark.asyncio
async def test_history_success(client, monkeypatch):
    async def fake_history(lat, lon, start, end):
        return SourceForecast(**{
            "source": "open-meteo-history",
            "daily": [
                {"date": "2025-01-01", "temp_min": 1.0, "temp_max": 10.0, "precipitation_sum": 0.0},
                {"date": "2025-01-02", "temp_min": 2.0, "temp_max": 11.0, "precipitation_sum": 1.0},
            ],
        })

    monkeypatch.setattr(weather_module, "fetch_open_meteo_history", fake_history)

    resp = await client.get(
        "/history",
        params={"lat": 52.2, "lon": 21.0, "start": "2025-01-01", "end": "2025-01-02"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert len(data["ensemble"]) == 2
    assert len(data["sources"]) == 1


@pytest.mark.asyncio
async def test_history_upstream_failure_returns_502(client, monkeypatch):
    async def boom(*args, **kwargs):
        raise Exception("history upstream down")

    monkeypatch.setattr(weather_module, "fetch_open_meteo_history", boom)

    resp = await client.get(
        "/history",
        params={"lat": 1, "lon": 2, "start": "2025-01-01", "end": "2025-01-02"},
    )
    assert resp.status_code == 502
    assert "Failed to fetch upstream data" in resp.text


@pytest.mark.asyncio
async def test_forecast_history_mine_requires_login_returns_401(client, monkeypatch):
    async def fake_get_history(*args, **kwargs):
        raise AssertionError("Should not call DB when mine=true without auth")

    monkeypatch.setattr(weather_module, "get_forecast_history", fake_get_history)

    resp = await client.get("/forecast-history", params={"lat": 1, "lon": 2, "mine": "true"})
    assert resp.status_code == 401
    assert "Login required" in resp.text


@pytest.mark.asyncio
async def test_forecast_history_mine_success_passes_user_id(app, client, monkeypatch):
    async def fake_user():
        return {"id": "u1", "email": "user@example.com", "login": "user"}

    app.dependency_overrides[get_current_user_optional] = fake_user

    called = {"user_id": None}

    async def fake_get_history(lat, lon, user_id=None):
        called["user_id"] = user_id
        return [{"id": "h1", "lat": lat, "lon": lon, "days": 3, "timestamp": "2025-01-01T00:00:00Z"}]

    monkeypatch.setattr(weather_module, "get_forecast_history", fake_get_history)

    resp = await client.get("/forecast-history", params={"lat": 1, "lon": 2, "mine": "true"})
    assert resp.status_code == 200, resp.text
    assert called["user_id"] == "u1"
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_forecast_history_all_success(client, monkeypatch):
    async def fake_get_history(lat, lon, user_id=None):
        assert user_id is None
        return [{"id": "h1", "lat": lat, "lon": lon, "days": 3, "timestamp": "2025-01-01T00:00:00Z"}]

    monkeypatch.setattr(weather_module, "get_forecast_history", fake_get_history)

    resp = await client.get("/forecast-history", params={"lat": 1, "lon": 2})
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_compare_success(client, monkeypatch):
    async def fake_compare(**kwargs):
        return {
            "lat": kwargs["lat"],
            "lon": kwargs["lon"],
            "history_timestamp": None,
            "metrics": {
                "mae_temp_min": 1.0,
                "mae_temp_max": 1.0,
                "mae_precipitation_sum": 1.0,
                "count": 1,
            },
            "items": [
                {
                    "date": "2025-01-01",
                    "forecast_temp_min": 1.0,
                    "forecast_temp_max": 3.0,
                    "forecast_precipitation_sum": 0.5,
                    "actual_temp_min": 2.0,
                    "actual_temp_max": 4.0,
                    "actual_precipitation_sum": 0.0,
                    "delta_temp_min": -1.0,
                    "delta_temp_max": -1.0,
                    "delta_precipitation_sum": 0.5,
                }
            ],
        }

    monkeypatch.setattr(weather_module, "compare_forecast_to_actuals", fake_compare)

    resp = await client.get("/compare", params={"lat": 52.2, "lon": 21.0})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "metrics" in data
    assert "items" in data
    assert data["metrics"]["count"] == 1


@pytest.mark.asyncio
async def test_compare_failure_returns_502(client, monkeypatch):
    async def boom(**kwargs):
        raise Exception("compare failed")

    monkeypatch.setattr(weather_module, "compare_forecast_to_actuals", boom)

    resp = await client.get("/compare", params={"lat": 1, "lon": 2})
    assert resp.status_code == 502
    assert "Failed to compare forecast to actuals" in resp.text