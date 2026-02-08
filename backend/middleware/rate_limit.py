"""Rate limiting middleware using slowapi for FastAPI."""

from collections.abc import Callable

import structlog
from fastapi import Request
from jose import JWTError, jwt
from slowapi import Limiter
from slowapi.util import get_remote_address

logger = structlog.get_logger()


def get_rate_limit_key(request: Request) -> str:
    """
    Get a rate limit key based on user identity.

    For authenticated requests: uses user ID from JWT token
    For unauthenticated requests: uses client IP address

    This ensures:
    - Authenticated users get higher limits tied to their identity
    - Unauthenticated requests are limited by IP to prevent abuse
    """
    # Try to extract user ID from JWT token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]  # Remove "Bearer " prefix
        try:
            # Decode token without verification to get user ID
            # (verification happens in the actual auth dependency)
            # We just need the user ID for rate limiting key
            payload = jwt.get_unverified_claims(token)
            user_id = payload.get("sub")
            if user_id:
                return f"user:{user_id}"
        except JWTError:
            # Token is invalid, fall back to IP-based limiting
            pass
        except Exception as e:
            logger.debug("Failed to extract user ID from token", error=str(e))

    # Fall back to IP address for unauthenticated requests
    return f"ip:{get_remote_address(request)}"


def is_authenticated(request: Request) -> bool:
    """Check if request has a valid-looking authentication token."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return False

    token = auth_header[7:]
    try:
        # Just verify it's a parseable JWT
        jwt.get_unverified_claims(token)
        return True
    except (JWTError, Exception):
        return False


# Create the limiter instance with custom key function
limiter = Limiter(
    key_func=get_rate_limit_key,
    default_limits=["100/minute"],  # Default for authenticated users
    storage_uri="memory://",  # In-memory storage (use redis:// for production scale)
    strategy="fixed-window",
)


# Rate limit configurations for different endpoint types
class RateLimitConfig:
    """Configuration for rate limits across different endpoint types."""

    # Default limits
    AUTHENTICATED_DEFAULT = "100/minute"
    UNAUTHENTICATED_DEFAULT = "20/minute"

    # Endpoint-specific limits (stricter for expensive operations)
    SYNC_ENDPOINTS = "10/minute"  # Expensive sync operations
    CHAT_ENDPOINTS = "30/minute"  # LLM API calls

    # File upload — storage I/O + DB write
    UPLOAD_ENDPOINTS = "10/minute"

    # Very restrictive for auth-related endpoints
    AUTH_ENDPOINTS = "10/minute"


def get_dynamic_limit(request: Request) -> str:
    """
    Get dynamic rate limit based on authentication status and endpoint.

    This function is used as a callable limit that adjusts based on:
    1. Whether the user is authenticated
    2. Which endpoint is being accessed
    """
    path = request.url.path

    # Check for specific endpoint patterns
    if "/api/v1/sync" in path:
        return RateLimitConfig.SYNC_ENDPOINTS
    if "/api/v1/chat" in path and request.method == "POST":
        return RateLimitConfig.CHAT_ENDPOINTS
    if "/api/v1/auth" in path:
        return RateLimitConfig.AUTH_ENDPOINTS

    # Default limits based on authentication
    if is_authenticated(request):
        return RateLimitConfig.AUTHENTICATED_DEFAULT
    return RateLimitConfig.UNAUTHENTICATED_DEFAULT


# Decorator shortcuts for applying rate limits to endpoints
def sync_rate_limit() -> Callable:
    """Rate limit decorator for sync endpoints (10/minute)."""
    return limiter.limit(RateLimitConfig.SYNC_ENDPOINTS)


def chat_rate_limit() -> Callable:
    """Rate limit decorator for chat endpoints (30/minute)."""
    return limiter.limit(RateLimitConfig.CHAT_ENDPOINTS)


def auth_rate_limit() -> Callable:
    """Rate limit decorator for auth endpoints (10/minute)."""
    return limiter.limit(RateLimitConfig.AUTH_ENDPOINTS)


def default_rate_limit() -> Callable:
    """Rate limit decorator using dynamic limits based on auth status."""
    return limiter.limit(get_dynamic_limit)
