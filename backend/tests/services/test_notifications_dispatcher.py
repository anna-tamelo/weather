import pytest
from unittest.mock import MagicMock, AsyncMock
from services.notifications_dispatcher import send_due_notifications, _is_due
from datetime import datetime, timedelta, timezone

@pytest.fixture
def mock_dispatcher_deps(monkeypatch):
    mock_list = AsyncMock()
    mock_request = AsyncMock()
    mock_send = AsyncMock()
    mock_mark = AsyncMock()
    mock_get_forecast = AsyncMock()

    monkeypatch.setattr("services.notifications_dispatcher.list_settings_for_event", mock_list)
    monkeypatch.setattr("services.notifications_dispatcher._request", mock_request)
    monkeypatch.setattr("services.notifications_dispatcher.send_email", mock_send)
    monkeypatch.setattr("services.notifications_dispatcher.mark_notification_sent", mock_mark)
    monkeypatch.setattr("services.notifications_dispatcher.get_or_compute_forecast_for_location", mock_get_forecast)

    return mock_list, mock_request, mock_send, mock_mark, mock_get_forecast

def test_is_due_logic():
    now = datetime(2023, 1, 2, 12, 0, 0, tzinfo=timezone.utc)
    
    # Daily
    assert _is_due("daily", "2023-01-01T10:00:00+00:00", now) is True
    assert _is_due("daily", "2023-01-02T10:00:00+00:00", now) is False
    
    # Hourly
    assert _is_due("hourly", "2023-01-02T10:00:00+00:00", now) is True
    assert _is_due("hourly", "2023-01-02T11:30:00+00:00", now) is False
    
    # None
    assert _is_due("daily", None, now) is True

@pytest.mark.asyncio
async def test_send_due_notifications_flow(mock_dispatcher_deps):
    mock_list, mock_request, mock_send, mock_mark, mock_get_forecast = mock_dispatcher_deps
    
    # 1. Setup due settings
    mock_list.return_value = [
        {"user_id": "u1", "cadence": "daily", "last_sent_at": None, "location_label": "Home", "location_lat": 10, "location_lon": 20}
    ]
    
    # 2. Setup emails mapping
    mock_request.return_value = MagicMock(
        status_code=200,
        json=lambda: [{"id": "u1", "email": "u1@example.com"}]
    )
    
    # 3. Setup forecast
    mock_get_forecast.return_value = {"calibrated": [{"date": "2023-01-01", "tmin_calibrated": 10, "tmax_calibrated": 20, "prec_calibrated": 0}]}

    res = await send_due_notifications()
    
    assert res["status"] == "ok"
    assert res["sent"] == 1
    assert mock_send.called
    assert mock_mark.called 
    
    # Check email content roughly
    args, kwargs = mock_send.call_args
    assert kwargs["to_emails"] == ["u1@example.com"]
    assert "Weather update: Home" in kwargs["subject"]

@pytest.mark.asyncio
async def test_send_due_notifications_disabled(monkeypatch):
    monkeypatch.setattr("config.settings.NOTIFICATIONS_ENABLED", "false")
    res = await send_due_notifications()
    assert res["status"] == "disabled"
