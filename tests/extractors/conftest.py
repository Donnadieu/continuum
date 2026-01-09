"""Shared fixtures for extractor tests.

Consolidates common mock objects used across all extractor test files
to reduce duplication and ensure consistent test behavior.
"""

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest


@pytest.fixture
def mock_llm():
    """Create a mock LLM provider.

    Returns a MagicMock with async generate and embed methods
    suitable for testing all extractor classes.
    """
    llm = MagicMock()
    llm.generate = AsyncMock()
    llm.embed = AsyncMock(return_value=[0.1] * 1536)
    return llm


@pytest.fixture
def mock_storage():
    """Create a mock storage service.

    Returns a MagicMock with async write_memory and write_raw_data methods.
    Default return values simulate successful storage operations.
    """
    storage = MagicMock()
    storage.write_memory = AsyncMock(return_value="users/test/memories/type/test.json")
    storage.write_raw_data = AsyncMock(return_value="users/test/raw/type/test.json")
    storage.read_memory = AsyncMock(return_value=None)
    storage.list_memories = AsyncMock(return_value=[])
    return storage


@pytest.fixture
def mock_graph():
    """Create a mock Neo4j service.

    Returns a MagicMock simulating a connected Neo4j service with
    common graph operations mocked.
    """
    graph = MagicMock()
    graph.is_connected = True
    graph.connect = AsyncMock()
    graph.index_record = AsyncMock()
    graph.create_relationship = AsyncMock()
    graph.query = AsyncMock(return_value=[])
    graph.semantic_search = AsyncMock(return_value=[])
    return graph


@pytest.fixture
def mock_graph_disconnected():
    """Create a mock Neo4j service that is not connected.

    Useful for testing behavior when graph service is unavailable.
    """
    graph = MagicMock()
    graph.is_connected = False
    graph.connect = AsyncMock()
    return graph


@pytest.fixture
def test_user_id():
    """Generate a test user ID as string."""
    return str(uuid4())


@pytest.fixture
def sample_email_raw_data():
    """Sample raw email data for testing."""
    return {
        "source_type": "email",
        "source_integration": "gmail",
        "subject": "Project Update Meeting",
        "from": "john.smith@acme.com",
        "to": "jane.doe@company.com",
        "body": "Hi Jane,\n\nI wanted to follow up on our project discussion. "
        "John Smith from Acme Corp will be joining us as the new Product Manager. "
        "His email is john.smith@acme.com.\n\nBest regards,\nMike Johnson\nEngineering Lead",
        "date": "2024-01-15T10:30:00Z",
    }


@pytest.fixture
def sample_calendar_raw_data():
    """Sample raw calendar event data for testing."""
    return {
        "source_type": "calendar",
        "source_integration": "google_calendar",
        "id": "calendar-event-123",
        "title": "Team Sync Meeting",
        "summary": "Team Sync Meeting",
        "description": "Weekly team sync with Sarah Chen (Tech Lead) and Bob Williams (Designer)",
        "start": {"dateTime": "2024-01-16T14:00:00Z"},
        "end": {"dateTime": "2024-01-16T15:00:00Z"},
        "attendees": [
            {"email": "sarah.chen@company.com", "displayName": "Sarah Chen"},
            {"email": "bob.williams@company.com", "displayName": "Bob Williams"},
        ],
        "date": "2024-01-16T14:00:00Z",
    }


@pytest.fixture
def sample_note_raw_data():
    """Sample raw note data for testing."""
    return {
        "source_type": "note",
        "source_integration": "manual",
        "id": "note-123",
        "content": "Meeting notes: Discussed project timeline with team. "
        "Key decisions: Launch date set for Q2. "
        "Action items: Review budget by Friday.",
        "created_at": "2024-01-15T09:00:00Z",
    }
