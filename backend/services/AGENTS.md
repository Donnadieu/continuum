# Services Module

Business logic services coordinating integrations and data processing.

## Quick Reference

- **Primary files**: `sync/` (sync workers)
- **Depends on**: `integrations/`, `storage/`, `extractors/`
- **Used by**: `api/v1/`
- **Test location**: `tests/test_services/`

## Key Patterns

- Services orchestrate multiple components
- Async operations throughout
- Error handling with domain exceptions from `core/`
- User isolation via `user_id` parameter

## Entry Points

- `sync/` - Data synchronization workers

## Related

- `sync/AGENTS.md` - Sync worker details
- `../integrations/AGENTS.md` - External API connectors
- `../extractors/AGENTS.md` - Entity extraction
