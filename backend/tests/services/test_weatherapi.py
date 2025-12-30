import pytest

import services.weatherapi as wa_module


class _FakeResponse:
    def __init__(self, payload: dict, *, status_ok: bool = True, raise_exc: Exception | None = None):
        self._payload = payload
        self._status_ok = status_ok
        self._raise_exc = raise_exc
        self.text = "fake"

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


@pytest.mark.asyncio
async def test_fetch_weatherapi_missing_api_key_returns_empty(monkeypatch):
    monkeypatch.delenv("WEATHERAPI_API_KEY", raising=False)
    out = await wa_module.fetch_weatherapi(52.2, 21.0, days=3)
    assert out.source == "weatherapi"
    assert out.daily == []


@pytest.mark.asyncio
async def test_fetch_weatherapi_success_parses_days(monkeypatch):
    monkeypatch.setenv("WEATHERAPI_API_KEY", "k")
    monkeypatch.setattr(wa_module.settings, "WEATHERAPI_FORECAST_URL", "https://example.invalid/weatherapi")

    payload = {
        "forecast": {
            "forecastday": [
                {"date": "2025-01-01", "day": {"mintemp_c": 1, "maxtemp_c": 5, "totalprecip_mm": 0.2}},
                {"date": "2025-01-02", "day": {"mintemp_c": 2, "maxtemp_c": 6}},
            ]
        }
    }

    fake_resp = _FakeResponse(payload, status_ok=True)
    monkeypatch.setattr(
        wa_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await wa_module.fetch_weatherapi(52.2, 21.0, days=2)

    assert out.source == "weatherapi"
    assert len(out.daily) == 2
    assert out.daily[0].date == "2025-01-01"
    assert out.daily[0].temp_min == pytest.approx(1.0)
    assert out.daily[0].temp_max == pytest.approx(5.0)
    assert out.daily[0].precipitation_sum == pytest.approx(0.2)

    assert out.daily[1].date == "2025-01-02"
    assert out.daily[1].precipitation_sum == pytest.approx(0.0)

    url, params = _FakeAsyncClient.last_get
    assert url == "https://example.invalid/weatherapi"
    assert params["key"] == "k"
    assert params["q"] == "52.2,21.0"
    assert params["days"] == 2
    assert params["aqi"] == "no"
    assert params["alerts"] == "no"


@pytest.mark.asyncio
async def test_fetch_weatherapi_http_error_returns_empty(monkeypatch):
    monkeypatch.setenv("WEATHERAPI_API_KEY", "k")
    monkeypatch.setattr(wa_module.settings, "WEATHERAPI_FORECAST_URL", "https://example.invalid/weatherapi")

    fake_resp = _FakeResponse({}, status_ok=False)
    monkeypatch.setattr(
        wa_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _response=fake_resp),
    )

    out = await wa_module.fetch_weatherapi(1.0, 2.0, days=3)
    assert out.source == "weatherapi"
    assert out.daily == []


@pytest.mark.asyncio
async def test_fetch_weatherapi_network_exception_returns_empty(monkeypatch):
    monkeypatch.setenv("WEATHERAPI_API_KEY", "k")
    monkeypatch.setattr(wa_module.settings, "WEATHERAPI_FORECAST_URL", "https://example.invalid/weatherapi")

    monkeypatch.setattr(
        wa_module.httpx,
        "AsyncClient",
        lambda *a, **kw: _FakeAsyncClient(*a, **kw, _raise_on_get=RuntimeError("boom")),
    )

    out = await wa_module.fetch_weatherapi(1.0, 2.0, days=3)
    assert out.source == "weatherapi"
    assert out.daily == []