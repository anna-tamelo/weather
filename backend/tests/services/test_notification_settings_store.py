import pytest
from unittest.mock import MagicMock
from services.notification_settings_store import (
    ensure_notification_settings,
    get_notification_settings,
    upsert_notification_settings,
    get_emails_for_event,
    list_settings_for_event
)

@pytest.mark.asyncio
async def test_ensure_notification_settings_creates_if_missing(mock_supabase_request):
    # First call checks if exists -> returns empty list (mocked response)
    mock_supabase_request.side_effect = [
        MagicMock(status_code=200, json=lambda: []),  # Check existence
        MagicMock(status_code=201)                   # Create
    ]
    
    await ensure_notification_settings("user123")
    
    assert mock_supabase_request.call_count == 2
    # Verify creation payload
    # Verify creation payload
    # call_args is (args, kwargs)
    # _request("POST", "notification_settings", json_body=...)
    call_args = mock_supabase_request.call_args_list[1]
    args, kwargs = call_args
    assert args[0] == 'POST'
    assert args[1] == 'notification_settings'
    assert kwargs['json_body']['user_id'] == 'user123'

@pytest.mark.asyncio
async def test_ensure_notification_settings_skips_if_exists(mock_supabase_request):
    # Returns existing row
    mock_supabase_request.return_value = MagicMock(status_code=200, json=lambda: [{"user_id": "user123"}])
    
    await ensure_notification_settings("user123")
    
    assert mock_supabase_request.call_count == 1
    # Should not call POST

@pytest.mark.asyncio
async def test_get_notification_settings(mock_supabase_request):
    # 1. ensure_notification_settings -> exists
    # 2. get_notification_settings -> returns data
    mock_supabase_request.side_effect = [
        MagicMock(status_code=200, json=lambda: [{"user_id": "u1"}]), # ensure check
        MagicMock(status_code=200, json=lambda: [{"user_id": "u1", "cadence": "hourly"}]) # get
    ]

    settings = await get_notification_settings("u1")
    assert settings["cadence"] == "hourly"

@pytest.mark.asyncio
async def test_get_emails_for_event(mock_supabase_request):
    # 1. list user_ids for event
    # 2. list emails for user_ids
    mock_supabase_request.side_effect = [
        MagicMock(status_code=200, json=lambda: [{"user_id": "u1"}, {"user_id": "u2"}]),
        MagicMock(status_code=200, json=lambda: [{"email": "u1@e.com"}, {"email": "u2@e.com"}])
    ]

    emails = await get_emails_for_event("test_event")
    assert len(emails) == 2
    assert "u1@e.com" in emails

@pytest.mark.asyncio
async def test_upsert_notification_settings(mock_supabase_request):
    mock_supabase_request.return_value = MagicMock(
        status_code=200,
        json=lambda: [{"user_id": "u1", "cadence": "weekly"}]
    )

    res = await upsert_notification_settings("u1", {"cadence": "weekly"})
    assert res["cadence"] == "weekly"
    
    args, kwargs = mock_supabase_request.call_args
    assert args[0] == 'POST'
    assert kwargs['json_body']['cadence'] == 'weekly'
