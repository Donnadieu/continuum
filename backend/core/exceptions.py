"""Custom exceptions for Continuum.

All exceptions extend ContinuumError and include:
- error_type: Machine-readable error identifier
- status_code: HTTP status code for API responses
- message: Human-readable error message
- details: Optional dict with additional context
"""

from typing import Any


class ContinuumError(Exception):
    """Base exception for all Continuum errors.

    Attributes:
        error_type: Machine-readable error identifier (e.g., "authentication_error")
        status_code: HTTP status code for API responses
        message: Human-readable error message
        details: Optional dict with additional context
    """

    error_type: str = "continuum_error"
    status_code: int = 500

    def __init__(
        self,
        message: str = "An error occurred",
        details: dict[str, Any] | None = None,
    ):
        self.message = message
        self.details = details
        super().__init__(self.message)


class AuthenticationError(ContinuumError):
    """Raised when authentication fails."""

    error_type = "authentication_error"
    status_code = 401

    def __init__(
        self,
        message: str = "Authentication failed",
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, details)


class AuthorizationError(ContinuumError):
    """Raised when user is not authorized for an action."""

    error_type = "authorization_error"
    status_code = 403

    def __init__(
        self,
        message: str = "Not authorized",
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, details)


class NotFoundError(ContinuumError):
    """Raised when a requested resource is not found."""

    error_type = "not_found"
    status_code = 404

    def __init__(
        self,
        resource: str,
        identifier: str | None = None,
        details: dict[str, Any] | None = None,
    ):
        message = f"{resource} not found"
        if identifier:
            message = f"{resource} with id '{identifier}' not found"
        super().__init__(message, details)


class ValidationError(ContinuumError):
    """Raised when input validation fails."""

    error_type = "validation_error"
    status_code = 422

    def __init__(
        self,
        message: str = "Validation error",
        field: str | None = None,
        details: dict[str, Any] | None = None,
    ):
        if field:
            message = f"{field}: {message}"
        super().__init__(message, details)


class ProvenanceError(ContinuumError):
    """
    Raised when a claim cannot be verified with evidence.

    This is the core error for Continuum's no-hallucination guarantee.
    Every claim must be traceable to evidence, or this error is raised.
    """

    error_type = "provenance_error"
    status_code = 422

    def __init__(
        self,
        claim: str,
        reason: str = "No supporting evidence found",
        details: dict[str, Any] | None = None,
    ):
        self.claim = claim
        self.reason = reason
        message = f"Provenance check failed for claim '{claim}': {reason}"
        super().__init__(message, details)


class IntegrationError(ContinuumError):
    """Raised when an external integration fails."""

    error_type = "integration_error"
    status_code = 502

    def __init__(
        self,
        integration: str,
        message: str = "Integration error",
        details: dict[str, Any] | None = None,
    ):
        super().__init__(f"{integration}: {message}", details)


class SyncError(ContinuumError):
    """Raised when data synchronization fails."""

    error_type = "sync_error"
    status_code = 500

    def __init__(
        self,
        source: str,
        message: str = "Sync failed",
        details: dict[str, Any] | None = None,
    ):
        super().__init__(f"Sync error for {source}: {message}", details)


class OAuthReauthRequired(ContinuumError):
    """Raised when OAuth credentials are invalid and user needs to re-authenticate.

    This is a non-retryable error - the user must go through the OAuth flow again.
    Common causes:
    - User revoked access to the app
    - Refresh token expired (rare, usually 6 months)
    - User deleted their Google account
    - App credentials changed
    """

    error_type = "oauth_reauth_required"
    status_code = 401

    def __init__(
        self,
        source_type: str,
        reason: str = "Token refresh failed",
        details: dict[str, Any] | None = None,
    ):
        self.source_type = source_type
        self.reason = reason
        # Include source_type in details
        if details is None:
            details = {}
        details["source_type"] = source_type
        super().__init__(f"Re-authentication required for {source_type}: {reason}", details)


class BadRequestError(ContinuumError):
    """Raised when the request is malformed or invalid."""

    error_type = "bad_request"
    status_code = 400

    def __init__(
        self,
        message: str = "Bad request",
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, details)


class ConflictError(ContinuumError):
    """Raised when there's a conflict with existing data."""

    error_type = "conflict_error"
    status_code = 409

    def __init__(
        self,
        message: str = "Resource conflict",
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, details)


class RateLimitError(ContinuumError):
    """Raised when rate limit is exceeded."""

    error_type = "rate_limit_exceeded"
    status_code = 429

    def __init__(
        self,
        message: str = "Rate limit exceeded",
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message, details)
