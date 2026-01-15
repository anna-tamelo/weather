import pytest
from unittest.mock import MagicMock
from services.emailer import send_email

def test_send_email_synchronous(monkeypatch):
    mock_smtp_cls = MagicMock()
    mock_smtp_instance = MagicMock()
    mock_smtp_cls.return_value.__enter__.return_value = mock_smtp_instance
    
    monkeypatch.setattr("smtplib.SMTP", mock_smtp_cls)
    
    send_email("to@example.com", "Subj", "Body")
    
    assert mock_smtp_cls.called
    assert mock_smtp_instance.send_message.called
    msg = mock_smtp_instance.send_message.call_args[0][0]
    assert msg["To"] == "to@example.com"

def test_send_email_skips_if_no_host(monkeypatch):
    monkeypatch.setattr("services.emailer.SMTP_HOST", "")
    mock_smtp_cls = MagicMock()
    monkeypatch.setattr("smtplib.SMTP", mock_smtp_cls)
    
    send_email("to@example.com", "S", "B")
    
    assert not mock_smtp_cls.called
