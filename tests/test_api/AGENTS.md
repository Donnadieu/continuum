# API Tests

Tests for REST API endpoints.

## Quick Reference

- **Primary files**: `test_endpoints.py`, `test_api_auth.py`, `test_api_entities.py`
- **Tests**: `backend/api/v1/` endpoints
- **Fixtures needed**: `authenticated_client`, `test_user`, `db_session`

## Key Patterns

- Use `authenticated_client` for protected endpoints
- Use `client` fixture only for public endpoints or auth error tests
- Test request validation (422 responses)
- Test auth requirements (401 responses)
- Test not found cases (404 responses)
- Test happy path with proper assertions

## Common Tasks

### Test a GET endpoint
```python
def test_list_entities(authenticated_client):
    response = authenticated_client.get("/api/v1/entities")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "pagination" in data
```

### Test a POST endpoint
```python
def test_send_chat(authenticated_client):
    response = authenticated_client.post(
        "/api/v1/chat",
        json={"message": "Who is John?"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "message" in data
```

### Test validation error
```python
def test_empty_message_rejected(authenticated_client):
    response = authenticated_client.post(
        "/api/v1/chat",
        json={"message": ""},  # Empty - should fail validation
    )
    assert response.status_code == 422
```

### Test auth required
```python
def test_requires_auth(client):
    # Using `client` not `authenticated_client`
    response = client.get("/api/v1/entities")
    assert response.status_code == 401
```

## Pitfalls

- `authenticated_client` includes DB session - don't also inject `db_session`
- Response JSON uses camelCase for some fields (check actual response)
- Rate limiting is disabled in tests via fixture

## Related

- `../AGENTS.md` - Test fixtures overview
- `../../backend/api/v1/AGENTS.md` - Endpoint implementations
