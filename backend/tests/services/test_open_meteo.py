import pytest
from datetime import datetime as real_datetime, timezone

import services.open_meteo as om_module


class _FakeResponse:
    def __init__(self, payload: dict, *, status_ok: bool = True, raise_exc: Exception | None = None):
        self._payload = payload
        self._status_ok = status_ok
        self._raise_exc = raise_exc

    def raise_for_status(self):
        if self._raise_exc:
            raise self._raise_exc
        if not self._status_ok:
            raise RuntimeError("HTTP error")

    def json(self):
        return self._payload


class _FakeAsyncClient:
    last_get = None

    def __init__(self, *args, **kwargs):
        self._response = kwargs.pop("_response", None)
        self._raise_on_get = kwargs.pop("_raise_on_get", None)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def get(self, url, params=None):
        _FakeAsyncClient.last_get = (url, params or {})
        if self._raise_on_get:
            raise self._raise_on_get
        return self._response


def _freeze_now(monkeypatch, iso_date: str):
    fixed = real_datetime.fromisoformat(iso_date + "T12:00:00+00:00")

    class FakeDateTime(real_datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed

    monkeypatch.setattr(om_module, "datetime", FakeDateTime)


@pytest.mark.asyncio
async def test_fetch_open_meteo_success_builds_daily_and_sends_expected_params(monkeypatch):
    _freeze_now(monkeypatch, "2025-01-01")
    monkeypatch.setattr(om_module.settings, "OPENMETEO_FORECAST_URL", "https://example.invalid/forecast")

    payload = {
        "daily": {
            "time": ["2025-01-01", "2025-01-02", "2025-01-03"],
            "temperature_2m_max": [5, 6, 7],
            "temperature_2m_min": [0, 1, 2],
            "precipitation_sum": [0.1, 0.2, 0.3],
        }
    }
    fake_resp = _FakeResponse(payload, status_ok=True)

    monkeypatch.setattr(
        om_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await om_module.fetch_open_meteo(52.2, 21.0, days=2)
    assert out.source == "openmeteo"
    assert len(out.daily) == 2
    assert [d.date for d in out.daily] == ["2025-01-01", "2025-01-02"]
    assert out.daily[0].temp_min == pytest.approx(0.0)
    assert out.daily[0].temp_max == pytest.approx(5.0)
    assert out.daily[0].precipitation_sum == pytest.approx(0.1)

    url, params = _FakeAsyncClient.last_get
    assert url == "https://example.invalid/forecast"
    assert params["latitude"] == 52.2
    assert params["longitude"] == 21.0
    assert params["timezone"] == "UTC"
    assert params["daily"] == "temperature_2m_max,temperature_2m_min,precipitation_sum"
    assert params["start_date"] == "2025-01-01"
    assert params["end_date"] == "2025-01-02"


@pytest.mark.asyncio
async def test_fetch_open_meteo_precip_missing_defaults_to_zero(monkeypatch):
    _freeze_now(monkeypatch, "2025-01-01")
    monkeypatch.setattr(om_module.settings, "OPENMETEO_FORECAST_URL", "https://example.invalid/forecast")

    payload = {
        "daily": {
            "time": ["2025-01-01", "2025-01-02"],
            "temperature_2m_max": [5, 6],
            "temperature_2m_min": [0, 1],
        }
    }
    fake_resp = _FakeResponse(payload, status_ok=True)
    monkeypatch.setattr(
        om_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await om_module.fetch_open_meteo(1.0, 2.0, days=2)
    assert [d.precipitation_sum for d in out.daily] == [0.0, 0.0]


@pytest.mark.asyncio
async def test_fetch_open_meteo_http_error_returns_empty(monkeypatch):
    _freeze_now(monkeypatch, "2025-01-01")
    monkeypatch.setattr(om_module.settings, "OPENMETEO_FORECAST_URL", "https://example.invalid/forecast")

    fake_resp = _FakeResponse({}, status_ok=False)
    monkeypatch.setattr(
        om_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await om_module.fetch_open_meteo(1.0, 2.0, days=3)
    assert out.source == "openmeteo"
    assert out.daily == []


@pytest.mark.asyncio
async def test_fetch_open_meteo_network_exception_returns_empty(monkeypatch):
    _freeze_now(monkeypatch, "2025-01-01")
    monkeypatch.setattr(om_module.settings, "OPENMETEO_FORECAST_URL", "https://example.invalid/forecast")

    monkeypatch.setattr(
        om_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _raise_on_get=RuntimeError("boom")),
    )

    out = await om_module.fetch_open_meteo(1.0, 2.0, days=3)
    assert out.source == "openmeteo"
    assert out.daily == []


@pytest.mark.asyncio
async def test_fetch_open_meteo_history_success(monkeypatch):
    monkeypatch.setattr(om_module.settings, "OPENMETEO_HISTORY_URL", "https://example.invalid/history")

    payload = {
        "daily": {
            "time": ["2025-01-01", "2025-01-02"],
            "temperature_2m_min": [0, 1],
            "temperature_2m_max": [5, 6],
            "precipitation_sum": [0.1, 0.2],
        }
    }
    fake_resp = _FakeResponse(payload, status_ok=True)
    monkeypatch.setattr(
        om_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await om_module.fetch_open_meteo_history(52.2, 21.0, "2025-01-01", "2025-01-02")
    assert out.source == "open-meteo-history"
    assert len(out.daily) == 2
    assert out.daily[1].date == "2025-01-02"
    assert out.daily[1].temp_min == pytest.approx(1.0)
    assert out.daily[1].temp_max == pytest.approx(6.0)
    assert out.daily[1].precipitation_sum == pytest.approx(0.2)

    url, params = _FakeAsyncClient.last_get
    assert url == "https://example.invalid/history"
    assert params["latitude"] == 52.2
    assert params["longitude"] == 21.0
    assert params["start_date"] == "2025-01-01"
    assert params["end_date"] == "2025-01-02"
    assert params["timezone"] == "UTC"
    assert params["daily"] == "temperature_2m_min,temperature_2m_max,precipitation_sum"


@pytest.mark.asyncio
async def test_fetch_open_meteo_history_http_error_returns_empty(monkeypatch):
    monkeypatch.setattr(om_module.settings, "OPENMETEO_HISTORY_URL", "https://example.invalid/history")

    fake_resp = _FakeResponse({}, status_ok=False)
    monkeypatch.setattr(
        om_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await om_module.fetch_open_meteo_history(1.0, 2.0, "2025-01-01", "2025-01-02")
    assert out.source == "open-meteo-history"
    assert out.daily == []


@pytest.mark.asyncio
async def test_fetch_open_meteo_history_network_exception_returns_empty(monkeypatch):
    monkeypatch.setattr(om_module.settings, "OPENMETEO_HISTORY_URL", "https://example.invalid/history")

    monkeypatch.setattr(
        om_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _raise_on_get=RuntimeError("boom")),
    )

    out = await om_module.fetch_open_meteo_history(1.0, 2.0, "2025-01-01", "2025-01-02")
    assert out.source == "open-meteo-history"
    assert out.daily == []