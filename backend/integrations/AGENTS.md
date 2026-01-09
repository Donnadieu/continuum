# Integrations Module

External API connectors for data sources.

## Quick Reference

- **Primary files**: `google/` (Google services)
- **Depends on**: `core/` (exceptions, enums)
- **Used by**: `services/sync/`
- **Test location**: `tests/integrations/`

## Key Patterns

- Each integration has its own subdirectory
- Factory functions: `get_*_service()` return configured clients
- All API calls are async
- OAuth token management handled internally
- Rate limiting and retry logic built in

## Entry Points

- `google/` - Google OAuth, Gmail, Calendar, Contacts

## Related

- `google/AGENTS.md` - Google integration details
- `../services/sync/AGENTS.md` - Uses integrations for sync
