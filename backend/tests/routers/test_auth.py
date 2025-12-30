import pytest
from fastapi import FastAPI
from jose import jwt as jose_jwt

import routers.auth as auth_module
from routers.auth import router as auth_router


@pytest.fixture
def app() -> FastAPI:
    app = FastAPI()
    app.include_router(auth_router)
    return app


def _set_test_jwt(monkeypatch, *, secret: str = "test-secret", algorithm: str = "HS256"):
    monkeypatch.setattr(auth_module, "JWT_SECRET", secret)
    monkeypatch.setattr(auth_module, "JWT_ALGORITHM", algorithm)


@pytest.mark.asyncio
async def test_register_success_returns_token_and_calls_create_user(client, monkeypatch):
    _set_test_jwt(monkeypatch)

    async def fake_get_user_by_login(login: str):
        return None

    async def fake_get_user_by_email(email: str):
        return None

    created_args = {}

    async def fake_create_user(login: str, email: str, name, password_hash: str):
        created_args.update({"login": login, "email": email, "name": name, "password_hash": password_hash})
        return {"id": "u1", "login": login, "email": email, "name": name, "password_hash": password_hash}

    monkeypatch.setattr(auth_module, "get_user_by_login", fake_get_user_by_login)
    monkeypatch.setattr(auth_module, "get_user_by_email", fake_get_user_by_email)
    monkeypatch.setattr(auth_module, "create_user", fake_create_user)
    monkeypatch.setattr(auth_module, "_hash_password", lambda pw: "phash")

    resp = await client.post(
        "/auth/register",
        json={"login": "user", "email": "user@example.com", "name": "User", "password": "secretpw"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["token_type"] == "bearer"
    assert isinstance(data["access_token"], str) and data["access_token"]

    payload = jose_jwt.decode(data["access_token"], auth_module.JWT_SECRET, algorithms=[auth_module.JWT_ALGORITHM])
    assert payload.get("sub") == "u1"

    assert created_args["password_hash"] == "phash"
    assert created_args["login"] == "user"
    assert created_args["email"] == "user@example.com"


@pytest.mark.asyncio
async def test_register_conflict_login_taken(client, monkeypatch):
    async def fake_get_user_by_login(login: str):
        return {"id": "u_existing", "login": login}

    monkeypatch.setattr(auth_module, "get_user_by_login", fake_get_user_by_login)
    monkeypatch.setattr(auth_module, "get_user_by_email", lambda email: None)

    resp = await client.post(
        "/auth/register",
        json={"login": "user", "email": "user@example.com", "name": None, "password": "secretpw"},
    )
    assert resp.status_code == 409
    assert resp.json()["detail"] == "Login already taken"


@pytest.mark.asyncio
async def test_register_conflict_email_taken(client, monkeypatch):
    async def fake_get_user_by_login(login: str):
        return None

    async def fake_get_user_by_email(email: str):
        return {"id": "u_existing", "email": email}

    monkeypatch.setattr(auth_module, "get_user_by_login", fake_get_user_by_login)
    monkeypatch.setattr(auth_module, "get_user_by_email", fake_get_user_by_email)

    resp = await client.post(
        "/auth/register",
        json={"login": "user", "email": "user@example.com", "name": None, "password": "secretpw"},
    )
    assert resp.status_code == 409
    assert resp.json()["detail"] == "Email already registered"


@pytest.mark.asyncio
async def test_register_create_user_failure_returns_500(client, monkeypatch):
    async def fake_get_user_by_login(login: str):
        return None

    async def fake_get_user_by_email(email: str):
        return None

    async def fake_create_user(*args, **kwargs):
        return None

    monkeypatch.setattr(auth_module, "get_user_by_login", fake_get_user_by_login)
    monkeypatch.setattr(auth_module, "get_user_by_email", fake_get_user_by_email)
    monkeypatch.setattr(auth_module, "create_user", fake_create_user)
    monkeypatch.setattr(auth_module, "_hash_password", lambda pw: "phash")

    resp = await client.post(
        "/auth/register",
        json={"login": "user", "email": "user@example.com", "name": None, "password": "secretpw"},
    )
    assert resp.status_code == 500
    assert resp.json()["detail"] == "Failed to create user"


@pytest.mark.asyncio
async def test_login_success_returns_token(client, monkeypatch):
    _set_test_jwt(monkeypatch)

    async def fake_get_user_by_login(login: str):
        return {"id": "u1", "login": login, "email": "user@example.com", "password_hash": "phash"}

    monkeypatch.setattr(auth_module, "get_user_by_login", fake_get_user_by_login)
    monkeypatch.setattr(auth_module, "_verify_password", lambda pw, ph: pw == "pw" and ph == "phash")

    resp = await client.post("/auth/login", json={"login": "user", "password": "pw"})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    payload = jose_jwt.decode(data["access_token"], auth_module.JWT_SECRET, algorithms=[auth_module.JWT_ALGORITHM])
    assert payload.get("sub") == "u1"


@pytest.mark.asyncio
async def test_login_invalid_credentials_user_missing(client, monkeypatch):
    async def fake_get_user_by_login(login: str):
        return None

    monkeypatch.setattr(auth_module, "get_user_by_login", fake_get_user_by_login)

    resp = await client.post("/auth/login", json={"login": "user", "password": "pw"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid credentials"


@pytest.mark.asyncio
async def test_login_invalid_credentials_wrong_password(client, monkeypatch):
    async def fake_get_user_by_login(login: str):
        return {"id": "u1", "login": login, "email": "user@example.com", "password_hash": "phash"}

    monkeypatch.setattr(auth_module, "get_user_by_login", fake_get_user_by_login)
    monkeypatch.setattr(auth_module, "_verify_password", lambda pw, ph: False)

    resp = await client.post("/auth/login", json={"login": "user", "password": "pw"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid credentials"


@pytest.mark.asyncio
async def test_me_requires_auth(client):
    resp = await client.get("/auth/me")
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Not authenticated"


@pytest.mark.asyncio
async def test_me_success_with_valid_token(client, monkeypatch):
    _set_test_jwt(monkeypatch)

    async def fake_get_user_by_id(user_id: str):
        assert user_id == "u1"
        return {
            "id": "u1",
            "login": "user",
            "email": "user@example.com",
            "name": "User",
            "password_hash": "phash",
        }

    monkeypatch.setattr(auth_module, "get_user_by_id", fake_get_user_by_id)

    token = auth_module._create_access_token("u1")
    resp = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"id": "u1", "login": "user", "email": "user@example.com", "name": "User"}


@pytest.mark.asyncio
async def test_update_me_name_only_success(client, monkeypatch):
    _set_test_jwt(monkeypatch)

    calls = {"get_user_by_id": 0, "update_user": 0, "patch": None}

    async def fake_get_user_by_id(user_id: str):
        calls["get_user_by_id"] += 1
        if calls["get_user_by_id"] == 1:
            return {
                "id": "u1",
                "login": "user",
                "email": "user@example.com",
                "name": "Old",
                "password_hash": "phash",
            }
        return {"id": "u1", "login": "user", "email": "user@example.com", "name": "New"}

    async def fake_update_user(user_id: str, patch: dict):
        calls["update_user"] += 1
        calls["patch"] = patch
        return True

    monkeypatch.setattr(auth_module, "get_user_by_id", fake_get_user_by_id)
    monkeypatch.setattr(auth_module, "update_user", fake_update_user)

    token = auth_module._create_access_token("u1")
    resp = await client.patch(
        "/auth/me",
        json={"name": "New"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200, resp.text
    assert calls["update_user"] == 1
    assert calls["patch"] == {"name": "New"}
    assert resp.json()["name"] == "New"


@pytest.mark.asyncio
async def test_update_me_email_conflict_returns_409(client, monkeypatch):
    _set_test_jwt(monkeypatch)

    async def fake_get_user_by_id(user_id: str):
        return {"id": "u1", "login": "user", "email": "old@example.com", "name": None, "password_hash": "phash"}

    async def fake_get_user_by_email(email: str):
        return {"id": "u2", "email": email}

    monkeypatch.setattr(auth_module, "get_user_by_id", fake_get_user_by_id)
    monkeypatch.setattr(auth_module, "get_user_by_email", fake_get_user_by_email)

    token = auth_module._create_access_token("u1")
    resp = await client.patch(
        "/auth/me",
        json={"email": "new@example.com"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 409
    assert resp.json()["detail"] == "Email already registered"


@pytest.mark.asyncio
async def test_update_me_password_missing_current_password_returns_400(client, monkeypatch):
    _set_test_jwt(monkeypatch)

    async def fake_get_user_by_id(user_id: str):
        return {"id": "u1", "login": "user", "email": "user@example.com", "name": None, "password_hash": "phash"}

    monkeypatch.setattr(auth_module, "get_user_by_id", fake_get_user_by_id)

    token = auth_module._create_access_token("u1")
    resp = await client.patch(
        "/auth/me",
        json={"new_password": "newpass"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "current_password is required"


@pytest.mark.asyncio
async def test_update_me_password_wrong_current_password_returns_401(client, monkeypatch):
    _set_test_jwt(monkeypatch)

    async def fake_get_user_by_id(user_id: str):
        return {"id": "u1", "login": "user", "email": "user@example.com", "name": None, "password_hash": "phash"}

    monkeypatch.setattr(auth_module, "get_user_by_id", fake_get_user_by_id)
    monkeypatch.setattr(auth_module, "_verify_password", lambda pw, ph: False)

    token = auth_module._create_access_token("u1")
    resp = await client.patch(
        "/auth/me",
        json={"current_password": "bad", "new_password": "newpass"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid current_password"

@pytest.mark.asyncio
async def test_update_me_new_password_too_short_returns_422(client, monkeypatch):
    _set_test_jwt(monkeypatch)

    async def fake_get_user_by_id(user_id: str):
        return {"id": "u1", "login": "user", "email": "user@example.com", "name": None, "password_hash": "phash"}

    monkeypatch.setattr(auth_module, "get_user_by_id", fake_get_user_by_id)

    token = auth_module._create_access_token("u1")
    resp = await client.patch(
        "/auth/me",
        json={"current_password": "whatever", "new_password": "short"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 422

@pytest.mark.asyncio
async def test_update_me_no_changes_returns_current_user_without_db_update(client, monkeypatch):
    _set_test_jwt(monkeypatch)

    async def fake_get_user_by_id(user_id: str):
        return {"id": "u1", "login": "user", "email": "user@example.com", "name": "User", "password_hash": "phash"}

    update_called = {"called": False}

    async def fake_update_user(*args, **kwargs):
        update_called["called"] = True
        return True

    monkeypatch.setattr(auth_module, "get_user_by_id", fake_get_user_by_id)
    monkeypatch.setattr(auth_module, "update_user", fake_update_user)

    token = auth_module._create_access_token("u1")
    resp = await client.patch("/auth/me", json={}, headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert update_called["called"] is False
    assert resp.json() == {"id": "u1", "login": "user", "email": "user@example.com", "name": "User"}