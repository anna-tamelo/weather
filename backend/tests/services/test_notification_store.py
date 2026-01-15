import pytest
import services.notification_store as json_store
import os

@pytest.fixture
def mock_store_path(tmp_path, monkeypatch):
    """
    Override the STORE_PATH in the module to point to a temporary file.
    """
    d = tmp_path / "subdir"
    d.mkdir()
    p = d / "test_emails.json"
    monkeypatch.setattr(json_store, "STORE_PATH", str(p))
    return p

@pytest.mark.asyncio
async def test_store_empty_initially(mock_store_path):
    emails = await json_store.list_emails()
    assert emails == []

@pytest.mark.asyncio
async def test_add_email(mock_store_path):
    await json_store.add_email("user@example.com")
    emails = await json_store.list_emails()
    assert emails == ["user@example.com"]

    # Deduplication check
    await json_store.add_email("user@example.com")
    emails = await json_store.list_emails()
    assert emails == ["user@example.com"]

@pytest.mark.asyncio
async def test_remove_email(mock_store_path):
    await json_store.add_email("a@a.com")
    await json_store.add_email("b@b.com")
    
    await json_store.remove_email("a@a.com")
    emails = await json_store.list_emails()
    assert emails == ["b@b.com"]

    # Removing non-existent
    await json_store.remove_email("z@z.com")
    emails = await json_store.list_emails()
    assert emails == ["b@b.com"]
