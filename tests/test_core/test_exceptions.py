"""Tests for custom exception hierarchy."""

import pytest

from backend.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ContinuumError,
    IntegrationError,
    NotFoundError,
    ProvenanceError,
    SyncError,
    ValidationError,
)


class TestContinuumError:
    """Test base ContinuumError."""

    def test_default_message(self):
        """Test default error message."""
        error = ContinuumError()
        assert error.message == "An error occurred"
        assert str(error) == "An error occurred"

    def test_custom_message(self):
        """Test custom error message."""
        error = ContinuumError("Custom error message")
        assert error.message == "Custom error message"
        assert str(error) == "Custom error message"


class TestExceptionInheritance:
    """Test that all exceptions inherit from ContinuumError."""

    def test_authentication_error_inheritance(self):
        """Test AuthenticationError inherits from ContinuumError."""
        error = AuthenticationError()
        assert isinstance(error, ContinuumError)
        assert isinstance(error, Exception)

    def test_authorization_error_inheritance(self):
        """Test AuthorizationError inherits from ContinuumError."""
        error = AuthorizationError()
        assert isinstance(error, ContinuumError)

    def test_not_found_error_inheritance(self):
        """Test NotFoundError inherits from ContinuumError."""
        error = NotFoundError("User")
        assert isinstance(error, ContinuumError)

    def test_validation_error_inheritance(self):
        """Test ValidationError inherits from ContinuumError."""
        error = ValidationError()
        assert isinstance(error, ContinuumError)

    def test_provenance_error_inheritance(self):
        """Test ProvenanceError inherits from ContinuumError."""
        error = ProvenanceError("some claim")
        assert isinstance(error, ContinuumError)

    def test_integration_error_inheritance(self):
        """Test IntegrationError inherits from ContinuumError."""
        error = IntegrationError("Google")
        assert isinstance(error, ContinuumError)

    def test_sync_error_inheritance(self):
        """Test SyncError inherits from ContinuumError."""
        error = SyncError("Gmail")
        assert isinstance(error, ContinuumError)


class TestAuthenticationError:
    """Test AuthenticationError."""

    def test_default_message(self):
        """Test default authentication error message."""
        error = AuthenticationError()
        assert "Authentication failed" in str(error)

    def test_custom_message(self):
        """Test custom authentication error message."""
        error = AuthenticationError("Invalid token")
        assert "Invalid token" in str(error)


class TestAuthorizationError:
    """Test AuthorizationError."""

    def test_default_message(self):
        """Test default authorization error message."""
        error = AuthorizationError()
        assert "Not authorized" in str(error)

    def test_custom_message(self):
        """Test custom authorization error message."""
        error = AuthorizationError("Insufficient permissions")
        assert "Insufficient permissions" in str(error)


class TestNotFoundError:
    """Test NotFoundError."""

    def test_resource_only(self):
        """Test error with resource name only."""
        error = NotFoundError("User")
        assert "User not found" in str(error)

    def test_resource_with_identifier(self):
        """Test error with resource and identifier."""
        error = NotFoundError("User", "abc-123")
        assert "User" in str(error)
        assert "abc-123" in str(error)
        assert "not found" in str(error)


class TestValidationError:
    """Test ValidationError."""

    def test_default_message(self):
        """Test default validation error message."""
        error = ValidationError()
        assert "Validation error" in str(error)

    def test_custom_message(self):
        """Test custom validation error message."""
        error = ValidationError("Email format is invalid")
        assert "Email format is invalid" in str(error)

    def test_with_field_name(self):
        """Test validation error with field name."""
        error = ValidationError("must be a valid email", field="email")
        assert "email" in str(error)
        assert "must be a valid email" in str(error)


class TestProvenanceError:
    """Test ProvenanceError - core to Continuum's no-hallucination guarantee."""

    def test_claim_stored(self):
        """Test that claim is stored on error."""
        error = ProvenanceError("John works at Acme")
        assert error.claim == "John works at Acme"

    def test_default_reason(self):
        """Test default reason message."""
        error = ProvenanceError("Some claim")
        assert error.reason == "No supporting evidence found"

    def test_custom_reason(self):
        """Test custom reason message."""
        error = ProvenanceError("Some claim", reason="Evidence is outdated")
        assert error.reason == "Evidence is outdated"

    def test_full_message_format(self):
        """Test full error message format."""
        error = ProvenanceError("User email is x@y.com", reason="Conflicting evidence")
        message = str(error)
        assert "Provenance check failed" in message
        assert "User email is x@y.com" in message
        assert "Conflicting evidence" in message


class TestIntegrationError:
    """Test IntegrationError."""

    def test_integration_name_in_message(self):
        """Test integration name appears in message."""
        error = IntegrationError("Google Calendar")
        assert "Google Calendar" in str(error)

    def test_custom_message(self):
        """Test custom integration error message."""
        error = IntegrationError("OpenAI", "Rate limit exceeded")
        message = str(error)
        assert "OpenAI" in message
        assert "Rate limit exceeded" in message


class TestSyncError:
    """Test SyncError."""

    def test_source_in_message(self):
        """Test source name appears in message."""
        error = SyncError("Gmail")
        assert "Gmail" in str(error)
        assert "Sync" in str(error)

    def test_custom_message(self):
        """Test custom sync error message."""
        error = SyncError("Google Contacts", "API quota exceeded")
        message = str(error)
        assert "Google Contacts" in message
        assert "API quota exceeded" in message


class TestExceptionRaising:
    """Test that exceptions can be raised and caught."""

    def test_catch_specific_exception(self):
        """Test catching specific exception type."""
        with pytest.raises(ProvenanceError) as exc_info:
            raise ProvenanceError("Test claim")
        assert "Test claim" in str(exc_info.value)

    def test_catch_as_base_exception(self):
        """Test catching derived exception as base type."""
        with pytest.raises(ContinuumError):
            raise AuthenticationError("Token expired")

    def test_catch_as_python_exception(self):
        """Test catching as standard Python Exception."""
        with pytest.raises(Exception):
            raise ValidationError("Invalid input")
