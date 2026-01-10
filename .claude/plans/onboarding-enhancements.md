# PRD: Enhanced Onboarding Experience

## Introduction

Enhance the Continuum onboarding flow to increase user engagement, improve data quality through personalization, and reduce time-to-value by triggering data sync immediately after OAuth connection. This feature adds a conversational personalization chat, automatic background sync after Google connection, toast notifications for sync completion, and a 24-hour server-side periodic sync for all users.

## Goals

- Increase first-session engagement by adding an interactive personalization chat
- Gather user profile information (name, profession, location, about) during onboarding
- Start data sync immediately after OAuth completion to reduce wait time
- Provide non-blocking sync status feedback via toast notifications
- Maintain data freshness with automated 24-hour sync cycles
- Use AI to extract structured profile data from free-form chat responses

## User Stories

### US-001: Auto-trigger sync after Google OAuth
**Description:** As a user, I want my data to start syncing immediately after I connect my Google account so that I don't have to wait or take additional actions.

**Acceptance Criteria:**
- [ ] After successful Google OAuth callback, background sync job is queued automatically
- [ ] Sync starts within 5 seconds of OAuth completion
- [ ] User is not blocked from continuing onboarding while sync runs
- [ ] If sync fails, system silently retries in background without blocking user
- [ ] `uv run pytest` passes

### US-002: Add sync progress polling endpoint
**Description:** As a frontend developer, I need an API endpoint to poll sync progress so that I can display status to users.

**Acceptance Criteria:**
- [ ] `GET /api/v1/sync/progress` returns sync status for current user
- [ ] Response includes: `allComplete`, `sourcesPending`, `sourcesSyncing`, `sourcesCompleted`, `sourcesError`
- [ ] Endpoint requires authentication
- [ ] Returns accurate counts based on data source sync states
- [ ] `uv run pytest` passes

### US-003: Display sync progress during onboarding
**Description:** As a user, I want to see that my data is syncing in the background so I know the system is working.

**Acceptance Criteria:**
- [ ] Sync progress indicator appears on personalization step
- [ ] Shows loading state while any source is syncing
- [ ] Shows checkmark when all sources complete
- [ ] Shows warning icon if any source has errors
- [ ] Polling stops when all sources complete
- [ ] `npm run typecheck` passes
- [ ] Verify in browser using dev-browser skill

### US-004: Show toast notification on sync completion
**Description:** As a user, I want to be notified when my data sync completes so I know I can start using the full features.

**Acceptance Criteria:**
- [ ] Toast notification appears when sync completes successfully
- [ ] Toast message: "Your data is ready!"
- [ ] Toast auto-dismisses after 5 seconds
- [ ] Toast does not block user interaction
- [ ] `npm run typecheck` passes
- [ ] Verify in browser using dev-browser skill

### US-005: Add user profile fields to database
**Description:** As a developer, I need database columns to store user profile information collected during onboarding.

**Acceptance Criteria:**
- [ ] Migration adds `profession` (VARCHAR 255) to users table
- [ ] Migration adds `location` (VARCHAR 255) to users table
- [ ] Migration adds `about` (TEXT) to users table
- [ ] Migration adds `onboarding_chat_completed_at` (TIMESTAMPTZ) to users table
- [ ] SQLAlchemy User model updated with new columns
- [ ] Migration runs successfully on fresh and existing databases
- [ ] `uv run pytest` passes

### US-006: Create onboarding chat backend API
**Description:** As a user, I want to answer personalization questions in a chat interface so that Continuum can learn about me.

**Acceptance Criteria:**
- [ ] `GET /api/v1/onboarding/chat/start` returns greeting and first question
- [ ] `POST /api/v1/onboarding/chat` accepts user message and returns next question
- [ ] API uses LLM to extract structured data from free-form user responses
- [ ] Extracted data saved to user profile fields (display_name, profession, location, about)
- [ ] Response includes: `message`, `conversationId`, `isComplete`, `progress`, `nextQuestionKey`
- [ ] Chat stores messages in conversations table with type "onboarding"
- [ ] Sets `onboarding_chat_completed_at` when all questions answered
- [ ] `uv run pytest` passes

### US-007: Implement onboarding chat UI component
**Description:** As a user, I want a friendly chat interface to answer personalization questions during onboarding.

**Acceptance Criteria:**
- [ ] Progress bar shows completion percentage (0-100%)
- [ ] Chat displays message history with user messages on right, assistant on left
- [ ] Input field with send button at bottom
- [ ] Auto-scrolls to latest message
- [ ] Disabled send button while waiting for response
- [ ] Shows typing indicator while waiting for AI response
- [ ] `npm run typecheck` passes
- [ ] Verify in browser using dev-browser skill

### US-008: Add personalization step to onboarding flow
**Description:** As a user, I want to complete a personalization step after connecting sources so Continuum knows who I am.

**Acceptance Criteria:**
- [ ] New "Personalize" step added between "Sources" and "Complete"
- [ ] Step includes sync progress indicator and chat component
- [ ] Progress indicator shows 4 steps total
- [ ] User can complete chat while sync runs in background
- [ ] Completing chat moves user to "Complete" step
- [ ] `npm run typecheck` passes
- [ ] Verify in browser using dev-browser skill

### US-009: Implement 24-hour periodic sync
**Description:** As a user, I want my data to automatically sync daily so information stays current without manual action.

**Acceptance Criteria:**
- [ ] Server-side cron task `sync.all_users` runs every 24 hours
- [ ] Task queries all users with stale sources (last_sync > 24h or null)
- [ ] Task triggers sync for each stale user's sources
- [ ] Errors for one user don't prevent syncing other users
- [ ] Task logs sync statistics (users synced, errors)
- [ ] `uv run pytest` passes

### US-010: Add conversation type to conversations table
**Description:** As a developer, I need to distinguish onboarding conversations from regular chat conversations.

**Acceptance Criteria:**
- [ ] Migration adds `conversation_type` column (VARCHAR 50, default 'general')
- [ ] Index on `(user_id, conversation_type)` for efficient queries
- [ ] SQLAlchemy Conversation model updated
- [ ] Onboarding chat creates conversations with type "onboarding"
- [ ] `uv run pytest` passes

## Functional Requirements

- FR-1: The system must trigger a background sync job within 5 seconds of successful Google OAuth callback
- FR-2: The system must provide a `GET /api/v1/sync/progress` endpoint returning sync status counts
- FR-3: The system must poll sync progress every 3 seconds until all sources complete
- FR-4: The system must display a toast notification when background sync completes
- FR-5: The system must store user profile fields (profession, location, about) in the users table
- FR-6: The system must provide onboarding chat endpoints that guide users through 4 questions
- FR-7: The system must use an LLM to extract structured data from free-form chat responses
- FR-8: The system must save extracted profile data to the user record after each chat response
- FR-9: The system must display a chat UI with progress bar, message history, and input field
- FR-10: The system must add a "Personalize" step to onboarding between "Sources" and "Complete"
- FR-11: The system must run a server-side cron job every 24 hours to sync stale user data
- FR-12: The system must continue syncing other users if one user's sync fails
- FR-13: The system must track onboarding conversations separately using conversation_type field
- FR-14: If initial sync fails, the system must silently retry in the background without blocking the user

## Non-Goals

- No WebSocket connections for real-time sync updates (polling is sufficient)
- No AI-generated chat questions (questions are pre-written)
- No user-facing sync error messages during onboarding (silent retry)
- No manual sync trigger button during onboarding
- No priority levels for different data sources during sync
- No sync scheduling configuration by users
- No notification when 24-hour background sync runs

## Design Considerations

### Onboarding Flow
```
Welcome -> Connect Sources -> Personalize (NEW) -> Complete
```

### Personalize Step Layout
- Top: Progress bar (0-100%)
- Middle-left: Sync progress indicator (spinner/checkmark)
- Middle-right: Chat messages area
- Bottom: Input field + send button

### Chat Questions
1. "What should I call you?" -> `display_name`
2. "What do you do for work?" -> `profession`
3. "Where are you based?" -> `location`
4. "Tell me about yourself - interests, goals, or how I can help?" -> `about`

### Component Reuse
- Toast: Use existing shadcn/ui toast component
- Progress bar: Use existing shadcn/ui progress component
- Chat bubbles: Create new component following existing card styling

## Technical Considerations

### Backend
- Scheduler integration: Access via `request.app.state.scheduler`
- LLM extraction: Use existing OpenAI client for parsing responses
- Task registration: Add `sync.all_users` to worker task registry
- Conversation type: Add index for efficient filtering

### Frontend
- Polling: Use `setInterval` with cleanup on unmount
- State management: React Query for API calls, local state for chat messages
- Toast: Trigger via existing toast context/hook

### Database
- Migration order: Run profile fields migration before chat API deployment
- Nullable fields: All new profile fields should be nullable for existing users

## Success Metrics

- Time from OAuth completion to first sync start: < 5 seconds
- Onboarding chat completion rate: > 80% of users who reach personalization step
- Average time to complete personalization chat: < 2 minutes
- Data freshness: All active users synced within 24 hours
- No increase in onboarding drop-off rate

## Open Questions

- Should the chat allow users to skip questions or are all required?
- What happens if a user abandons onboarding mid-chat and returns later?
- Should we show sync progress for individual sources or just aggregate?
- What's the retry policy for failed 24-hour sync jobs?
