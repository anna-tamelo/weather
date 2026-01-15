import pytest
from fastapi.testclient import TestClient
from main import app
from unittest.mock import AsyncMock

client = TestClient(app)

@pytest.fixture
def mock_scheduler_run(monkeypatch):
    mock = AsyncMock()
    monkeypatch.setattr("routers.scheduler._run_once", mock)
    return mock

def test_manual_run(mock_scheduler_run):
    response = client.post("/scheduler/run")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert mock_scheduler_run.called
