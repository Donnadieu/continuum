# Onboarding Enhancements - Implementation Progress

## User Stories Status

### US-001: Auto-trigger sync after Google OAuth
- [x] After successful Google OAuth callback, background sync job is queued automatically
- [x] Sync starts within 5 seconds of OAuth completion
- [x] User is not blocked from continuing onboarding while sync runs
- [x] If sync fails, system silently retries in background without blocking user
- [x] `uv run pytest` passes

**Status**: COMPLETED (already implemented in `backend/api/v1/integrations.py` and `backend/services/background_sync.py`)

### US-002: Add sync progress polling endpoint
- [x] `GET /api/v1/sync/progress` returns sync status for current user
- [x] Response includes: `allComplete`, `sourcesPending`, `sourcesSyncing`, `sourcesCompleted`, `sourcesError`
- [x] Endpoint requires authentication
- [x] Returns accurate counts based on data source sync states
- [x] `uv run pytest` passes

**Status**: COMPLETED (already implemented in `backend/api/v1/sync.py`)

### US-003: Display sync progress during onboarding
- [ ] Sync progress indicator appears on personalization step
- [ ] Shows loading state while any source is syncing
- [ ] Shows checkmark when all sources complete
- [ ] Shows warning icon if any source has errors
- [ ] Polling stops when all sources complete
- [ ] `npm run typecheck` passes
- [ ] Verify in browser using dev-browser skill

**Status**: PENDING

### US-004: Show toast notification on sync completion
- [ ] Toast notification appears when sync completes successfully
- [ ] Toast message: "Your data is ready!"
- [ ] Toast auto-dismisses after 5 seconds
- [ ] Toast does not block user interaction
- [ ] `npm run typecheck` passes
- [ ] Verify in browser using dev-browser skill

**Status**: PENDING

### US-005: Add user profile fields to database
- [x] Migration adds `profession` (VARCHAR 255) to users table
- [x] Migration adds `location` (VARCHAR 255) to users table
- [x] Migration adds `about` (TEXT) to users table
- [x] Migration adds `onboarding_chat_completed_at` (TIMESTAMPTZ) to users table
- [x] SQLAlchemy User model updated with new columns
- [x] Migration runs successfully on fresh and existing databases
- [x] `uv run pytest` passes (828 tests passing)

**Status**: COMPLETED

### US-006: Create onboarding chat backend API
- [ ] `GET /api/v1/onboarding/chat/start` returns greeting and first question
- [ ] `POST /api/v1/onboarding/chat` accepts user message and returns next question
- [ ] API uses LLM to extract structured data from free-form user responses
- [ ] Extracted data saved to user profile fields (display_name, profession, location, about)
- [ ] Response includes: `message`, `conversationId`, `isComplete`, `progress`, `nextQuestionKey`
- [ ] Chat stores messages in conversations table with type "onboarding"
- [ ] Sets `onboarding_chat_completed_at` when all questions answered
- [ ] `uv run pytest` passes

**Status**: PENDING

### US-007: Implement onboarding chat UI component
- [ ] Progress bar shows completion percentage (0-100%)
- [ ] Chat displays message history with user messages on right, assistant on left
- [ ] Input field with send button at bottom
- [ ] Auto-scrolls to latest message
- [ ] Disabled send button while waiting for response
- [ ] Shows typing indicator while waiting for AI response
- [ ] `npm run typecheck` passes
- [ ] Verify in browser using dev-browser skill

**Status**: PENDING

### US-008: Add personalization step to onboarding flow
- [ ] New "Personalize" step added between "Sources" and "Complete"
- [ ] Step includes sync progress indicator and chat component
- [ ] Progress indicator shows 4 steps total
- [ ] User can complete chat while sync runs in background
- [ ] Completing chat moves user to "Complete" step
- [ ] `npm run typecheck` passes
- [ ] Verify in browser using dev-browser skill

**Status**: PENDING

### US-009: Implement 24-hour periodic sync
- [ ] Server-side cron task `sync.all_users` runs every 24 hours
- [ ] Task queries all users with stale sources (last_sync > 24h or null)
- [ ] Task triggers sync for each stale user's sources
- [ ] Errors for one user don't prevent syncing other users
- [ ] Task logs sync statistics (users synced, errors)
- [ ] `uv run pytest` passes

**Status**: PENDING

### US-010: Add conversation type to conversations table
- [x] Migration adds `conversation_type` column (VARCHAR 50, default 'general')
- [x] Index on `(user_id, conversation_type)` for efficient queries
- [x] SQLAlchemy Conversation model updated
- [ ] Onboarding chat creates conversations with type "onboarding"
- [x] `uv run pytest` passes (828 tests passing)

**Status**: MOSTLY COMPLETED (migration and model updated, API usage pending)

---

## Implementation Notes

### Completed Features
- Background sync service with retry logic (`backend/services/background_sync.py`)
- Sync progress endpoint (`GET /api/v1/sync/progress`)
- Auto-trigger sync after Google OAuth (`backend/api/v1/integrations.py`)
- User profile fields migration and model (US-005)
- Conversation type migration and model (US-010)
- All related tests passing (828 tests)

### Files Modified This Iteration
- `supabase/migrations/20260110200000_add_user_profile_and_conversation_type.sql` (NEW)
- `backend/db/models/user.py` (updated with profession, location, about, onboarding_chat_completed_at)
- `backend/db/models/conversation.py` (updated with conversation_type)

### Next Steps
1. Implement onboarding chat API (US-006)
2. Implement frontend sync progress component (US-003)
3. Implement toast notification (US-004)
4. Implement onboarding chat UI component (US-007)
5. Implement personalization step (US-008)
6. Implement 24-hour periodic sync (US-009)
