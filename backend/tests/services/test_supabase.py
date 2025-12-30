import pytest

import services.supabase as sb_module


class _FakeResp:
    def __init__(self, status_code=200, json_data=None, text=""):
        self.status_code = status_code
        self._json_data = json_data if json_data is not None else []
        self.text = text

    def json(self):
        return self._json_data


def _set_config(monkeypatch, url="https://example.invalid", key="service-key"):
    monkeypatch.setattr(sb_module, "SUPABASE_URL", url)
    monkeypatch.setattr(sb_module, "SUPABASE_KEY", key)


def test_base_headers_contains_key_and_optional_prefer(monkeypatch):
    _set_config(monkeypatch, key="k")
    h = sb_module._base_headers()
    assert h["apikey"] == "k"
    assert h["Authorization"] == "Bearer k"
    assert h["Content-Type"] == "application/json"
    assert "Prefer" not in h

    h2 = sb_module._base_headers(prefer_return="minimal")
    assert h2["Prefer"] == "return=minimal"


def test_model_to_json_prefers_model_dump_dict_json(monkeypatch):
    class HasModelDump:
        def model_dump(self):
            return {"a": 1}

    class HasDict:
        def dict(self):
            return {"b": 2}

    class HasJson:
        def json(self):
            return '{"c": 3}'

    assert sb_module._model_to_json(HasModelDump()) == {"a": 1}
    assert sb_module._model_to_json(HasDict()) == {"b": 2}
    assert sb_module._model_to_json(HasJson()) == {"c": 3}
    assert sb_module._model_to_json({"raw": True}) == {"raw": True}


@pytest.mark.asyncio
async def test_request_raises_if_config_missing(monkeypatch):
    monkeypatch.setattr(sb_module, "SUPABASE_URL", None)
    monkeypatch.setattr(sb_module, "SUPABASE_KEY", None)

    with pytest.raises(RuntimeError):
        await sb_module._request("GET", "any")


@pytest.mark.asyncio
async def test_save_forecast_skips_when_config_missing(monkeypatch):
    monkeypatch.setattr(sb_module, "SUPABASE_URL", None)
    monkeypatch.setattr(sb_module, "SUPABASE_KEY", None)

    called = {"n": 0}

    async def fake_request(*args, **kwargs):
        called["n"] += 1
        return _FakeResp(201, json_data=[{}])

    monkeypatch.setattr(sb_module, "_request", fake_request)

    await sb_module.save_forecast(1.0, 2.0, 3, result={"x": 1}, user_id="u1")
    assert called["n"] == 0


@pytest.mark.asyncio
async def test_save_forecast_calls_request_with_payload_and_user_id(monkeypatch):
    _set_config(monkeypatch)

    captured = {}

    async def fake_request(method, table, *, params=None, json_body=None, prefer_return=None, timeout=10.0):
        captured.update(
            {
                "method": method,
                "table": table,
                "params": params,
                "json_body": json_body,
                "prefer_return": prefer_return,
                "timeout": timeout,
            }
        )
        return _FakeResp(204, json_data=None, text="")

    monkeypatch.setattr(sb_module, "_request", fake_request)

    await sb_module.save_forecast(1.0, 2.0, 3, result={"ok": True}, user_id="u1")

    assert captured["method"] == "POST"
    assert captured["table"] == "forecast_history"
    assert captured["prefer_return"] == "minimal"
    assert captured["json_body"]["lat"] == 1.0
    assert captured["json_body"]["lon"] == 2.0
    assert captured["json_body"]["days"] == 3
    assert captured["json_body"]["user_id"] == "u1"
    assert captured["json_body"]["raw_response"] == {"ok": True}


@pytest.mark.asyncio
async def test_get_forecast_history_success_returns_rows(monkeypatch):
    _set_config(monkeypatch)

    rows = [{"id": "1"}, {"id": "2"}]
    captured = {}

    async def fake_request(method, table, *, params=None, json_body=None, prefer_return=None, timeout=10.0):
        captured.update({"method": method, "table": table, "params": params})
        return _FakeResp(200, json_data=rows, text="")

    monkeypatch.setattr(sb_module, "_request", fake_request)

    out = await sb_module.get_forecast_history(52.2, 21.0)
    assert out == rows
    assert captured["method"] == "GET"
    assert captured["table"] == "forecast_history"
    assert captured["params"]["lat"] == "eq.52.2"
    assert captured["params"]["lon"] == "eq.21.0"
    assert captured["params"]["order"] == "timestamp.desc"


@pytest.mark.asyncio
async def test_get_forecast_history_filters_by_user_id(monkeypatch):
    _set_config(monkeypatch)

    captured = {}

    async def fake_request(method, table, *, params=None, json_body=None, prefer_return=None, timeout=10.0):
        captured["params"] = params
        return _FakeResp(200, json_data=[], text="")

    monkeypatch.setattr(sb_module, "_request", fake_request)

    await sb_module.get_forecast_history(1.0, 2.0, user_id="u1")
    assert captured["params"]["user_id"] == "eq.u1"


@pytest.mark.asyncio
async def test_get_forecast_history_non_200_returns_empty(monkeypatch):
    _set_config(monkeypatch)

    async def fake_request(*args, **kwargs):
        return _FakeResp(500, json_data={"err": True}, text="boom")

    monkeypatch.setattr(sb_module, "_request", fake_request)

    out = await sb_module.get_forecast_history(1.0, 2.0)
    assert out == []


@pytest.mark.asyncio
async def test_get_forecast_history_exception_returns_empty(monkeypatch):
    _set_config(monkeypatch)

    async def fake_request(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(sb_module, "_request", fake_request)

    out = await sb_module.get_forecast_history(1.0, 2.0)
    assert out == []


@pytest.mark.asyncio
async def test_get_user_by_login_success(monkeypatch):
    _set_config(monkeypatch)

    async def fake_request(method, table, *, params=None, **kwargs):
        assert method == "GET"
        assert table == "app_users"
        assert params["login"] == "eq.user"
        assert params["limit"] == "1"
        return _FakeResp(200, json_data=[{"id": "u1", "login": "user"}], text="")

    monkeypatch.setattr(sb_module, "_request", fake_request)

    out = await sb_module.get_user_by_login("user")
    assert out == {"id": "u1", "login": "user"}


@pytest.mark.asyncio
async def test_get_user_by_login_empty_rows_returns_none(monkeypatch):
    _set_config(monkeypatch)

    async def fake_request(*args, **kwargs):
        return _FakeResp(200, json_data=[], text="")

    monkeypatch.setattr(sb_module, "_request", fake_request)

    assert await sb_module.get_user_by_login("user") is None


@pytest.mark.asyncio
async def test_get_user_by_email_non_200_returns_none(monkeypatch):
    _set_config(monkeypatch)

    async def fake_request(*args, **kwargs):
        return _FakeResp(403, json_data={"err": True}, text="nope")

    monkeypatch.setattr(sb_module, "_request", fake_request)

    assert await sb_module.get_user_by_email("x@example.com") is None


@pytest.mark.asyncio
async def test_get_user_by_id_exception_returns_none(monkeypatch):
    _set_config(monkeypatch)

    async def fake_request(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(sb_module, "_request", fake_request)

    assert await sb_module.get_user_by_id("u1") is None


@pytest.mark.asyncio
async def test_create_user_success_returns_first_row(monkeypatch):
    _set_config(monkeypatch)

    captured = {}

    async def fake_request(method, table, *, params=None, json_body=None, prefer_return=None, **kwargs):
        captured.update({"method": method, "table": table, "json_body": json_body, "prefer_return": prefer_return})
        return _FakeResp(201, json_data=[{"id": "u1", "login": "user"}], text="")

    monkeypatch.setattr(sb_module, "_request", fake_request)

    out = await sb_module.create_user("user", "user@example.com", name=None, password_hash="phash")
    assert out == {"id": "u1", "login": "user"}
    assert captured["method"] == "POST"
    assert captured["table"] == "app_users"
    assert captured["prefer_return"] == "representation"
    assert captured["json_body"]["login"] == "user"
    assert captured["json_body"]["email"] == "user@example.com"
    assert captured["json_body"]["password_hash"] == "phash"
    assert "name" not in captured["json_body"]


@pytest.mark.asyncio
async def test_create_user_includes_name_when_provided(monkeypatch):
    _set_config(monkeypatch)

    async def fake_request(method, table, *, json_body=None, **kwargs):
        assert json_body["name"] == "User"
        return _FakeResp(201, json_data=[{"id": "u1"}], text="")

    monkeypatch.setattr(sb_module, "_request", fake_request)

    out = await sb_module.create_user("user", "user@example.com", name="User", password_hash="phash")
    assert out == {"id": "u1"}


@pytest.mark.asyncio
async def test_update_user_success_204_returns_true(monkeypatch):
    _set_config(monkeypatch)

    captured = {}

    async def fake_request(method, table, *, params=None, json_body=None, prefer_return=None, **kwargs):
        captured.update({"method": method, "table": table, "params": params, "json_body": json_body, "prefer_return": prefer_return})
        return _FakeResp(204, json_data=None, text="")

    monkeypatch.setattr(sb_module, "_request", fake_request)

    ok = await sb_module.update_user("u1", {"name": "New"})
    assert ok is True
    assert captured["method"] == "PATCH"
    assert captured["table"] == "app_users"
    assert captured["params"] == {"id": "eq.u1"}
    assert captured["prefer_return"] == "minimal"
    assert captured["json_body"] == {"name": "New"}


@pytest.mark.asyncio
async def test_update_user_non_200_returns_false(monkeypatch):
    _set_config(monkeypatch)

    async def fake_request(*args, **kwargs):
        return _FakeResp(500, json_data=None, text="boom")

    monkeypatch.setattr(sb_module, "_request", fake_request)

    ok = await sb_module.update_user("u1", {"name": "New"})
    assert ok is False