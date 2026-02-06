"""Tests for memory dashboard API endpoints."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.db.models.user import User
from backend.dependencies import get_current_user
from backend.main import app
from backend.api.v1.memory_helpers import get_neo4j_service


def create_mock_user() -> User:
    """Create a mock user for testing."""
    return User(
        id=uuid4(),
        email="test@example.com",
        display_name="Test User",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


def create_auth_error():
    """Create an authentication error for unauthorized tests."""
    raise HTTPException(status_code=401, detail="Not authenticated")


def create_mock_neo4j_service(results_map=None):
    """Create a mock Neo4j service with configurable query results."""
    mock_service = MagicMock()
    mock_service.connect = AsyncMock()
    mock_service.close = AsyncMock()
    mock_service.is_connected = True

    # Default results for queries
    default_results = {
        "stats": [
            {
                "people_count": 10,
                "episode_count": 25,
                "knowledge_count": 5,
                "preference_count": 3,
            }
        ],
        "relationship_count": [{"relationship_count": 15}],
        "people_list": [],
        "people_count": [{"total": 0}],
        "episodes_list": [],
        "episodes_count": [{"total": 0}],
    }

    if results_map:
        default_results.update(results_map)

    async def mock_query(query: str, params=None):
        # Determine which result to return based on query content
        if "people_count" in query or "episode_count" in query:
            return default_results["stats"]
        elif "relationship_count" in query:
            return default_results["relationship_count"]
        elif "p:Entity" in query and "count(p)" in query:
            return default_results["people_count"]
        elif "p:Entity" in query:
            return default_results["people_list"]
        elif "e:Episode" in query and "count(e)" in query:
            return default_results["episodes_count"]
        elif "e:Episode" in query:
            return default_results["episodes_list"]
        elif "person_id" in (params or {}):
            return default_results.get("person_detail", [])
        return []

    mock_service.query = AsyncMock(side_effect=mock_query)
    return mock_service


class TestMemoryStatsEndpoint:
    """Tests for GET /api/v1/memory/stats endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    def test_get_stats_success(self, client, mock_user):
        """Test successful stats retrieval."""
        mock_neo4j = create_mock_neo4j_service()

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.get(
                "/api/v1/memory/stats",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()

            assert "people_count" in data
            assert "episode_count" in data
            assert "relationship_count" in data
            assert "knowledge_count" in data
            assert "preference_count" in data
            assert "last_sync" in data

            assert data["people_count"] == 10
            assert data["episode_count"] == 25
            assert data["relationship_count"] == 15
        finally:
            app.dependency_overrides.clear()

    def test_get_stats_unauthorized(self, client):
        """Test stats retrieval without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error

        try:
            response = client.get("/api/v1/memory/stats")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_get_stats_neo4j_not_connected(self, client, mock_user):
        """Test stats when Neo4j is not connected returns empty stats."""
        mock_neo4j = MagicMock()
        mock_neo4j.connect = AsyncMock()
        mock_neo4j.close = AsyncMock()
        mock_neo4j.is_connected = False

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.get(
                "/api/v1/memory/stats",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()

            # Should return empty/zero stats
            assert data["people_count"] == 0
            assert data["episode_count"] == 0
        finally:
            app.dependency_overrides.clear()


class TestPeopleListEndpoint:
    """Tests for GET /api/v1/memory/people endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    def test_list_people_success(self, client, mock_user):
        """Test successful people listing."""
        mock_neo4j = create_mock_neo4j_service({
            "people_list": [
                {
                    "id": "urn:continuum:entity:user1:person1",
                    "name": "John Doe",
                    "email": "john@example.com",
                    "company": "Acme Inc",
                    "title": "Engineer",
                    "relationship_type": "colleague",
                    "last_interaction": "2024-01-15T10:00:00Z",
                    "confidence": 0.9,
                }
            ],
            "people_count": [{"total": 1}],
        })

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.get(
                "/api/v1/memory/people",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()

            assert "items" in data
            assert "pagination" in data
            assert "total" in data["pagination"]

            assert len(data["items"]) == 1
            person = data["items"][0]
            assert person["name"] == "John Doe"
            assert person["email"] == "john@example.com"
        finally:
            app.dependency_overrides.clear()

    def test_list_people_with_pagination(self, client, mock_user):
        """Test people listing with pagination parameters."""
        mock_neo4j = create_mock_neo4j_service()

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.get(
                "/api/v1/memory/people",
                params={"page": 2, "page_size": 10},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["pagination"]["pageSize"] == 10
            assert data["pagination"]["page"] == 2
        finally:
            app.dependency_overrides.clear()

    def test_list_people_with_search(self, client, mock_user):
        """Test people listing with search query."""
        mock_neo4j = create_mock_neo4j_service()

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.get(
                "/api/v1/memory/people",
                params={"search": "John"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()

    def test_list_people_invalid_limit(self, client, mock_user):
        """Test listing with invalid limit (exceeds max)."""
        mock_neo4j = create_mock_neo4j_service()

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.get(
                "/api/v1/memory/people",
                params={"page_size": 300},  # Exceeds max of 200
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_list_people_unauthorized(self, client):
        """Test listing people without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error

        try:
            response = client.get("/api/v1/memory/people")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestPersonDetailsEndpoint:
    """Tests for GET /api/v1/memory/people/{person_id} endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    @pytest.fixture
    def person_id(self) -> str:
        """Create a test person UUID."""
        return "a1b2c3d4-e5f6-7890-abcd-ef1234567890"

    def test_get_person_success(self, client, mock_user, person_id):
        """Test successful person retrieval."""
        mock_neo4j = MagicMock()
        mock_neo4j.connect = AsyncMock()
        mock_neo4j.close = AsyncMock()
        mock_neo4j.is_connected = True

        async def mock_query(query: str, params=None):
            # Note: query receives URN internally but we mock the response
            return [
                {
                    "person": {
                        "id": f"urn:continuum:person:user1:{person_id}",
                        "canonical_name": "John Doe",
                        "email": "john@example.com",
                        "company": "Acme Inc",
                        "title": "Engineer",
                        "phone": "+1234567890",
                        "location": "San Francisco",
                        "notes": "Met at conference",
                        "aliases": '["Johnny", "J.Doe"]',
                        "tags": '["work", "tech"]',
                        "is_verified": False,
                        "confidence": 0.85,
                        "created_at": "2024-01-01T00:00:00Z",
                        "updated_at": "2024-01-15T00:00:00Z",
                        "version": 2,
                    },
                    "relationship_type": "colleague",
                    "episodes": [
                        {
                            "id": "urn:continuum:episode:user1:ep1",
                            "summary": "Weekly sync meeting",
                            "occurred_at": "2024-01-15T10:00:00Z",
                            "event_type": "meeting",
                            "participant_names": '["John Doe", "Jane Smith"]',
                            "significance": "moderate",
                        }
                    ],
                    "episode_count": 5,
                }
            ]

        mock_neo4j.query = AsyncMock(side_effect=mock_query)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.get(
                f"/api/v1/memory/people/{person_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()

            assert data["id"] == person_id
            assert data["name"] == "John Doe"
            assert data["email"] == "john@example.com"
            assert data["company"] == "Acme Inc"
            assert data["relationship_type"] == "colleague"
            assert len(data["aliases"]) == 2
            assert "Johnny" in data["aliases"]
            assert len(data["recent_episodes"]) == 1
            assert data["recent_episodes"][0]["summary"] == "Weekly sync meeting"
        finally:
            app.dependency_overrides.clear()

    def test_get_person_not_found(self, client, mock_user, person_id):
        """Test getting non-existent person."""
        mock_neo4j = MagicMock()
        mock_neo4j.connect = AsyncMock()
        mock_neo4j.close = AsyncMock()
        mock_neo4j.is_connected = True
        mock_neo4j.query = AsyncMock(return_value=[{"person": None}])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.get(
                f"/api/v1/memory/people/{person_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 404
        finally:
            app.dependency_overrides.clear()

    def test_get_person_unauthorized(self, client, person_id):
        """Test getting person without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error

        try:
            response = client.get(f"/api/v1/memory/people/{person_id}")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_get_person_neo4j_unavailable(self, client, mock_user, person_id):
        """Test getting person when Neo4j is not available."""
        mock_neo4j = MagicMock()
        mock_neo4j.connect = AsyncMock()
        mock_neo4j.close = AsyncMock()
        mock_neo4j.is_connected = False

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.get(
                f"/api/v1/memory/people/{person_id}",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 503
        finally:
            app.dependency_overrides.clear()


class TestEpisodesListEndpoint:
    """Tests for GET /api/v1/memory/episodes endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    def test_list_episodes_success(self, client, mock_user):
        """Test successful episodes listing."""
        mock_neo4j = MagicMock()
        mock_neo4j.connect = AsyncMock()
        mock_neo4j.close = AsyncMock()
        mock_neo4j.is_connected = True

        call_count = [0]

        async def mock_query(query: str, params=None):
            call_count[0] += 1
            if "count(e)" in query:
                return [{"total": 1}]
            return [
                {
                    "id": "urn:continuum:episode:user1:ep1",
                    "summary": "Team meeting",
                    "occurred_at": "2024-01-15T10:00:00Z",
                    "episode_type": "meeting",
                    "participant_names": '["John", "Jane"]',
                    "significance": "moderate",
                }
            ]

        mock_neo4j.query = AsyncMock(side_effect=mock_query)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.get(
                "/api/v1/memory/episodes",
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()

            assert "items" in data
            assert "pagination" in data
            assert "total" in data["pagination"]

            assert len(data["items"]) == 1
            episode = data["items"][0]
            assert episode["summary"] == "Team meeting"
            assert episode["episode_type"] == "meeting"
            assert episode["participant_count"] == 2
        finally:
            app.dependency_overrides.clear()

    def test_list_episodes_with_type_filter(self, client, mock_user):
        """Test episodes listing with type filter."""
        mock_neo4j = create_mock_neo4j_service()

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.get(
                "/api/v1/memory/episodes",
                params={"episode_type": "meeting"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()

    def test_list_episodes_with_pagination(self, client, mock_user):
        """Test episodes listing with pagination."""
        mock_neo4j = create_mock_neo4j_service()

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.get(
                "/api/v1/memory/episodes",
                params={"page": 3, "page_size": 25},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["pagination"]["pageSize"] == 25
            assert data["pagination"]["page"] == 3
        finally:
            app.dependency_overrides.clear()

    def test_list_episodes_unauthorized(self, client):
        """Test listing episodes without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error

        try:
            response = client.get("/api/v1/memory/episodes")
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()


class TestVerifyPersonEndpoint:
    """Tests for PUT /api/v1/memory/people/{person_id}/verify endpoint."""

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client."""
        return TestClient(app)

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    @pytest.fixture
    def person_id(self) -> str:
        """Create a test person UUID."""
        return "b2c3d4e5-f6a7-8901-bcde-f12345678901"

    def test_verify_person_success(self, client, mock_user, person_id):
        """Test successful person verification."""
        mock_neo4j = MagicMock()
        mock_neo4j.connect = AsyncMock()
        mock_neo4j.close = AsyncMock()
        mock_neo4j.is_connected = True

        call_count = [0]

        async def mock_query(query: str, params=None):
            call_count[0] += 1
            # Note: query receives URN internally but we mock the response
            person_urn = f"urn:continuum:person:user1:{person_id}"
            # First call: check existence
            if call_count[0] == 1:
                return [
                    {
                        "person": {
                            "id": person_urn,
                            "canonical_name": "John Doe",
                            "version": 1,
                        }
                    }
                ]
            # Second call: update
            return [
                {
                    "person": {
                        "id": person_urn,
                        "canonical_name": "John Smith",  # Updated name
                        "email": "john.smith@example.com",
                        "company": "NewCorp",
                        "is_verified": True,
                        "version": 2,
                        "updated_at": "2024-01-15T12:00:00Z",
                    }
                }
            ]

        mock_neo4j.query = AsyncMock(side_effect=mock_query)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.put(
                f"/api/v1/memory/people/{person_id}/verify",
                json={
                    "name": "John Smith",
                    "email": "john.smith@example.com",
                    "company": "NewCorp",
                },
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()

            assert data["success"] is True
            assert data["person"]["name"] == "John Smith"
            assert data["person"]["is_verified"] is True
            assert data["person"]["version"] == 2
        finally:
            app.dependency_overrides.clear()

    def test_verify_person_not_found(self, client, mock_user, person_id):
        """Test verifying non-existent person."""
        mock_neo4j = MagicMock()
        mock_neo4j.connect = AsyncMock()
        mock_neo4j.close = AsyncMock()
        mock_neo4j.is_connected = True
        mock_neo4j.query = AsyncMock(return_value=[{"person": None}])

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.put(
                f"/api/v1/memory/people/{person_id}/verify",
                json={"name": "Updated Name"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 404
        finally:
            app.dependency_overrides.clear()

    def test_verify_person_partial_update(self, client, mock_user, person_id):
        """Test verifying with partial update (only some fields)."""
        mock_neo4j = MagicMock()
        mock_neo4j.connect = AsyncMock()
        mock_neo4j.close = AsyncMock()
        mock_neo4j.is_connected = True

        call_count = [0]

        async def mock_query(query: str, params=None):
            call_count[0] += 1
            person_urn = f"urn:continuum:person:user1:{person_id}"
            if call_count[0] == 1:
                return [
                    {
                        "person": {
                            "id": person_urn,
                            "canonical_name": "John Doe",
                            "email": "john@example.com",
                            "version": 1,
                        }
                    }
                ]
            return [
                {
                    "person": {
                        "id": person_urn,
                        "canonical_name": "John Doe",  # Unchanged
                        "email": "newemail@example.com",  # Changed
                        "is_verified": True,
                        "version": 2,
                    }
                }
            ]

        mock_neo4j.query = AsyncMock(side_effect=mock_query)

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.put(
                f"/api/v1/memory/people/{person_id}/verify",
                json={"email": "newemail@example.com"},  # Only update email
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
        finally:
            app.dependency_overrides.clear()

    def test_verify_person_unauthorized(self, client, person_id):
        """Test verifying without authentication."""
        app.dependency_overrides[get_current_user] = create_auth_error

        try:
            response = client.put(
                f"/api/v1/memory/people/{person_id}/verify",
                json={"name": "Test"},
            )
            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    def test_verify_person_neo4j_unavailable(self, client, mock_user, person_id):
        """Test verifying when Neo4j is not available."""
        mock_neo4j = MagicMock()
        mock_neo4j.connect = AsyncMock()
        mock_neo4j.close = AsyncMock()
        mock_neo4j.is_connected = False

        app.dependency_overrides[get_current_user] = lambda: mock_user
        app.dependency_overrides[get_neo4j_service] = lambda: mock_neo4j

        try:
            response = client.put(
                f"/api/v1/memory/people/{person_id}/verify",
                json={"name": "Test"},
                headers={"Authorization": "Bearer test-token"},
            )

            assert response.status_code == 503
        finally:
            app.dependency_overrides.clear()


class TestMemorySchemas:
    """Tests for memory response schemas."""

    def test_memory_stats_schema(self):
        """Test MemoryStats schema structure."""
        from backend.api.v1.schemas.memory import MemoryStats

        stats = MemoryStats(
            people_count=10,
            episode_count=25,
            relationship_count=15,
            knowledge_count=5,
            preference_count=3,
        )

        assert stats.people_count == 10
        assert stats.last_sync is None

    def test_person_summary_schema(self):
        """Test PersonSummary schema structure."""
        from backend.api.v1.schemas.memory import PersonSummary

        person = PersonSummary(
            id="test-id",
            name="John Doe",
            email="john@example.com",
            company="Acme",
            title="Engineer",
            relationship_type="colleague",
            confidence=0.9,
        )

        assert person.name == "John Doe"
        assert person.confidence == 0.9

    def test_episode_summary_schema(self):
        """Test EpisodeSummary schema structure."""
        from backend.api.v1.schemas.memory import EpisodeSummary

        episode = EpisodeSummary(
            id="test-id",
            summary="Team meeting",
            episode_type="meeting",
            participant_count=3,
            significance="moderate",
        )

        assert episode.summary == "Team meeting"
        assert episode.participant_count == 3

    def test_person_detail_schema(self):
        """Test PersonDetail schema structure."""
        from backend.api.v1.schemas.memory import PersonDetail, EpisodeSummary

        person = PersonDetail(
            id="test-id",
            name="John Doe",
            email="john@example.com",
            aliases=["Johnny", "JD"],
            tags=["work", "tech"],
            is_verified=True,
            episode_count=5,
            recent_episodes=[
                EpisodeSummary(
                    id="ep-1",
                    summary="Meeting",
                    episode_type="meeting",
                    participant_count=2,
                    significance="minor",
                )
            ],
            version=2,
        )

        assert person.name == "John Doe"
        assert len(person.aliases) == 2
        assert len(person.recent_episodes) == 1
        assert person.is_verified is True

    def test_person_verify_request_schema(self):
        """Test PersonVerifyRequest schema structure."""
        from backend.api.v1.schemas.memory import PersonVerifyRequest

        request = PersonVerifyRequest(
            name="John Smith",
            email="john.smith@example.com",
        )

        assert request.name == "John Smith"
        assert request.company is None  # Optional field not set

    def test_person_list_response_schema(self):
        """Test PersonListResponse schema structure."""
        from backend.api.v1.schemas.memory import PersonListResponse, PersonSummary

        from backend.api.v1.schemas.common import PaginationMetadata
        response = PersonListResponse(
            items=[
                PersonSummary(id="1", name="John", confidence=0.9),
                PersonSummary(id="2", name="Jane", confidence=0.8),
            ],
            pagination=PaginationMetadata(
                total=2,
                page=1,
                page_size=50,
                total_pages=1,
                has_more=False,
            ),
        )

        assert len(response.items) == 2
        assert response.pagination.total == 2
