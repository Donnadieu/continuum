# Google Integration Module

Google OAuth and API clients for Gmail, Calendar, and Contacts.

## Quick Reference

- **Primary files**: `auth.py`, `gmail.py`, `calendar.py`, `contacts.py`
- **Depends on**: `core/` (exceptions), `db/repositories/` (token storage)
- **Used by**: `services/sync/`, `api/v1/integrations.py`
- **Test location**: `tests/integrations/`

## Key Patterns

- OAuth 2.0 with refresh token handling
- Factory functions: `get_google_auth_service()`, `get_gmail_sync_service()`
- Tokens encrypted at rest in database
- All API calls are async via `aiohttp`
- Pagination handled internally for large datasets

## Entry Points

- `GoogleAuthService` - OAuth flow management
- `get_google_auth_service()` - Factory for auth service
- `GmailSyncService` - Gmail message fetching
- `CalendarSyncService` - Calendar event fetching
- `ContactsSyncService` - Contacts fetching

## Common Tasks

### Start OAuth flow
```python
from backend.integrations.google import get_google_auth_service

auth = get_google_auth_service()
auth_url = await auth.get_authorization_url(user_id, redirect_uri)
# Redirect user to auth_url
```

### Handle OAuth callback
```python
tokens = await auth.exchange_code(code, redirect_uri)
await auth.store_tokens(user_id, tokens)
```

### Fetch Gmail messages
```python
from backend.integrations.google import get_gmail_sync_service

gmail = get_gmail_sync_service()
messages = await gmail.fetch_messages(
    user_id=user_id,
    max_results=100,
    after_date=datetime.now() - timedelta(days=30),
)
```

## Pitfalls

- Always check token expiry before API calls - use `auth.get_valid_token()`
- Handle `GmailSyncError` for API failures
- Respect rate limits - Google APIs return 429 on quota exceeded
- Scopes must be configured correctly in Google Cloud Console
- Test with mock responses - don't hit real APIs in tests

## Related

- `../AGENTS.md` - Integrations module overview
- `../../services/sync/AGENTS.md` - Uses Google clients for sync
- `../../api/v1/AGENTS.md` - OAuth callback endpoint
