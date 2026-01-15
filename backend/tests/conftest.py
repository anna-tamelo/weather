import os
import pytest
from unittest.mock import MagicMock

@pytest.fixture(autouse=True)
def mock_env_vars(monkeypatch):
    """
    Automatically mock environment variables for all tests to prevent
    accidental loading of real .env files or missing env var errors.
    """
    monkeypatch.setenv("SMTP_HOST", "mock.smtp.host")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "mock_user")
    monkeypatch.setenv("SMTP_PASS", "mock_pass")
    monkeypatch.setenv("SMTP_FROM", "mock@example.com")
    monkeypatch.setenv("SUPABASE_URL", "https://mock.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "mock_key")
    monkeypatch.setenv("NOTIFICATIONS_STORE_PATH", "mock_store.json")

@pytest.fixture
def mock_supabase_request(monkeypatch):
    """
    Fixture to mock the _request function in services.supabase
    """
    from unittest.mock import AsyncMock
    mock_req = AsyncMock()
    # Patch where it is imported!
    monkeypatch.setattr("services.notification_settings_store._request", mock_req)
    return mock_req
