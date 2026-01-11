"""Custom exceptions for Continuum."""


class ContinuumError(Exception):
    """Base exception for all Continuum errors."""

    def __init__(self, message: str = "An error occurred"):
        self.message = message
        super().__init__(self.message)


class AuthenticationError(ContinuumError):
    """Raised when authentication fails."""

    def __init__(self, message: str = "Authentication failed"):
        super().__init__(message)


class AuthorizationError(ContinuumError):
    """Raised when user is not authorized for an action."""

    def __init__(self, message: str = "Not authorized"):
        super().__init__(message)


class NotFoundError(ContinuumError):
    """Raised when a requested resource is not found."""

    def __init__(self, resource: str, identifier: str | None = None):
        message = f"{resource} not found"
        if identifier:
            message = f"{resource} with id '{identifier}' not found"
        super().__init__(message)


class ValidationError(ContinuumError):
    """Raised when input validation fails."""

    def __init__(self, message: str = "Validation error", field: str | None = None):
        if field:
            message = f"{field}: {message}"
        super().__init__(message)


class ProvenanceError(ContinuumError):
    """
    Raised when a claim cannot be verified with evidence.

    This is the core error for Continuum's no-hallucination guarantee.
    Every claim must be traceable to evidence, or this error is raised.
    """

    def __init__(self, claim: str, reason: str = "No supporting evidence found"):
        self.claim = claim
        self.reason = reason
        message = f"Provenance check failed for claim '{claim}': {reason}"
        super().__init__(message)


class IntegrationError(ContinuumError):
    """Raised when an external integration fails."""

    def __init__(self, integration: str, message: str = "Integration error"):
        super().__init__(f"{integration}: {message}")


class SyncError(ContinuumError):
    """Raised when data synchronization fails."""

    def __init__(self, source: str, message: str = "Sync failed"):
        super().__init__(f"Sync error for {source}: {message}")


class OAuthReauthRequired(ContinuumError):
    """Raised when OAuth credentials are invalid and user needs to re-authenticate.

    This is a non-retryable error - the user must go through the OAuth flow again.
    Common causes:
    - User revoked access to the app
    - Refresh token expired (rare, usually 6 months)
    - User deleted their Google account
    - App credentials changed
    """

    def __init__(self, source_type: str, reason: str = "Token refresh failed"):
        self.source_type = source_type
        self.reason = reason
        super().__init__(f"Re-authentication required for {source_type}: {reason}")
