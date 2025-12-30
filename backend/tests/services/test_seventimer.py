import pytest
from datetime import datetime as real_datetime, timezone

import services.seventimer as st_module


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
    last_get = None  # (url, params)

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


def _freeze_today(monkeypatch, iso_date: str):
    fixed_now = real_datetime.fromisoformat(iso_date + "T12:00:00+00:00")

    class FakeDateTime(real_datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_now

        @classmethod
        def strptime(cls, date_string, fmt):
            return real_datetime.strptime(date_string, fmt)

    monkeypatch.setattr(st_module, "datetime", FakeDateTime)


@pytest.mark.asyncio
async def test_fetch_7timer_success_aggregates_min_max_and_precip(monkeypatch):
    _freeze_today(monkeypatch, "2025-01-01")
    monkeypatch.setattr(st_module.settings, "SEVENTIMER_FORECAST_URL", "https://example.invalid/7timer")

    payload = {
        "init": "2025010100",
        "dataseries": [
            {"timepoint": 3, "temp2m": 2, "prec_amount": 1},
            {"timepoint": 0, "temp2m": 5, "prec_amount": 2},  # out of order to test sorting
            {"timepoint": 6, "temp2m": 1, "prec_amount": 0},  # last -> default step_h=3, code0 -> 0
        ],
    }

    fake_resp = _FakeResponse(payload, status_ok=True)
    monkeypatch.setattr(
        st_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await st_module.fetch_7timer(52.2, 21.0, days=1)
    assert out.source == "7timer"
    assert len(out.daily) == 1
    d = out.daily[0]
    assert d.date == "2025-01-01"
    assert d.temp_min == pytest.approx(1.0)
    assert d.temp_max == pytest.approx(5.0)
    assert d.precipitation_sum == pytest.approx(2.25)

    url, params = _FakeAsyncClient.last_get
    assert url == "https://example.invalid/7timer"
    assert params["lat"] == "52.200"
    assert params["lon"] == "21.000"
    assert params["product"] == "civil"
    assert params["output"] == "json"


@pytest.mark.asyncio
async def test_fetch_7timer_filters_out_past_dates(monkeypatch):
    _freeze_today(monkeypatch, "2025-01-02")
    monkeypatch.setattr(st_module.settings, "SEVENTIMER_FORECAST_URL", "https://example.invalid/7timer")

    payload = {
        "init": "2025010100",
        "dataseries": [
            {"timepoint": 0, "temp2m": 5, "prec_amount": 0},
            {"timepoint": 30, "temp2m": 7, "prec_amount": 0},
        ],
    }

    fake_resp = _FakeResponse(payload, status_ok=True)
    monkeypatch.setattr(
        st_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await st_module.fetch_7timer(1.0, 2.0, days=2)
    assert [d.date for d in out.daily] == ["2025-01-02"]


@pytest.mark.asyncio
async def test_fetch_7timer_missing_init_or_series_returns_empty(monkeypatch):
    _freeze_today(monkeypatch, "2025-01-01")
    monkeypatch.setattr(st_module.settings, "SEVENTIMER_FORECAST_URL", "https://example.invalid/7timer")

    fake_resp = _FakeResponse({"init": "2025010100", "dataseries": []}, status_ok=True)
    monkeypatch.setattr(
        st_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await st_module.fetch_7timer(1.0, 2.0, days=3)
    assert out.source == "7timer"
    assert out.daily == []


@pytest.mark.asyncio
async def test_fetch_7timer_http_error_returns_empty(monkeypatch):
    _freeze_today(monkeypatch, "2025-01-01")
    monkeypatch.setattr(st_module.settings, "SEVENTIMER_FORECAST_URL", "https://example.invalid/7timer")

    fake_resp = _FakeResponse({}, status_ok=False)
    monkeypatch.setattr(
        st_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await st_module.fetch_7timer(1.0, 2.0, days=3)
    assert out.source == "7timer"
    assert out.daily == []


@pytest.mark.asyncio
async def test_fetch_7timer_network_exception_returns_empty(monkeypatch):
    _freeze_today(monkeypatch, "2025-01-01")
    monkeypatch.setattr(st_module.settings, "SEVENTIMER_FORECAST_URL", "https://example.invalid/7timer")

    monkeypatch.setattr(
        st_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _raise_on_get=RuntimeError("boom")),
    )

    out = await st_module.fetch_7timer(1.0, 2.0, days=3)
    assert out.source == "7timer"
    assert out.daily == []


@pytest.mark.asyncio
async def test_fetch_7timer_invalid_prec_amount_treated_as_zero(monkeypatch):
    _freeze_today(monkeypatch, "2025-01-01")
    monkeypatch.setattr(st_module.settings, "SEVENTIMER_FORECAST_URL", "https://example.invalid/7timer")

    payload = {
        "init": "2025010100",
        "dataseries": [
            {"timepoint": 0, "temp2m": 5, "prec_amount": "??"},
            {"timepoint": 3, "temp2m": 4, "prec_amount": "??"},
        ],
    }

    fake_resp = _FakeResponse(payload, status_ok=True)
    monkeypatch.setattr(
        st_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await st_module.fetch_7timer(1.0, 2.0, days=1)
    assert len(out.daily) == 1
    assert out.daily[0].precipitation_sum == pytest.approx(0.0)