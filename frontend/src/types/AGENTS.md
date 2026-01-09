# Types Module

TypeScript type definitions for the frontend application.

## Quick Reference

- **Primary files**: `index.ts`
- **Depends on**: None (foundation module)
- **Used by**: All frontend modules
- **Test location**: N/A (types are compile-time checked)

## Key Patterns

- All API response types defined here
- Entity types match backend Pydantic schemas
- Use `interface` for object shapes, `type` for unions/aliases
- Optional fields use `?` suffix
- IDs are `string` (UUIDs serialized as strings)

## Entry Points

**Core Types:**
- `User` - Current user profile
- `Entity` - Person, organization, place
- `Relationship` - Connection between entities
- `Conversation`, `Message` - Chat types
- `DataSource` - Integration configuration

**API Types:**
- `ApiResponse<T>` - Generic API response wrapper
- `PaginatedResponse<T>` - Paginated list response

## Common Tasks

### Add a new type
```typescript
export interface MyEntity {
  id: string;
  name: string;
  created_at: string; // ISO datetime
  optional_field?: string;
}
```

### Use in a component
```typescript
import { Entity } from '@/types';

function EntityCard({ entity }: { entity: Entity }) {
  return <div>{entity.canonical_name}</div>;
}
```

## Pitfalls

- Keep in sync with backend `api/v1/schemas/` - mismatches cause runtime errors
- Dates come as ISO strings from API, not Date objects
- IDs are strings, not numbers

## Related

- `../lib/AGENTS.md` - API client that uses these types
- `../hooks/AGENTS.md` - Hooks that return typed data
