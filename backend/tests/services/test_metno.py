import os
import pytest
from datetime import datetime as real_datetime, timezone

import services.metno as metno_module


class _FakeResponse:
    def __init__(self, payload: dict, status_ok: bool = True, raise_exc: Exception | None = None):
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

    async def get(self, url, params=None, headers=None):
        _FakeAsyncClient.last_get = (url, params or {}, headers or {})
        if self._raise_on_get:
            raise self._raise_on_get
        return self._response


def _freeze_today(monkeypatch, iso_date: str):
    fixed = real_datetime.fromisoformat(iso_date + "T12:00:00+00:00")

    class FakeDateTime(real_datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed

    monkeypatch.setattr(metno_module, "datetime", FakeDateTime)


def test_pick_precip_amount_prefers_first_available_key():
    data = {
        "next_6_hours": {"details": {"precipitation_amount": 2.5}},
        "next_1_hours": {"details": {"precipitation_amount": 0.5}},
    }
    assert metno_module._pick_precip_amount(data) == 0.5


def test_pick_precip_amount_invalid_value_returns_zero():
    data = {"next_1_hours": {"details": {"precipitation_amount": "NaN??"}}}
    assert metno_module._pick_precip_amount(data) == 0.0


def test_pick_precip_amount_missing_returns_zero():
    assert metno_module._pick_precip_amount({}) == 0.0


@pytest.mark.asyncio
async def test_fetch_metno_success_aggregates_min_max_and_precip(monkeypatch):
    _freeze_today(monkeypatch, "2025-01-01")
    monkeypatch.setattr(metno_module.settings, "METNO_FORECAST_URL", "https://example.invalid/metno")

    monkeypatch.delenv("METNO_USER_AGENT", raising=False)

    payload = {
        "properties": {
            "timeseries": [
                {
                    "time": "2025-01-01T00:00:00Z",
                    "data": {
                        "instant": {"details": {"air_temperature": 5.0}},
                        "next_1_hours": {"details": {"precipitation_amount": 0.5}},
                    },
                },
                {
                    "time": "2025-01-01T06:00:00Z",
                    "data": {
                        "instant": {"details": {"air_temperature": 1.0}},
                        "next_6_hours": {"details": {"precipitation_amount": 1.0}},
                    },
                },
                {
                    "time": "2025-01-02T00:00:00Z",
                    "data": {
                        "instant": {"details": {"air_temperature": 3.0}},
                        "next_12_hours": {"details": {"precipitation_amount": 2.0}},
                    },
                },
            ]
        }
    }

    fake_resp = _FakeResponse(payload, status_ok=True)
    monkeypatch.setattr(
        metno_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await metno_module.fetch_metno(52.2, 21.0, days=2)

    assert out.source == "metno"
    assert [d.date for d in out.daily] == ["2025-01-01", "2025-01-02"]

    d1 = out.daily[0]
    assert d1.temp_min == pytest.approx(1.0)
    assert d1.temp_max == pytest.approx(5.0)
    assert d1.precipitation_sum == pytest.approx(1.5)

    d2 = out.daily[1]
    assert d2.temp_min == pytest.approx(3.0)
    assert d2.temp_max == pytest.approx(3.0)
    assert d2.precipitation_sum == pytest.approx(2.0)

    url, params, headers = _FakeAsyncClient.last_get
    assert url == "https://example.invalid/metno"
    assert params["lat"] == "52.2000"
    assert params["lon"] == "21.0000"
    assert "User-Agent" in headers
    assert "zprp-z25-pogoda/1.0" in headers["User-Agent"]
    assert headers.get("Accept") == "application/json"


@pytest.mark.asyncio
async def test_fetch_metno_uses_env_user_agent_when_set(monkeypatch):
    _freeze_today(monkeypatch, "2025-01-01")
    monkeypatch.setattr(metno_module.settings, "METNO_FORECAST_URL", "https://example.invalid/metno")
    monkeypatch.setenv("METNO_USER_AGENT", "MY-UA")

    payload = {"properties": {"timeseries": []}}
    fake_resp = _FakeResponse(payload, status_ok=True)

    monkeypatch.setattr(
        metno_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await metno_module.fetch_metno(1.0, 2.0, days=1)
    assert out.source == "metno"
    assert out.daily == []

    _, _, headers = _FakeAsyncClient.last_get
    assert headers["User-Agent"] == "MY-UA"


@pytest.mark.asyncio
async def test_fetch_metno_no_timeseries_returns_empty(monkeypatch):
    _freeze_today(monkeypatch, "2025-01-01")
    monkeypatch.setattr(metno_module.settings, "METNO_FORECAST_URL", "https://example.invalid/metno")

    payload = {"properties": {"timeseries": []}}
    fake_resp = _FakeResponse(payload, status_ok=True)

    monkeypatch.setattr(
        metno_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await metno_module.fetch_metno(1.0, 2.0, days=3)
    assert out.source == "metno"
    assert out.daily == []


@pytest.mark.asyncio
async def test_fetch_metno_http_error_returns_empty(monkeypatch):
    _freeze_today(monkeypatch, "2025-01-01")
    monkeypatch.setattr(metno_module.settings, "METNO_FORECAST_URL", "https://example.invalid/metno")

    fake_resp = _FakeResponse({}, status_ok=False)
    monkeypatch.setattr(
        metno_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await metno_module.fetch_metno(1.0, 2.0, days=3)
    assert out.source == "metno"
    assert out.daily == []


@pytest.mark.asyncio
async def test_fetch_metno_network_exception_returns_empty(monkeypatch):
    _freeze_today(monkeypatch, "2025-01-01")
    monkeypatch.setattr(metno_module.settings, "METNO_FORECAST_URL", "https://example.invalid/metno")

    monkeypatch.setattr(
        metno_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _raise_on_get=RuntimeError("boom")),
    )

    out = await metno_module.fetch_metno(1.0, 2.0, days=3)
    assert out.source == "metno"
    assert out.daily == []