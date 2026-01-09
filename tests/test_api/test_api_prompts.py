"""Tests for the prompts API endpoints."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.models.user import User
from backend.db.models.user_prompt import UserPrompt


class TestPromptsAPI:
    """Test cases for prompts API endpoints."""

    def test_list_prompts_empty(self, authenticated_client: TestClient):
        """Test listing prompts when none exist."""
        response = authenticated_client.get("/api/v1/prompts")

        assert response.status_code == 200
        data = response.json()
        assert data["items"] == []
        assert data["total"] == 0

    @pytest.mark.asyncio
    async def test_list_prompts_with_data(
        self,
        authenticated_client: TestClient,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test listing prompts when some exist."""
        # Create prompts directly in the database
        prompt = UserPrompt(
            user_id=test_user.id,
            prompt_type="relationship",
            question="How do you know John?",
            entity_name="John Doe",
            status="pending",
            priority=5,
        )
        db_session.add(prompt)
        await db_session.commit()

        response = authenticated_client.get("/api/v1/prompts")

        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["question"] == "How do you know John?"

    @pytest.mark.asyncio
    async def test_list_prompts_filter_by_type(
        self,
        authenticated_client: TestClient,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test filtering prompts by type."""
        # Create different types of prompts
        prompt1 = UserPrompt(
            user_id=test_user.id,
            prompt_type="relationship",
            question="Relationship?",
            status="pending",
        )
        prompt2 = UserPrompt(
            user_id=test_user.id,
            prompt_type="confirmation",
            question="Confirmation?",
            status="pending",
        )
        db_session.add_all([prompt1, prompt2])
        await db_session.commit()

        response = authenticated_client.get(
            "/api/v1/prompts",
            params={"prompt_type": "relationship"},
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["promptType"] == "relationship"

    def test_list_prompts_limit(self, authenticated_client: TestClient):
        """Test that limit parameter is respected."""
        response = authenticated_client.get(
            "/api/v1/prompts",
            params={"limit": 5},
        )

        assert response.status_code == 200

    def test_list_prompts_invalid_limit(self, authenticated_client: TestClient):
        """Test that invalid limit returns error."""
        response = authenticated_client.get(
            "/api/v1/prompts",
            params={"limit": 100},  # Max is 50
        )

        assert response.status_code == 422  # Validation error

    def test_get_prompt_stats(self, authenticated_client: TestClient):
        """Test getting prompt statistics."""
        response = authenticated_client.get("/api/v1/prompts/stats")

        assert response.status_code == 200
        data = response.json()
        assert "totalPending" in data
        assert "totalAnswered" in data
        assert "byType" in data

    def test_create_prompt(self, authenticated_client: TestClient):
        """Test creating a new prompt."""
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

    def test_create_prompt_with_options(self, authenticated_client: TestClient):
        """Test creating a prompt with custom options."""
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

    @pytest.mark.asyncio
    async def test_get_prompt_by_id(
        self,
        authenticated_client: TestClient,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test getting a specific prompt by ID."""
        prompt = UserPrompt(
            user_id=test_user.id,
            prompt_type="confirmation",
            question="Test question?",
            status="pending",
        )
        db_session.add(prompt)
        await db_session.commit()

        response = authenticated_client.get(f"/api/v1/prompts/{prompt.id}")

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(prompt.id)
        assert data["question"] == "Test question?"

    def test_get_prompt_not_found(self, authenticated_client: TestClient):
        """Test getting a non-existent prompt."""
        response = authenticated_client.get(f"/api/v1/prompts/{uuid4()}")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_respond_to_prompt(
        self,
        authenticated_client: TestClient,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test responding to a prompt."""
        prompt = UserPrompt(
            user_id=test_user.id,
            prompt_type="relationship",
            question="How do you know them?",
            status="pending",
        )
        db_session.add(prompt)
        await db_session.commit()

        response = authenticated_client.post(
            f"/api/v1/prompts/{prompt.id}/respond",
            json={"answer": "colleague"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["prompt"]["status"] == "answered"
        assert data["prompt"]["answer"] == "colleague"

    @pytest.mark.asyncio
    async def test_respond_to_prompt_with_custom(
        self,
        authenticated_client: TestClient,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test responding to a prompt with custom input."""
        prompt = UserPrompt(
            user_id=test_user.id,
            prompt_type="relationship",
            question="How do you know them?",
            status="pending",
            allow_custom=True,
        )
        db_session.add(prompt)
        await db_session.commit()

        response = authenticated_client.post(
            f"/api/v1/prompts/{prompt.id}/respond",
            json={
                "answer": "other",
                "customInput": "We went to school together",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["prompt"]["answer"] == "other"
        assert data["prompt"]["customInput"] == "We went to school together"

    def test_respond_to_prompt_not_found(self, authenticated_client: TestClient):
        """Test responding to a non-existent prompt."""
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

    @pytest.mark.asyncio
    async def test_skip_prompt(
        self,
        authenticated_client: TestClient,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test skipping a prompt."""
        prompt = UserPrompt(
            user_id=test_user.id,
            prompt_type="confirmation",
            question="Skip me?",
            status="pending",
        )
        db_session.add(prompt)
        await db_session.commit()

        response = authenticated_client.post(
            f"/api/v1/prompts/{prompt.id}/skip",
            json={"show_after_hours": 48},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["showAfter"] is not None

    @pytest.mark.asyncio
    async def test_skip_prompt_default_hours(
        self,
        authenticated_client: TestClient,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test skipping a prompt with default hours."""
        prompt = UserPrompt(
            user_id=test_user.id,
            prompt_type="confirmation",
            question="Skip me?",
            status="pending",
        )
        db_session.add(prompt)
        await db_session.commit()

        response = authenticated_client.post(
            f"/api/v1/prompts/{prompt.id}/skip",
        )

        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_dismiss_prompt(
        self,
        authenticated_client: TestClient,
        test_user: User,
        db_session: AsyncSession,
    ):
        """Test dismissing a prompt."""
        prompt = UserPrompt(
            user_id=test_user.id,
            prompt_type="confirmation",
            question="Dismiss me?",
            status="pending",
        )
        db_session.add(prompt)
        await db_session.commit()

        response = authenticated_client.post(f"/api/v1/prompts/{prompt.id}/dismiss")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "dismissed"

    def test_dismiss_prompt_not_found(self, authenticated_client: TestClient):
        """Test dismissing a non-existent prompt."""
        response = authenticated_client.post(f"/api/v1/prompts/{uuid4()}/dismiss")

        assert response.status_code == 404

    def test_generate_prompts(self, authenticated_client: TestClient):
        """Test generating prompts (may create 0 if no low-confidence entities)."""
        response = authenticated_client.post(
            "/api/v1/prompts/generate",
            json={"max_prompts": 10},
        )

        assert response.status_code == 200
        data = response.json()
        assert "promptsCreated" in data
        assert "message" in data

    def test_generate_prompts_default_max(self, authenticated_client: TestClient):
        """Test generating prompts with default max."""
        response = authenticated_client.post("/api/v1/prompts/generate")

        assert response.status_code == 200

    def test_generate_prompts_invalid_max(self, authenticated_client: TestClient):
        """Test that invalid max_prompts returns error."""
        response = authenticated_client.post(
            "/api/v1/prompts/generate",
            json={"max_prompts": 200},  # Max is 100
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
