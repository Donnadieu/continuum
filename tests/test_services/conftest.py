"""Shared test fixtures for services tests.

This module provides common fixtures used across multiple test files
in the test_services directory to ensure DRY test code.
"""

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.fixture
def mock_storage():
    """Create a mock storage service.

    Returns a MagicMock with an async write_memory method that
    returns a sample path. Used by calendar_sync and contacts_sync tests.
    """
    storage = MagicMock()
    storage.write_memory = AsyncMock(return_value="memories/path.json")
    return storage


@pytest.fixture
def mock_credentials():
    """Create mock Google OAuth credentials.

    Returns a MagicMock with token and refresh_token attributes.
    Used by calendar_sync and contacts_sync tests.
    """
    creds = MagicMock()
    creds.token = "test-token"
    creds.refresh_token = "test-refresh-token"
    return creds
