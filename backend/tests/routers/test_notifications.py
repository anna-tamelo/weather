import pytest
from fastapi.testclient import TestClient
from main import app
from unittest.mock import AsyncMock

client = TestClient(app)

@pytest.fixture
def mock_router_deps(monkeypatch):
    mocks = {
        "list_emails": AsyncMock(return_value=["a@a.com"]),
        "add_email": AsyncMock(return_value=["a@a.com", "b@b.com"]),
        "remove_email": AsyncMock(return_value=[]),
        "notify_event": AsyncMock(return_value={"status": "ok"}),
        "get_emails_for_event": AsyncMock(return_value=["a@a.com"]),
    }
    for name, mock in mocks.items():
        monkeypatch.setattr(f"routers.notifications.{name}", mock)
    return mocks

def test_get_subscribers(mock_router_deps):
    response = client.get("/notifications/email/subscribers")
    assert response.status_code == 200
    assert response.json() == {"emails": ["a@a.com"]}

def test_subscribe(mock_router_deps):
    payload = {"email": "b@b.com"}
    response = client.post("/notifications/email/subscribe", json=payload)
    assert response.status_code == 200
    assert "b@b.com" in response.json()["emails"]
    
    mock_router_deps["add_email"].assert_called_with("b@b.com")

def test_unsubscribe(mock_router_deps):
    payload = {"email": "a@a.com"}
    response = client.post("/notifications/email/unsubscribe", json=payload)
    assert response.status_code == 200
    mock_router_deps["remove_email"].assert_called_with("a@a.com")

def test_email_test(mock_router_deps):
    response = client.post("/notifications/email/test")
    assert response.status_code == 200
    mock_router_deps["notify_event"].assert_called()

def test_debug_recipients(mock_router_deps):
    response = client.get("/notifications/debug/recipients?event=test")
    assert response.status_code == 200
    assert response.json()["emails"] == ["a@a.com"]
