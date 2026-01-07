"""Rate limiting middleware for FastAPI."""

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Callable

import structlog
from fastapi import HTTPException, Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware

logger = structlog.get_logger()


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Simple in-memory rate limiting middleware.

    This is suitable for development and small-scale deployments.
    For production at scale, use Redis-based rate limiting (e.g., slowapi).

    Configuration:
    - Requests per minute per IP
    - Separate limits for authenticated vs anonymous users
    - Whitelist for health checks and static assets
    """

    def __init__(
        self,
        app,
        requests_per_minute: int = 60,
        auth_requests_per_minute: int = 120,
    ):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.auth_requests_per_minute = auth_requests_per_minute

        # Store: {ip_address: [(timestamp, is_auth), ...]}
        self._request_log: dict[str, list[tuple[datetime, bool]]] = defaultdict(list)

        # Paths that bypass rate limiting
        self._whitelist = {"/health", "/api/health", "/docs", "/redoc", "/openapi.json"}

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Apply rate limiting to incoming requests."""
        # Skip rate limiting for whitelisted paths
        if request.url.path in self._whitelist:
            return await call_next(request)

        # Skip rate limiting for static assets
        if request.url.path.startswith("/assets/"):
            return await call_next(request)

        # Get client IP
        client_ip = self._get_client_ip(request)

        # Check if authenticated
        is_authenticated = self._is_authenticated(request)

        # Get applicable limit
        limit = self.auth_requests_per_minute if is_authenticated else self.requests_per_minute

        # Clean old entries and check limit
        now = datetime.utcnow()
        cutoff = now - timedelta(minutes=1)

        # Clean entries older than 1 minute
        self._request_log[client_ip] = [
            (ts, auth) for ts, auth in self._request_log[client_ip] if ts > cutoff
        ]

        # Count requests in the last minute
        recent_requests = len(self._request_log[client_ip])

        if recent_requests >= limit:
            logger.warning(
                "Rate limit exceeded",
                client_ip=client_ip,
                path=request.url.path,
                requests=recent_requests,
                limit=limit,
                authenticated=is_authenticated,
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Maximum {limit} requests per minute.",
                headers={"Retry-After": "60"},
            )

        # Log this request
        self._request_log[client_ip].append((now, is_authenticated))

        # Process request
        response = await call_next(request)

        # Add rate limit headers
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(limit - recent_requests - 1)
        response.headers["X-RateLimit-Reset"] = str(int((cutoff + timedelta(minutes=1)).timestamp()))

        return response

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request."""
        # Check X-Forwarded-For header (for proxies)
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()

        # Check X-Real-IP header
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip

        # Fall back to direct client
        return request.client.host if request.client else "unknown"

    def _is_authenticated(self, request: Request) -> bool:
        """Check if request has authentication token."""
        auth_header = request.headers.get("Authorization", "")
        return auth_header.startswith("Bearer ")
