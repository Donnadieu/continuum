# Security Policy

## Overview

Continuum takes security seriously. This document outlines our security practices, how to report vulnerabilities, and guidelines for developers working on the codebase.

## Reporting a Vulnerability

If you discover a security vulnerability, please report it responsibly:

1. **Do NOT** open a public GitHub issue
2. Email the security team at: security@continuum.ai (or repository maintainer)
3. Include:
   - Description of the vulnerability
   - Steps to reproduce
   - Potential impact
   - Suggested fix (if any)

We will respond within 48 hours and work with you to address the issue.

## Security Architecture

### Authentication & Authorization

**Authentication Method**: Supabase JWT tokens

- All API endpoints (except `/health`, `/docs`, OAuth callbacks) require authentication
- JWT tokens are verified using Supabase's `auth.get_user()` method
- Tokens are passed via `Authorization: Bearer <token>` header
- Invalid or expired tokens return `401 Unauthorized`

**User Isolation**: All data is scoped by `user_id`

- Row Level Security (RLS) policies enforce data access at the database level
- Application logic additionally validates user ownership before operations
- No cross-user data access is possible

**Protected Endpoints**:
- `/api/v1/auth/me` - Get current user profile
- `/api/v1/auth/logout` - Logout user
- `/api/v1/chat` - All chat endpoints
- `/api/v1/entities` - All entity endpoints
- `/api/v1/evidence` - All evidence endpoints
- `/api/v1/onboarding` - All onboarding endpoints
- `/api/v1/integrations` - All integration endpoints (except OAuth callback)
- `/api/v1/sync` - All sync endpoints

**Public Endpoints** (no authentication required):
- `/health` - Health check
- `/docs` - API documentation (disabled in production)
- `/redoc` - API documentation (disabled in production)
- `/api/v1/integrations/google/callback` - OAuth callback (secured via CSRF state token)

### Input Validation

**Pydantic Schema Validation**: All API inputs are validated using Pydantic schemas

**Key Validation Rules**:
- Chat messages: 1-10,000 characters
- Entity IDs: Valid UUID format
- Email addresses: RFC 5322 compliant (via `email-validator`)
- Confidence scores: Float between 0.0 and 1.0
- Pagination: Page >= 1, Page size 1-100
- Source types: Enum validation (google_gmail, google_calendar, google_contacts)

**Validation Locations**:
- Request bodies: `backend/api/v1/schemas/*.py`
- Query parameters: FastAPI `Query()` with constraints
- Path parameters: FastAPI type hints with UUID validation

### Rate Limiting

**Implementation**: In-memory rate limiting middleware

**Limits**:
- Anonymous users: 60 requests/minute
- Authenticated users: 120 requests/minute
- Rate limit headers included in responses:
  - `X-RateLimit-Limit`: Maximum requests allowed
  - `X-RateLimit-Remaining`: Requests remaining
  - `X-RateLimit-Reset`: Timestamp when limit resets

**Bypassed Paths**:
- `/health`
- `/docs`, `/redoc`, `/openapi.json`
- `/assets/*` (static files)

**Response on Limit Exceeded**:
```json
{
  "detail": "Rate limit exceeded. Maximum 60 requests per minute."
}
```
Status: `429 Too Many Requests`
Header: `Retry-After: 60`

**Production Recommendation**: Replace in-memory implementation with Redis-based rate limiting (e.g., `slowapi` or `fastapi-limiter`) for horizontal scaling.

### CORS Configuration

**Allowed Origins** (configured via `CORS_ORIGINS` environment variable):
- `http://localhost:5000` - Frontend dev server
- `http://localhost:8000` - Backend dev server
- `https://*.replit.dev` - Replit deployments
- `https://*.repl.co` - Replit legacy domains

**CORS Settings**:
- `allow_credentials: true` - Allow cookies and auth headers
- `allow_methods: ["*"]` - All HTTP methods allowed
- `allow_headers: ["*"]` - All headers allowed

**Production**: Restrict `allow_origins` to exact frontend domain(s) only.

### Security Headers

**Implemented Headers** (via `SecurityHeadersMiddleware`):

1. **X-Content-Type-Options: nosniff**
   - Prevents MIME type sniffing
   - Forces browser to respect declared content types

2. **X-Frame-Options: DENY**
   - Prevents clickjacking attacks
   - Disallows embedding in iframes

3. **X-XSS-Protection: 1; mode=block**
   - Enables XSS filtering (legacy browsers)
   - Blocks page rendering on XSS detection

4. **Referrer-Policy: strict-origin-when-cross-origin**
   - Controls referrer information sent
   - Full URL for same-origin, origin only for cross-origin

5. **Permissions-Policy**
   - Disables unnecessary browser features
   - Geolocation, microphone, camera, payment APIs disabled

6. **Content-Security-Policy** (production only)
   - Controls resource loading sources
   - Prevents inline script execution (where possible)
   - Restricts connections to trusted domains

7. **Strict-Transport-Security** (production only)
   - Forces HTTPS connections
   - Max age: 1 year
   - Includes subdomains

### Sensitive Data Protection

**Secrets Management**:
- All secrets loaded from environment variables (`.env` file)
- No hardcoded secrets in code (verified via automated scanning)
- `.env` file excluded from version control via `.gitignore`

**Encryption**:
- OAuth tokens encrypted at rest using Fernet encryption
- Encryption key: `ENCRYPTION_KEY` environment variable (32-byte base64)
- Generate key: `python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'`

**Credentials Storage**:
- Google OAuth credentials stored encrypted in `DataSource.credentials_encrypted` column
- Decrypted only when needed for API calls
- Never returned in API responses

**Logging**:
- Structured logging via `structlog`
- Sensitive fields excluded from logs (tokens, passwords, credentials)
- Log level configurable via `LOG_LEVEL` environment variable

### OAuth Security

**Google OAuth Flow**:

1. User requests authorization URL: `GET /api/v1/integrations/google/auth-url`
2. Backend generates authorization URL with:
   - `state` parameter: Cryptographically signed payload containing `user_id` and `services`
   - CSRF protection via state validation
3. User redirects to Google, authorizes access
4. Google redirects to: `GET /api/v1/integrations/google/callback?code=...&state=...`
5. Backend validates:
   - State parameter signature (prevents CSRF)
   - Authorization code exchange
6. Credentials encrypted and stored

**Security Features**:
- State parameter cryptographically signed (prevents tampering)
- State includes timestamp (prevents replay attacks)
- Callback endpoint does NOT require authentication (state contains user_id)
- Credentials encrypted before storage
- Scopes limited to minimum required (gmail.readonly, calendar.readonly, contacts.readonly)

### Database Security

**Connection Security**:
- PostgreSQL connection via SSL (Supabase enforces TLS)
- Connection string stored in `DATABASE_URL` environment variable
- Use `asyncpg` driver with async connection pooling

**Row Level Security (RLS)**:
- All tables have RLS policies enabled (configured in Supabase)
- Policy: `user_id = auth.uid()`
- Enforced at database level (defense in depth)

**SQL Injection Prevention**:
- All queries use SQLAlchemy ORM with parameterized queries
- No raw SQL with string interpolation
- Input validation via Pydantic schemas before database operations

### API Security Best Practices

**Error Handling**:
- Generic error messages to external users (no stack traces in production)
- Detailed errors logged server-side for debugging
- Structured logging for security event tracking

**Request Validation**:
- All endpoints use Pydantic schemas for request validation
- FastAPI automatically validates types, constraints, and formats
- Invalid requests return `422 Unprocessable Entity` with details

**Dependency Injection**:
- `get_current_user` dependency used on all protected endpoints
- `get_db_session` dependency provides database sessions
- Dependencies handle resource cleanup automatically

### Development Security

**Development Tools**:
- `pip-audit`: Scan Python dependencies for known vulnerabilities
- `bandit`: Static security analysis for Python code
- `ruff`: Linting with security-focused rules
- `mypy`: Type checking to prevent type-related vulnerabilities

**Pre-commit Checks** (recommended):
```bash
# Run security audit
uv run pip-audit

# Run security linter
uv run bandit -r backend/

# Run type checking
uv run mypy backend/

# Run linting
uv run ruff check backend/
```

**Testing**:
- Write tests for authentication/authorization logic
- Test input validation with malicious inputs
- Test rate limiting behavior
- Mock external services (OpenAI, Google APIs)

## Security Checklist for New Features

When adding new features, ensure:

- [ ] All endpoints require authentication (unless explicitly public)
- [ ] Input validated via Pydantic schemas
- [ ] User isolation enforced (user_id checks)
- [ ] No sensitive data in logs or error messages
- [ ] No hardcoded secrets or credentials
- [ ] OAuth flows use CSRF protection
- [ ] Database queries use parameterized queries
- [ ] Error handling doesn't leak implementation details
- [ ] Tests cover authentication/authorization edge cases

## Known Security Limitations

1. **Rate Limiting**: In-memory implementation not suitable for multi-instance deployments. Recommend Redis-based solution for production.

2. **API Documentation**: Exposed in development (`/docs`, `/redoc`). Automatically disabled in production via `debug=False`.

3. **CORS**: Development configuration allows multiple origins. Production should restrict to exact frontend domain(s).

4. **Content Security Policy**: Relaxed for development. Should be stricter in production with `unsafe-inline` removed where possible.

## Security Updates

- Review dependencies monthly: `uv run pip-audit`
- Update Supabase client when security patches released
- Monitor GitHub security advisories for `fastapi`, `sqlalchemy`, `cryptography`
- Subscribe to CVE feeds for Python ecosystem

## Contact

For security concerns or questions:
- Security Team: security@continuum.ai
- GitHub Security Advisories: [Enable privately]

---

Last Updated: 2026-01-07
