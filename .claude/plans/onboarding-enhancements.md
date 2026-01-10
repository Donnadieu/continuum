# Enhanced Onboarding Experience Plan

## Overview

Implement a complete onboarding flow with:
1. **Auto-sync after OAuth** - Background sync triggers immediately after Google connection
2. **Personalization chat** - 4-question chat-based onboarding (name, profession, location, about)
3. **Toast notification** - Non-intrusive popup when sync completes
4. **24-hour periodic sync** - Daily sync for all users after onboarding

## Architecture Decisions

- **Polling** for sync status (not WebSocket) - simpler, already supported
- **Pre-written chat messages** - no AI generation, just extract data from responses
- **User model columns** for profile data - not memory layer

---

## Phase 1: Database Schema

### 1.1 Migration File
**Create:** `supabase/migrations/YYYYMMDD_onboarding_enhancements.sql`

```sql
-- User profile fields
ALTER TABLE users ADD COLUMN IF NOT EXISTS profession VARCHAR(255);
ALTER TABLE users ADD COLUMN IF NOT EXISTS location VARCHAR(255);
ALTER TABLE users ADD COLUMN IF NOT EXISTS about TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS onboarding_chat_completed_at TIMESTAMPTZ;

-- Conversation type
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS conversation_type VARCHAR(50) DEFAULT 'general';
CREATE INDEX IF NOT EXISTS idx_conversations_type ON conversations(user_id, conversation_type);
```

### 1.2 Update Models
**Modify:** `backend/db/models/user.py`
- Add: `profession`, `location`, `about`, `onboarding_chat_completed_at` columns

**Modify:** `backend/db/models/conversation.py`
- Add: `conversation_type` column (default: "general")

---

## Phase 2: Auto-Sync After OAuth

### 2.1 Trigger Background Sync
**Modify:** `backend/api/v1/integrations.py` - `google_oauth_callback()`

After creating data sources, add:
```python
# Access scheduler from app state
scheduler = request.app.state.scheduler
if scheduler:
    for source in created_sources:
        scheduler.defer(
            "sync.google_full",
            delay_seconds=0,
            user_id=str(state_user_id),
            source_id=str(source.id),
        )
```

### 2.2 Add Sync Progress Endpoint
**Modify:** `backend/api/v1/sync.py`

Add `GET /api/v1/sync/progress` endpoint:
- Returns: `{ allComplete, sourcesPending, sourcesSyncing, sourcesCompleted, sourcesError }`
- Used by frontend for polling

---

## Phase 3: 24-Hour Periodic Sync

### 3.1 Add Sync All Users Task
**Modify:** `backend/workers/tasks/sync.py`

Register new task `sync.all_users`:
- Query all users with stale data sources (last_sync > 24h or null)
- Call `sync_worker.sync_user_sources()` for each
- Handle errors gracefully (continue to next user)

### 3.2 Schedule Daily Task
**Modify:** `backend/main.py` - `lifespan()`

Add after scheduler starts:
```python
scheduler.schedule_daily("sync.all_users", run_immediately=False)
```

---

## Phase 4: Onboarding Chat Backend

### 4.1 Create Onboarding Chat Router
**Create:** `backend/api/v1/onboarding_chat.py`

Endpoints:
- `GET /api/v1/onboarding/chat/start` - Start chat, return greeting + first question
- `POST /api/v1/onboarding/chat` - Send message, extract data, return next question

Questions (pre-written):
1. "What should I call you?" → `display_name`
2. "What do you do for work?" → `profession`
3. "Where are you based?" → `location`
4. "Tell me about yourself - interests, goals, or how I can help?" → `about`

Response schema:
```python
OnboardingChatResponse(
    message: str,
    conversation_id: UUID,
    is_complete: bool,
    progress: int,  # 0-100
    next_question_key: str | None
)
```

### 4.2 Register Router
**Modify:** `backend/api/router.py`

Add:
```python
from backend.api.v1 import onboarding_chat
api_router.include_router(
    onboarding_chat.router,
    prefix="/v1/onboarding/chat",
    tags=["onboarding"]
)
```

---

## Phase 5: Frontend - Sync Progress

### 5.1 Add Types
**Modify:** `frontend/src/types/index.ts`

```typescript
interface SyncProgressResponse {
  allComplete: boolean;
  sourcesPending: number;
  sourcesSyncing: number;
  sourcesCompleted: number;
  sourcesError: number;
}

interface OnboardingChatResponse {
  message: string;
  conversationId: string;
  isComplete: boolean;
  progress: number;
  nextQuestionKey: string | null;
}
```

### 5.2 Add API Methods
**Modify:** `frontend/src/lib/api.ts`

```typescript
syncApi.getProgress()
onboardingApi.startChat()
onboardingApi.sendChatMessage({ message, conversationId })
```

### 5.3 Create Sync Progress Hook
**Create:** `frontend/src/hooks/use-sync-progress.ts`

- Poll `/sync/progress` every 3 seconds
- Stop polling when `allComplete === true`
- Call `onComplete` callback when finished

---

## Phase 6: Frontend - Onboarding Chat

### 6.1 Create Onboarding Chat Hook
**Create:** `frontend/src/hooks/use-onboarding-chat.ts`

- Manage chat messages state
- `startChat()` - fetch greeting
- `sendMessage(text)` - send response, get next question
- Track progress and completion

### 6.2 Create Chat Component
**Create:** `frontend/src/components/onboarding/OnboardingChat.tsx`

- Progress bar at top
- Message bubbles (user right, assistant left)
- Input field with send button
- Auto-scroll to latest message

### 6.3 Create Sync Progress Component
**Create:** `frontend/src/components/onboarding/SyncProgress.tsx`

- Loading spinner while syncing
- Checkmark when complete
- Error indicator if any failed

---

## Phase 7: Update Onboarding Page

**Modify:** `frontend/src/pages/onboarding.tsx`

### New Step Flow:
1. **Welcome** → unchanged
2. **Sources** → "Continue" now goes to step 3
3. **Personalize** (NEW) → Chat + sync progress indicator
4. **Complete** → unchanged

### Personalize Step:
```tsx
{step === "personalize" && (
  <div>
    <h2>Let's Get to Know You</h2>
    <SyncProgress onComplete={() => toast("Your data is ready!")} />
    <OnboardingChat onComplete={() => {
      completeOnboarding();
      setStep("complete");
    }} />
  </div>
)}
```

Update progress indicator to show 4 steps.

---

## File Summary

| File | Action |
|------|--------|
| `supabase/migrations/YYYYMMDD_onboarding_enhancements.sql` | Create |
| `backend/db/models/user.py` | Modify |
| `backend/db/models/conversation.py` | Modify |
| `backend/api/v1/integrations.py` | Modify |
| `backend/api/v1/sync.py` | Modify |
| `backend/api/v1/onboarding_chat.py` | Create |
| `backend/api/router.py` | Modify |
| `backend/workers/tasks/sync.py` | Modify |
| `backend/main.py` | Modify |
| `frontend/src/types/index.ts` | Modify |
| `frontend/src/lib/api.ts` | Modify |
| `frontend/src/hooks/use-sync-progress.ts` | Create |
| `frontend/src/hooks/use-onboarding-chat.ts` | Create |
| `frontend/src/components/onboarding/OnboardingChat.tsx` | Create |
| `frontend/src/components/onboarding/SyncProgress.tsx` | Create |
| `frontend/src/pages/onboarding.tsx` | Modify |

---

## Implementation Order

1. Database migration + model updates
2. Auto-sync trigger in OAuth callback
3. Sync progress endpoint
4. 24-hour periodic sync task
5. Onboarding chat backend
6. Frontend types + API client
7. Frontend hooks
8. Frontend components
9. Update onboarding page
10. End-to-end testing
