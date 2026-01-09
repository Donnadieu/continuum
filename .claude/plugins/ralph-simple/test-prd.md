# Test PRD

## Description
Add a hello world endpoint to the API.

## User Stories

### US-001: Add hello endpoint
As a developer, I want a `/api/v1/hello` endpoint that returns `{"message": "Hello World"}`.

**Acceptance Criteria:**
- GET /api/v1/hello returns 200
- Response body is `{"message": "Hello World"}`
- Typecheck passes
