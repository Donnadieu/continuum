"""Tests for PersonExtractor entity extraction."""

import json
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
import pytest_asyncio

from backend.extractors.person import PersonExtractor, PERSON_EXTRACTION_PROMPT
from backend.memory.schemas.claim import VerificationStatus


@pytest.fixture
def mock_llm():
    """Create a mock LLM provider."""
    llm = AsyncMock()
    llm.generate = AsyncMock()
    llm.embed = AsyncMock(return_value=[0.1] * 1536)
    return llm


@pytest.fixture
def mock_storage():
    """Create a mock storage service."""
    storage = AsyncMock()
    storage.write_raw_data = AsyncMock(return_value="users/test/raw/person/test.json")
    storage.write_memory = AsyncMock(return_value="users/test/memories/person/test.json")
    return storage


@pytest.fixture
def mock_graph():
    """Create a mock Neo4j service."""
    graph = AsyncMock()
    graph.is_connected = True
    graph.index_record = AsyncMock()
    graph.create_relationship = AsyncMock()
    return graph


@pytest.fixture
def extractor(mock_llm, mock_storage, mock_graph):
    """Create a PersonExtractor with mocked dependencies."""
    return PersonExtractor(
        llm=mock_llm,
        storage=mock_storage,
        graph=mock_graph,
    )


@pytest.fixture
def sample_email_raw_data():
    """Sample raw email data for testing."""
    return {
        "source_type": "email",
        "source_integration": "gmail",
        "subject": "Project Update Meeting",
        "from": "john.smith@acme.com",
        "to": "jane.doe@company.com",
        "body": "Hi Jane,\n\nI wanted to follow up on our project discussion. John Smith from Acme Corp will be joining us as the new Product Manager. His email is john.smith@acme.com.\n\nBest regards,\nMike Johnson\nEngineering Lead",
        "date": "2024-01-15T10:30:00Z",
    }


@pytest.fixture
def sample_calendar_raw_data():
    """Sample raw calendar event data for testing."""
    return {
        "source_type": "calendar",
        "source_integration": "google_calendar",
        "title": "Team Sync Meeting",
        "description": "Weekly team sync with Sarah Chen (Tech Lead) and Bob Williams (Designer)",
        "attendees": [
            {"email": "sarah.chen@company.com", "name": "Sarah Chen"},
            {"email": "bob.williams@company.com", "name": "Bob Williams"},
        ],
        "date": "2024-01-16T14:00:00Z",
    }


@pytest.fixture
def llm_response_single_person():
    """LLM response with a single person."""
    return json.dumps([
        {
            "name": "John Smith",
            "email": "john.smith@acme.com",
            "role": "Product Manager",
            "organization": "Acme Corp",
            "context": "mentioned in email",
            "confidence": 0.95,
        }
    ])


@pytest.fixture
def llm_response_multiple_people():
    """LLM response with multiple people."""
    return json.dumps([
        {
            "name": "Sarah Chen",
            "email": "sarah.chen@company.com",
            "role": "Tech Lead",
            "organization": None,
            "context": "meeting attendee",
            "confidence": 0.9,
        },
        {
            "name": "Bob Williams",
            "email": "bob.williams@company.com",
            "role": "Designer",
            "organization": None,
            "context": "meeting attendee",
            "confidence": 0.9,
        },
    ])


class TestExtractFromRaw:
    """Tests for extract_from_raw method."""

    @pytest.mark.asyncio
    async def test_extract_single_person(
        self, extractor, mock_llm, sample_email_raw_data, llm_response_single_person
    ):
        """Test extracting a single person from email."""
        mock_llm.generate.return_value = llm_response_single_person
        user_id = str(uuid4())

        result = await extractor.extract_from_raw(user_id, sample_email_raw_data)

        assert len(result) == 1
        assert result[0]["name"] == "John Smith"
        assert result[0]["email"] == "john.smith@acme.com"
        assert result[0]["role"] == "Product Manager"
        assert result[0]["organization"] == "Acme Corp"
        assert result[0]["confidence"] == 0.95

    @pytest.mark.asyncio
    async def test_extract_multiple_people(
        self, extractor, mock_llm, sample_calendar_raw_data, llm_response_multiple_people
    ):
        """Test extracting multiple people from calendar event."""
        mock_llm.generate.return_value = llm_response_multiple_people
        user_id = str(uuid4())

        result = await extractor.extract_from_raw(user_id, sample_calendar_raw_data)

        assert len(result) == 2
        assert result[0]["name"] == "Sarah Chen"
        assert result[1]["name"] == "Bob Williams"

    @pytest.mark.asyncio
    async def test_extract_empty_result(self, extractor, mock_llm):
        """Test handling when no people are found."""
        mock_llm.generate.return_value = "[]"
        user_id = str(uuid4())
        raw_data = {"body": "This is a message with no people mentioned."}

        result = await extractor.extract_from_raw(user_id, raw_data)

        assert result == []

    @pytest.mark.asyncio
    async def test_extract_empty_raw_data(self, extractor):
        """Test handling empty raw data."""
        user_id = str(uuid4())

        with pytest.raises(ValueError, match="raw_data cannot be empty"):
            await extractor.extract_from_raw(user_id, {})

    @pytest.mark.asyncio
    async def test_extract_handles_llm_error(self, extractor, mock_llm, sample_email_raw_data):
        """Test graceful handling of LLM errors."""
        mock_llm.generate.side_effect = Exception("LLM API error")
        user_id = str(uuid4())

        result = await extractor.extract_from_raw(user_id, sample_email_raw_data)

        assert result == []

    @pytest.mark.asyncio
    async def test_extract_handles_invalid_json(self, extractor, mock_llm, sample_email_raw_data):
        """Test handling invalid JSON response from LLM."""
        mock_llm.generate.return_value = "This is not valid JSON"
        user_id = str(uuid4())

        result = await extractor.extract_from_raw(user_id, sample_email_raw_data)

        assert result == []

    @pytest.mark.asyncio
    async def test_extract_handles_markdown_wrapped_json(
        self, extractor, mock_llm, sample_email_raw_data
    ):
        """Test handling JSON wrapped in markdown code blocks."""
        mock_llm.generate.return_value = """```json
[{"name": "Test Person", "email": "test@example.com", "confidence": 0.8}]
```"""
        user_id = str(uuid4())

        result = await extractor.extract_from_raw(user_id, sample_email_raw_data)

        assert len(result) == 1
        assert result[0]["name"] == "Test Person"


class TestGetExcerpt:
    """Tests for _get_excerpt method."""

    @pytest.fixture
    def extractor_instance(self, mock_llm, mock_storage):
        """Create extractor for excerpt tests."""
        return PersonExtractor(llm=mock_llm, storage=mock_storage)

    def test_excerpt_with_name_in_middle(self, extractor_instance):
        """Test excerpt extraction when name is in the middle of content."""
        content = "A" * 200 + "John Smith is the project lead" + "B" * 200
        result = extractor_instance._llm_extractor.get_excerpt(content, "John Smith", context_chars=50)

        assert "John Smith" in result
        assert result.startswith("...")
        assert result.endswith("...")

    def test_excerpt_with_name_at_start(self, extractor_instance):
        """Test excerpt extraction when name is at the start."""
        content = "John Smith is the project lead and will be joining us for the meeting."
        result = extractor_instance._llm_extractor.get_excerpt(content, "John Smith", context_chars=50)

        assert "John Smith" in result
        assert not result.startswith("...")

    def test_excerpt_with_name_not_found(self, extractor_instance):
        """Test excerpt extraction when name is not found."""
        content = "This content does not contain the person's name anywhere."
        result = extractor_instance._llm_extractor.get_excerpt(content, "Jane Doe", context_chars=20)

        # Should return beginning of content
        assert result.startswith("This content")

    def test_excerpt_with_empty_content(self, extractor_instance):
        """Test excerpt extraction with empty content."""
        result = extractor_instance._llm_extractor.get_excerpt("", "John Smith")
        assert result == ""

    def test_excerpt_with_empty_name(self, extractor_instance):
        """Test excerpt extraction with empty name."""
        content = "Some content here"
        result = extractor_instance._llm_extractor.get_excerpt(content, "", context_chars=50)
        assert result == content

    def test_excerpt_case_insensitive(self, extractor_instance):
        """Test that excerpt extraction is case-insensitive."""
        content = "We had a meeting with JOHN SMITH yesterday about the project."
        result = extractor_instance._llm_extractor.get_excerpt(content, "john smith", context_chars=50)

        # Should still find the name
        assert "JOHN SMITH" in result


class TestCreatePersonWithProvenance:
    """Tests for _create_person_with_provenance method."""

    @pytest.mark.asyncio
    async def test_creates_all_record_types(self, extractor, sample_email_raw_data):
        """Test that all record types are created."""
        user_id = str(uuid4())
        person_data = {
            "name": "John Smith",
            "email": "john@example.com",
            "role": "Manager",
            "organization": "Acme",
            "context": "email sender",
            "confidence": 0.9,
        }

        result = await extractor._create_person_with_provenance(
            user_id=user_id,
            person_data=person_data,
            raw_data=sample_email_raw_data,
            source_id="source123",
        )

        assert "person" in result
        assert "evidence" in result
        assert "claim" in result

    @pytest.mark.asyncio
    async def test_person_record_structure(self, extractor, sample_email_raw_data):
        """Test the structure of the person record."""
        user_id = str(uuid4())
        person_data = {
            "name": "John Smith",
            "email": "john@example.com",
            "role": "Manager",
            "organization": "Acme",
            "confidence": 0.9,
        }

        result = await extractor._create_person_with_provenance(
            user_id=user_id,
            person_data=person_data,
            raw_data=sample_email_raw_data,
            source_id="source123",
        )

        person = result["person"]
        # Person is now a Pydantic model (PersonRecord)
        assert person.type_name == "PersonRecord"
        assert person.id.startswith("urn:continuum:person:")
        assert person.user_id == user_id
        assert person.canonical_name == "John Smith"
        assert "john@example.com" in person.emails
        assert person.current_title == "Manager"
        assert person.current_company == "Acme"

    @pytest.mark.asyncio
    async def test_evidence_record_structure(self, extractor, sample_email_raw_data):
        """Test the structure of the evidence record."""
        user_id = str(uuid4())
        person_data = {"name": "John Smith", "confidence": 0.9}

        result = await extractor._create_person_with_provenance(
            user_id=user_id,
            person_data=person_data,
            raw_data=sample_email_raw_data,
            source_id="source123",
        )

        evidence = result["evidence"]
        # Evidence is now a Pydantic model (EvidenceRecord)
        assert evidence.type_name == "EvidenceRecord"
        assert evidence.id.startswith("urn:continuum:evidence:")
        assert evidence.user_id == user_id
        assert evidence.source_type == "email"
        assert evidence.source_integration == "gmail"
        assert evidence.source_id == "source123"

    @pytest.mark.asyncio
    async def test_claim_record_structure(self, extractor, sample_email_raw_data):
        """Test the structure of the claim record."""
        user_id = str(uuid4())
        person_data = {
            "name": "John Smith",
            "role": "Manager",
            "organization": "Acme",
            "confidence": 0.85,
        }

        result = await extractor._create_person_with_provenance(
            user_id=user_id,
            person_data=person_data,
            raw_data=sample_email_raw_data,
            source_id="source123",
        )

        claim = result["claim"]
        # Claim is now a Pydantic model (ClaimRecord)
        assert claim.type_name == "ClaimRecord"
        assert claim.id.startswith("urn:continuum:claim:")
        assert claim.user_id == user_id
        assert claim.claim_type == "fact"
        assert claim.subject_type == "person"
        assert claim.confidence == 0.85
        assert claim.verification_status == VerificationStatus.UNVERIFIED
        assert len(claim.evidence) == 1

    @pytest.mark.asyncio
    async def test_claim_links_to_evidence(self, extractor, sample_email_raw_data):
        """Test that claim correctly references evidence."""
        user_id = str(uuid4())
        person_data = {"name": "John Smith", "confidence": 0.9}

        result = await extractor._create_person_with_provenance(
            user_id=user_id,
            person_data=person_data,
            raw_data=sample_email_raw_data,
            source_id="source123",
        )

        claim = result["claim"]
        evidence = result["evidence"]

        # Claim should reference the evidence (using Pydantic model attributes)
        assert claim.evidence[0].id == evidence.id
        assert claim.evidence[0].type == "EvidenceRecord"


class TestBuildClaimText:
    """Tests for _build_claim_text method."""

    @pytest.fixture
    def extractor_instance(self, mock_llm, mock_storage):
        """Create extractor for claim text tests."""
        return PersonExtractor(llm=mock_llm, storage=mock_storage)

    def test_basic_claim_text(self, extractor_instance):
        """Test basic claim text generation."""
        person_data = {"name": "John Smith"}
        result = extractor_instance._llm_extractor.build_claim_text(person_data)
        assert result == "John Smith is a person."

    def test_claim_text_with_role(self, extractor_instance):
        """Test claim text with role."""
        person_data = {"name": "John Smith", "role": "Product Manager"}
        result = extractor_instance._llm_extractor.build_claim_text(person_data)
        assert "who works as Product Manager" in result

    def test_claim_text_with_organization(self, extractor_instance):
        """Test claim text with organization."""
        person_data = {"name": "John Smith", "organization": "Acme Corp"}
        result = extractor_instance._llm_extractor.build_claim_text(person_data)
        assert "at Acme Corp" in result

    def test_claim_text_with_email(self, extractor_instance):
        """Test claim text with email."""
        person_data = {"name": "John Smith", "email": "john@example.com"}
        result = extractor_instance._llm_extractor.build_claim_text(person_data)
        assert "with email john@example.com" in result

    def test_claim_text_full(self, extractor_instance):
        """Test claim text with all fields."""
        person_data = {
            "name": "John Smith",
            "role": "Product Manager",
            "organization": "Acme Corp",
            "email": "john@example.com",
        }
        result = extractor_instance._llm_extractor.build_claim_text(person_data)

        assert "John Smith" in result
        assert "Product Manager" in result
        assert "Acme Corp" in result
        assert "john@example.com" in result


class TestExtractAndStore:
    """Tests for extract_and_store method."""

    @pytest.mark.asyncio
    async def test_extract_and_store_success(
        self,
        extractor,
        mock_llm,
        mock_storage,
        mock_graph,
        sample_email_raw_data,
        llm_response_single_person,
    ):
        """Test successful extraction and storage."""
        mock_llm.generate.return_value = llm_response_single_person
        user_id = str(uuid4())

        results = await extractor.extract_and_store(
            user_id=user_id,
            raw_data=sample_email_raw_data,
            source_id="email123",
        )

        assert len(results) == 1
        assert "person" in results[0]
        assert "evidence" in results[0]
        assert "claim" in results[0]

        # Verify storage was called (using write_memory for all record types)
        assert mock_storage.write_memory.call_count == 3  # evidence, claim, person

    @pytest.mark.asyncio
    async def test_extract_and_store_indexes_in_graph(
        self,
        extractor,
        mock_llm,
        mock_storage,
        mock_graph,
        sample_email_raw_data,
        llm_response_single_person,
    ):
        """Test that extracted people are indexed in Neo4j."""
        mock_llm.generate.return_value = llm_response_single_person
        user_id = str(uuid4())

        await extractor.extract_and_store(
            user_id=user_id,
            raw_data=sample_email_raw_data,
            source_id="email123",
        )

        # Verify graph indexing was called (once for evidence, once for person)
        assert mock_graph.index_record.call_count == 2
        # Find the PersonRecord call
        person_call = None
        for call in mock_graph.index_record.call_args_list:
            if call[1].get("record_type") == "PersonRecord":
                person_call = call[1]
                break
        assert person_call is not None, "PersonRecord index_record call not found"
        assert person_call["user_id"] == user_id

    @pytest.mark.asyncio
    async def test_extract_and_store_no_graph(
        self,
        mock_llm,
        mock_storage,
        sample_email_raw_data,
        llm_response_single_person,
    ):
        """Test extraction works without graph service."""
        mock_llm.generate.return_value = llm_response_single_person
        extractor = PersonExtractor(llm=mock_llm, storage=mock_storage, graph=None)
        user_id = str(uuid4())

        results = await extractor.extract_and_store(
            user_id=user_id,
            raw_data=sample_email_raw_data,
            source_id="email123",
        )

        assert len(results) == 1
        # Should complete without error even without graph

    @pytest.mark.asyncio
    async def test_extract_and_store_no_people_found(
        self, extractor, mock_llm, mock_storage
    ):
        """Test handling when no people are extracted."""
        mock_llm.generate.return_value = "[]"
        user_id = str(uuid4())

        results = await extractor.extract_and_store(
            user_id=user_id,
            raw_data={"body": "No people here"},
            source_id="email123",
        )

        assert results == []
        mock_storage.write_memory.assert_not_called()

    @pytest.mark.asyncio
    async def test_extract_and_store_continues_on_storage_error(
        self,
        extractor,
        mock_llm,
        mock_storage,
        llm_response_multiple_people,
        sample_calendar_raw_data,
    ):
        """Test that extraction continues if one storage write fails."""
        mock_llm.generate.return_value = llm_response_multiple_people
        # First person storage fails (on evidence write), second person succeeds
        mock_storage.write_memory.side_effect = [
            Exception("Storage error"),  # First person's evidence fails
            "path1",  # Second person's evidence
            "path2",  # Second person's claim
            "path3",  # Second person's person record
        ]
        user_id = str(uuid4())

        results = await extractor.extract_and_store(
            user_id=user_id,
            raw_data=sample_calendar_raw_data,
            source_id="event123",
        )

        # Should have results from successful extractions
        # First person fails, second succeeds
        assert len(results) == 1


class TestDuplicatePersonHandling:
    """Tests for handling duplicate person extraction."""

    @pytest.mark.asyncio
    async def test_extracts_same_person_from_multiple_sources(
        self,
        extractor,
        mock_llm,
        mock_storage,
        mock_graph,
    ):
        """Test extracting the same person from different sources creates separate records."""
        user_id = str(uuid4())

        # Same person mentioned in two different emails
        email1 = {
            "source_type": "email",
            "source_integration": "gmail",
            "body": "Meeting with John Smith from Acme Corp tomorrow.",
        }
        email2 = {
            "source_type": "email",
            "source_integration": "gmail",
            "body": "John Smith from Acme Corp sent the report.",
        }

        mock_llm.generate.return_value = json.dumps([
            {
                "name": "John Smith",
                "email": "john.smith@acme.com",
                "role": "Manager",
                "organization": "Acme Corp",
                "confidence": 0.9,
            }
        ])

        # Extract from first source
        results1 = await extractor.extract_and_store(
            user_id=user_id,
            raw_data=email1,
            source_id="email-1",
        )

        # Extract from second source
        results2 = await extractor.extract_and_store(
            user_id=user_id,
            raw_data=email2,
            source_id="email-2",
        )

        # Both should succeed (duplicate detection is a future feature)
        assert len(results1) == 1
        assert len(results2) == 1

        # Each extraction creates separate records (evidence from different sources)
        # Storage should be called 6 times total (2 x (evidence + claim + person))
        assert mock_storage.write_memory.call_count == 6

    @pytest.mark.asyncio
    async def test_extracts_different_people_with_same_name(
        self,
        extractor,
        mock_llm,
        mock_storage,
    ):
        """Test extracting different people with the same name."""
        user_id = str(uuid4())

        # Two different people named John Smith
        raw_data = {
            "source_type": "email",
            "source_integration": "gmail",
            "body": "John Smith from Acme Corp and John Smith from XYZ Inc both attended.",
        }

        mock_llm.generate.return_value = json.dumps([
            {
                "name": "John Smith",
                "email": "john.smith@acme.com",
                "organization": "Acme Corp",
                "confidence": 0.85,
            },
            {
                "name": "John Smith",
                "email": "j.smith@xyz.com",
                "organization": "XYZ Inc",
                "confidence": 0.85,
            },
        ])

        results = await extractor.extract_and_store(
            user_id=user_id,
            raw_data=raw_data,
            source_id="email-multi",
        )

        # Should extract both people as separate entities
        assert len(results) == 2

        # Both should be named John Smith but with different organizations
        # Person is now a PersonRecord Pydantic model
        names = [r["person"].canonical_name for r in results]
        orgs = [r["person"].current_company for r in results]
        assert names.count("John Smith") == 2
        assert "Acme Corp" in orgs
        assert "XYZ Inc" in orgs


class TestExtractContent:
    """Tests for _extract_content method."""

    @pytest.fixture
    def extractor_instance(self, mock_llm, mock_storage):
        """Create extractor for content extraction tests."""
        return PersonExtractor(llm=mock_llm, storage=mock_storage)

    def test_extract_body_field(self, extractor_instance):
        """Test extraction from body field."""
        raw_data = {"body": "Email content here"}
        result = extractor_instance._llm_extractor.extract_content(raw_data)
        assert result == "Email content here"

    def test_extract_content_field(self, extractor_instance):
        """Test extraction from content field."""
        raw_data = {"content": "Some content"}
        result = extractor_instance._llm_extractor.extract_content(raw_data)
        assert result == "Some content"

    def test_extract_from_email_fields(self, extractor_instance):
        """Test extraction from email-specific fields."""
        raw_data = {
            "subject": "Meeting Tomorrow",
            "from": "sender@example.com",
            "to": "recipient@example.com",
        }
        result = extractor_instance._llm_extractor.extract_content(raw_data)

        assert "Subject: Meeting Tomorrow" in result
        assert "From: sender@example.com" in result
        assert "To: recipient@example.com" in result

    def test_extract_from_calendar_fields(self, extractor_instance):
        """Test extraction from calendar-specific fields."""
        raw_data = {
            "title": "Team Meeting",
            "attendees": ["person1@example.com", "person2@example.com"],
        }
        result = extractor_instance._llm_extractor.extract_content(raw_data)

        assert "Title: Team Meeting" in result
        assert "Attendees:" in result

    def test_extract_empty_data(self, extractor_instance):
        """Test extraction from empty data."""
        raw_data = {}
        result = extractor_instance._llm_extractor.extract_content(raw_data)
        assert result == ""

    def test_extract_ignores_none_values(self, extractor_instance):
        """Test that None values are ignored when extracting content."""
        raw_data = {
            "subject": None,
            "from": "sender@example.com",
            "to": None,
            "body": None,
        }
        result = extractor_instance._llm_extractor.extract_content(raw_data)

        # Should only include fields with actual values
        assert "From: sender@example.com" in result
        assert "Subject: None" not in result
        assert "To: None" not in result

    def test_extract_ignores_empty_string_values(self, extractor_instance):
        """Test that empty string values are ignored when extracting content."""
        raw_data = {
            "subject": "",
            "from": "sender@example.com",
            "to": "",
            "body": "",
        }
        result = extractor_instance._llm_extractor.extract_content(raw_data)

        # Should only include fields with actual values
        assert "From: sender@example.com" in result
        # Empty strings should not produce "Subject: " lines
        assert "Subject:" not in result
        assert "To:" not in result

    def test_extract_ignores_empty_attendees_list(self, extractor_instance):
        """Test that empty attendees list is ignored."""
        raw_data = {
            "title": "Meeting",
            "attendees": [],
        }
        result = extractor_instance._llm_extractor.extract_content(raw_data)

        assert "Title: Meeting" in result
        # Empty attendees list should not produce "Attendees:" line
        assert "Attendees:" not in result

    def test_extract_from_contact_fields(self, extractor_instance):
        """Test extraction from contact-specific fields."""
        raw_data = {
            "name": "John Smith",
            "email": "john@example.com",
            "organization": "Acme Corp",
        }
        result = extractor_instance._llm_extractor.extract_content(raw_data)

        assert "Name: John Smith" in result
        assert "Email: john@example.com" in result
        assert "Organization: Acme Corp" in result

    def test_extract_from_contact_fields_ignores_falsy_values(self, extractor_instance):
        """Test that contact fields with falsy values are ignored."""
        raw_data = {
            "name": "John Smith",
            "email": None,
            "organization": "",
        }
        result = extractor_instance._llm_extractor.extract_content(raw_data)

        assert "Name: John Smith" in result
        assert "Email:" not in result
        assert "Organization:" not in result
