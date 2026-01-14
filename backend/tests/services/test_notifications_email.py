import pytest
import os
from unittest.mock import AsyncMock
from services.notifications_email import send_email

@pytest.mark.asyncio
async def test_send_email_calls_smtp(monkeypatch):
    mock_send = AsyncMock()
    monkeypatch.setattr("aiosmtplib.send", mock_send)
    
    await send_email(
        subject="Test Subj",
        body="Test Body",
        to_emails=["test@example.com"]
    )
    
    assert mock_send.called
    args, kwargs = mock_send.call_args
    assert kwargs['hostname'] == os.getenv("SMTP_HOST")
    assert kwargs['username'] == os.getenv("SMTP_USER")
    
    msg = args[0]
    assert msg["To"] == "test@example.com"
    assert msg["Subject"] == "Test Subj"
