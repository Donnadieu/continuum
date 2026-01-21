"""Tests for the prompts API endpoints."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.db.models.user import User
from backend.db.models.user_prompt import UserPrompt
from backend.dependencies import get_current_user
from backend.main import app


def create_mock_user() -> User:
    """Create a mock user for testing."""
    return User(
        id=uuid4(),
        email="test@example.com",
        display_name="Test User",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


class TestPromptsAPI:
    """Test cases for prompts API endpoints."""

    @pytest.fixture
    def mock_user(self) -> User:
        """Create a mock user."""
        return create_mock_user()

    @pytest.fixture
    def authenticated_client(self, mock_user: User) -> TestClient:
        """Create an authenticated test client."""
        app.dependency_overrides[get_current_user] = lambda: mock_user
        client = TestClient(app)
        yield client
        app.dependency_overrides.clear()

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client without authentication."""
        return TestClient(app)

    def test_list_prompts_empty(self, authenticated_client: TestClient, mock_user: User):
        """Test listing prompts when none exist."""
        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService:
            mock_service = MagicMock()
            mock_service.get_pending_prompts = AsyncMock(return_value=[])
            mock_service.count_pending_prompts = AsyncMock(return_value=0)
            MockService.return_value = mock_service

            response = authenticated_client.get("/api/v1/prompts")

            assert response.status_code == 200
            data = response.json()
            assert data["items"] == []
            assert data["pagination"]["total"] == 0

    def test_list_prompts_with_data(self, authenticated_client: TestClient, mock_user: User):
        """Test listing prompts when some exist."""
        prompt = UserPrompt(
            id=uuid4(),
            user_id=mock_user.id,
            prompt_type="relationship",
            question="How do you know John?",
            entity_name="John Doe",
            status="pending",
            priority=5,
            allow_custom=True,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService:
            mock_service = MagicMock()
            mock_service.get_pending_prompts = AsyncMock(return_value=[prompt])
            mock_service.count_pending_prompts = AsyncMock(return_value=1)
            MockService.return_value = mock_service

            response = authenticated_client.get("/api/v1/prompts")

            assert response.status_code == 200
            data = response.json()
            assert len(data["items"]) == 1
            assert data["items"][0]["question"] == "How do you know John?"

    def test_list_prompts_filter_by_type(
        self, authenticated_client: TestClient, mock_user: User
    ):
        """Test filtering prompts by type."""
        prompt = UserPrompt(
            id=uuid4(),
            user_id=mock_user.id,
            prompt_type="relationship",
            question="Relationship?",
            status="pending",
            priority=0,
            allow_custom=True,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService:
            mock_service = MagicMock()
            mock_service.get_pending_prompts = AsyncMock(return_value=[prompt])
            mock_service.count_pending_prompts = AsyncMock(return_value=1)
            MockService.return_value = mock_service

            response = authenticated_client.get(
                "/api/v1/prompts",
                params={"prompt_type": "relationship"},
            )

            assert response.status_code == 200
            data = response.json()
            assert len(data["items"]) == 1
            assert data["items"][0]["promptType"] == "relationship"

    def test_list_prompts_limit(self, authenticated_client: TestClient, mock_user: User):
        """Test that limit parameter is respected."""
        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService:
            mock_service = MagicMock()
            mock_service.get_pending_prompts = AsyncMock(return_value=[])
            mock_service.count_pending_prompts = AsyncMock(return_value=0)
            MockService.return_value = mock_service

            response = authenticated_client.get(
                "/api/v1/prompts",
                params={"limit": 5},
            )

            assert response.status_code == 200

    def test_list_prompts_invalid_limit(self, authenticated_client: TestClient):
        """Test that invalid page_size returns error."""
        response = authenticated_client.get(
            "/api/v1/prompts",
            params={"page_size": 100},  # Max is 50
        )

        assert response.status_code == 422  # Validation error

    def test_get_prompt_stats(self, authenticated_client: TestClient, mock_user: User):
        """Test getting prompt statistics."""
        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService:
            mock_service = MagicMock()
            mock_service.get_prompt_stats = AsyncMock(
                return_value={
                    "total_pending": 5,
                    "total_answered": 10,
                    "total_skipped": 2,
                    "total_dismissed": 1,
                    "by_type": {"relationship": 3, "confirmation": 2},
                }
            )
            MockService.return_value = mock_service

            response = authenticated_client.get("/api/v1/prompts/stats")

            assert response.status_code == 200
            data = response.json()
            assert "totalPending" in data
            assert "totalAnswered" in data
            assert "byType" in data

    def test_create_prompt(self, authenticated_client: TestClient, mock_user: User):
        """Test creating a new prompt."""
        created_prompt = UserPrompt(
            id=uuid4(),
            user_id=mock_user.id,
            prompt_type="relationship",
            question="How do you know Jane?",
            entity_name="Jane Doe",
            entity_type="person",
            status="pending",
            priority=5,
            allow_custom=True,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService:
            mock_service = MagicMock()
            mock_service.create_prompt = AsyncMock(return_value=created_prompt)
            MockService.return_value = mock_service

            response = authenticated_client.post(
                "/api/v1/prompts",
                json={
                    "prompt_type": "relationship",
                    "question": "How do you know Jane?",
                    "entity_name": "Jane Doe",
                    "entity_type": "person",
                    "allow_custom": True,
                    "priority": 5,
                },
            )

            assert response.status_code == 201
            data = response.json()
            assert data["question"] == "How do you know Jane?"
            assert data["status"] == "pending"
            assert data["id"] is not None

    def test_create_prompt_with_options(
        self, authenticated_client: TestClient, mock_user: User
    ):
        """Test creating a prompt with custom options."""
        created_prompt = UserPrompt(
            id=uuid4(),
            user_id=mock_user.id,
            prompt_type="confirmation",
            question="Is this correct?",
            options=[
                {"value": "yes", "label": "Yes, correct"},
                {"value": "no", "label": "No, incorrect"},
            ],
            status="pending",
            priority=0,
            allow_custom=True,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService:
            mock_service = MagicMock()
            mock_service.create_prompt = AsyncMock(return_value=created_prompt)
            MockService.return_value = mock_service

            response = authenticated_client.post(
                "/api/v1/prompts",
                json={
                    "prompt_type": "confirmation",
                    "question": "Is this correct?",
                    "options": [
                        {"value": "yes", "label": "Yes, correct"},
                        {"value": "no", "label": "No, incorrect"},
                    ],
                },
            )

            assert response.status_code == 201
            data = response.json()
            assert len(data["options"]) == 2

    def test_create_prompt_invalid_type(self, authenticated_client: TestClient):
        """Test creating a prompt with missing required fields."""
        response = authenticated_client.post(
            "/api/v1/prompts",
            json={
                # Missing prompt_type and question
                "entity_name": "Test",
            },
        )

        assert response.status_code == 422

    def test_get_prompt_by_id(self, authenticated_client: TestClient, mock_user: User):
        """Test getting a specific prompt by ID."""
        prompt_id = uuid4()
        prompt = UserPrompt(
            id=prompt_id,
            user_id=mock_user.id,
            prompt_type="confirmation",
            question="Test question?",
            status="pending",
            priority=0,
            allow_custom=True,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService:
            mock_service = MagicMock()
            mock_service.get_prompt_by_id = AsyncMock(return_value=prompt)
            MockService.return_value = mock_service

            response = authenticated_client.get(f"/api/v1/prompts/{prompt_id}")

            assert response.status_code == 200
            data = response.json()
            assert data["id"] == str(prompt_id)
            assert data["question"] == "Test question?"

    def test_get_prompt_not_found(self, authenticated_client: TestClient, mock_user: User):
        """Test getting a non-existent prompt."""
        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService:
            mock_service = MagicMock()
            mock_service.get_prompt_by_id = AsyncMock(return_value=None)
            MockService.return_value = mock_service

            response = authenticated_client.get(f"/api/v1/prompts/{uuid4()}")

            assert response.status_code == 404

    def test_respond_to_prompt(self, authenticated_client: TestClient, mock_user: User):
        """Test responding to a prompt."""
        prompt_id = uuid4()
        answered_prompt = UserPrompt(
            id=prompt_id,
            user_id=mock_user.id,
            prompt_type="relationship",
            question="How do you know them?",
            status="answered",
            answer="colleague",
            priority=0,
            allow_custom=True,
            answered_at=datetime.now(timezone.utc),
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService, patch(
            "backend.api.v1.prompts.get_confidence_service"
        ) as mock_get_confidence:
            mock_service = MagicMock()
            mock_service.respond_to_prompt = AsyncMock(return_value=answered_prompt)
            MockService.return_value = mock_service

            mock_confidence = MagicMock()
            mock_confidence.apply_answer_to_graph = AsyncMock(return_value=False)
            mock_get_confidence.return_value = mock_confidence

            response = authenticated_client.post(
                f"/api/v1/prompts/{prompt_id}/respond",
                json={"answer": "colleague"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert data["prompt"]["status"] == "answered"
            assert data["prompt"]["answer"] == "colleague"

    def test_respond_to_prompt_with_custom(
        self, authenticated_client: TestClient, mock_user: User
    ):
        """Test responding to a prompt with custom input."""
        prompt_id = uuid4()
        answered_prompt = UserPrompt(
            id=prompt_id,
            user_id=mock_user.id,
            prompt_type="relationship",
            question="How do you know them?",
            status="answered",
            answer="other",
            custom_input="We went to school together",
            priority=0,
            allow_custom=True,
            answered_at=datetime.now(timezone.utc),
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService, patch(
            "backend.api.v1.prompts.get_confidence_service"
        ) as mock_get_confidence:
            mock_service = MagicMock()
            mock_service.respond_to_prompt = AsyncMock(return_value=answered_prompt)
            MockService.return_value = mock_service

            mock_confidence = MagicMock()
            mock_confidence.apply_answer_to_graph = AsyncMock(return_value=False)
            mock_get_confidence.return_value = mock_confidence

            response = authenticated_client.post(
                f"/api/v1/prompts/{prompt_id}/respond",
                json={
                    "answer": "other",
                    "customInput": "We went to school together",
                },
            )

            assert response.status_code == 200
            data = response.json()
            assert data["prompt"]["answer"] == "other"
            assert data["prompt"]["customInput"] == "We went to school together"

    def test_respond_to_prompt_not_found(
        self, authenticated_client: TestClient, mock_user: User
    ):
        """Test responding to a non-existent prompt."""
        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService:
            mock_service = MagicMock()
            mock_service.respond_to_prompt = AsyncMock(return_value=None)
            MockService.return_value = mock_service

            response = authenticated_client.post(
                f"/api/v1/prompts/{uuid4()}/respond",
                json={"answer": "yes"},
            )

            assert response.status_code == 404

    def test_respond_to_prompt_empty_answer(self, authenticated_client: TestClient):
        """Test that empty answer is rejected."""
        response = authenticated_client.post(
            f"/api/v1/prompts/{uuid4()}/respond",
            json={"answer": ""},
        )

        assert response.status_code == 422

    def test_skip_prompt(self, authenticated_client: TestClient, mock_user: User):
        """Test skipping a prompt."""
        prompt_id = uuid4()
        skipped_prompt = UserPrompt(
            id=prompt_id,
            user_id=mock_user.id,
            prompt_type="confirmation",
            question="Skip me?",
            status="skipped",
            priority=0,
            allow_custom=True,
            show_after=datetime.now(timezone.utc),
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService:
            mock_service = MagicMock()
            mock_service.skip_prompt = AsyncMock(return_value=skipped_prompt)
            MockService.return_value = mock_service

            response = authenticated_client.post(
                f"/api/v1/prompts/{prompt_id}/skip",
                json={"showAfterHours": 48},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["showAfter"] is not None

    def test_skip_prompt_default_hours(
        self, authenticated_client: TestClient, mock_user: User
    ):
        """Test skipping a prompt with default hours."""
        prompt_id = uuid4()
        skipped_prompt = UserPrompt(
            id=prompt_id,
            user_id=mock_user.id,
            prompt_type="confirmation",
            question="Skip me?",
            status="skipped",
            priority=0,
            allow_custom=True,
            show_after=datetime.now(timezone.utc),
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService:
            mock_service = MagicMock()
            mock_service.skip_prompt = AsyncMock(return_value=skipped_prompt)
            MockService.return_value = mock_service

            response = authenticated_client.post(
                f"/api/v1/prompts/{prompt_id}/skip",
            )

            assert response.status_code == 200

    def test_dismiss_prompt(self, authenticated_client: TestClient, mock_user: User):
        """Test dismissing a prompt."""
        prompt_id = uuid4()
        dismissed_prompt = UserPrompt(
            id=prompt_id,
            user_id=mock_user.id,
            prompt_type="confirmation",
            question="Dismiss me?",
            status="dismissed",
            priority=0,
            allow_custom=True,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService:
            mock_service = MagicMock()
            mock_service.dismiss_prompt = AsyncMock(return_value=dismissed_prompt)
            MockService.return_value = mock_service

            response = authenticated_client.post(f"/api/v1/prompts/{prompt_id}/dismiss")

            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "dismissed"

    def test_dismiss_prompt_not_found(
        self, authenticated_client: TestClient, mock_user: User
    ):
        """Test dismissing a non-existent prompt."""
        with patch(
            "backend.api.v1.prompts.PromptQueueService"
        ) as MockService:
            mock_service = MagicMock()
            mock_service.dismiss_prompt = AsyncMock(return_value=None)
            MockService.return_value = mock_service

            response = authenticated_client.post(f"/api/v1/prompts/{uuid4()}/dismiss")

            assert response.status_code == 404

    def test_generate_prompts(self, authenticated_client: TestClient, mock_user: User):
        """Test generating prompts (may create 0 if no low-confidence entities)."""
        with patch(
            "backend.api.v1.prompts.get_confidence_service"
        ) as mock_get_confidence:
            mock_service = AsyncMock()
            mock_service.generate_prompts_for_user = AsyncMock(return_value=5)
            mock_get_confidence.return_value = mock_service

            response = authenticated_client.post(
                "/api/v1/prompts/batch",
                json={"maxPrompts": 10},
            )

            assert response.status_code == 200
            data = response.json()
            assert "promptsCreated" in data
            assert "message" in data

    def test_generate_prompts_default_max(
        self, authenticated_client: TestClient, mock_user: User
    ):
        """Test generating prompts with default max."""
        with patch(
            "backend.api.v1.prompts.get_confidence_service"
        ) as mock_get_confidence:
            mock_service = AsyncMock()
            mock_service.generate_prompts_for_user = AsyncMock(return_value=0)
            mock_get_confidence.return_value = mock_service

            response = authenticated_client.post("/api/v1/prompts/batch")

            assert response.status_code == 200

    def test_generate_prompts_invalid_max(self, authenticated_client: TestClient):
        """Test that invalid max_prompts returns error."""
        response = authenticated_client.post(
            "/api/v1/prompts/batch",
            json={"maxPrompts": 200},  # Max is 100
        )

        assert response.status_code == 422

    def test_unauthenticated_access(self, client: TestClient):
        """Test that unauthenticated requests are rejected."""
        response = client.get("/api/v1/prompts")
        assert response.status_code == 401

        response = client.post("/api/v1/prompts", json={})
        assert response.status_code == 401

        response = client.get("/api/v1/prompts/stats")
        assert response.status_code == 401
