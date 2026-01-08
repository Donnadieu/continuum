# Week 3-4: Google Sync Services

## Prerequisites
- Week 1-2 complete (schemas, storage service, Neo4j service)
- Google OAuth working (already implemented)

## Infrastructure

**Raw Data Storage:** Supabase Storage (JSON files at `users/{user_id}/raw/`)
**Sync State Tracking:** Supabase Postgres (data_sources table)
**Graph Index:** Neo4j Aura (index raw data for discovery)

---

## Launch 4 Parallel Agents

---

### Agent 1: Gmail Sync Service

**Scope:** Fetch emails from Gmail and store as JSON files in canonical storage

**Files:**
- `backend/integrations/google/gmail.py` (NEW)

**Deliverables:**
```python
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from typing import List, Optional, Dict, Any
from datetime import datetime
import base64

from backend.storage.interface import StorageService, get_storage_service
from backend.memory.schemas.base import create_urn

class GmailSyncService:
    """Sync Gmail messages to canonical storage as JSON files."""

    def __init__(self, user_id: str, credentials: Credentials):
        self.user_id = user_id
        self.service = build('gmail', 'v1', credentials=credentials)
        self.storage: StorageService = get_storage_service()

    async def sync_messages(
        self,
        max_results: int = 100,
        after_date: Optional[datetime] = None,
        page_token: Optional[str] = None
    ) -> tuple[List[str], Optional[str]]:
        """
        Fetch messages and store as JSON files.
        Returns (list of storage paths, next_page_token)
        """
        query = ""
        if after_date:
            query = f"after:{after_date.strftime('%Y/%m/%d')}"

        results = self.service.users().messages().list(
            userId='me',
            q=query,
            maxResults=max_results,
            pageToken=page_token
        ).execute()

        messages = results.get('messages', [])
        next_token = results.get('nextPageToken')

        paths = []
        for msg in messages:
            path = await self._store_message(msg['id'])
            if path:
                paths.append(path)

        return paths, next_token

    async def _store_message(self, message_id: str) -> Optional[str]:
        """Fetch message and store as JSON in canonical storage."""
        msg = self.service.users().messages().get(
            userId='me',
            id=message_id,
            format='full'
        ).execute()

        headers = {h['name']: h['value'] for h in msg['payload']['headers']}
        body = self._extract_body(msg['payload'])

        # Create raw artifact JSON
        raw_data = {
            '@context': 'https://continuum.dev/schema/v1',
            '@type': 'RawEmail',
            '@id': create_urn('raw-email', message_id),
            'user_id': self.user_id,
            'source_type': 'gmail',
            'source_id': message_id,
            'content_type': 'email',
            'raw_content': body,
            'metadata': {
                'from': headers.get('From'),
                'to': headers.get('To'),
                'cc': headers.get('Cc'),
                'subject': headers.get('Subject'),
                'date': headers.get('Date'),
                'thread_id': msg.get('threadId'),
                'labels': msg.get('labelIds', []),
            },
            'fetched_at': datetime.utcnow().isoformat(),
            'status': 'pending'
        }

        # Write to storage
        path = f"users/{self.user_id}/raw/email/{message_id}.json"
        await self.storage.write_raw_data(
            self.user_id, 
            'email', 
            message_id, 
            raw_data
        )

        return path

    def _extract_body(self, payload: dict) -> str:
        """Extract text body from email payload."""
        if 'parts' in payload:
            for part in payload['parts']:
                if part['mimeType'] == 'text/plain':
                    data = part['body'].get('data', '')
                    return base64.urlsafe_b64decode(data).decode('utf-8')
            return self._extract_body(payload['parts'][0])

        data = payload['body'].get('data', '')
        if data:
            return base64.urlsafe_b64decode(data).decode('utf-8')
        return ''

    async def get_sync_token(self) -> Optional[str]:
        """Get history ID for incremental sync."""
        profile = self.service.users().getProfile(userId='me').execute()
        return profile.get('historyId')

    async def sync_incremental(self, start_history_id: str) -> List[str]:
        """Incremental sync using history API."""
        results = self.service.users().history().list(
            userId='me',
            startHistoryId=start_history_id,
            historyTypes=['messageAdded']
        ).execute()

        paths = []
        for history in results.get('history', []):
            for msg in history.get('messagesAdded', []):
                path = await self._store_message(msg['message']['id'])
                if path:
                    paths.append(path)

        return paths
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create Gmail sync service that fetches emails and stores as JSON files in canonical storage.

1. Read existing code:
   - backend/integrations/google/auth.py (OAuth patterns)
   - backend/storage/interface.py (storage service)
   - backend/memory/schemas/base.py (URN creation)

2. Create backend/integrations/google/gmail.py with:
   - GmailSyncService class
   - sync_messages() - fetch and store messages as JSON
   - _store_message() - convert message to JSON and write to storage
   - _extract_body() - extract text from email payload
   - get_sync_token() - get history ID for incremental
   - sync_incremental() - sync new messages since last sync
   - Write JSON files to users/{user_id}/raw/email/{message_id}.json

3. Add tests in tests/integrations/test_gmail.py

4. Commit: "Add Gmail sync service with canonical storage"
```

---

### Agent 2: Calendar Sync Service

**Scope:** Fetch calendar events and store as JSON files in canonical storage

**Files:**
- `backend/integrations/google/calendar.py` (NEW)

**Deliverables:**
```python
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta

from backend.storage.interface import StorageService, get_storage_service
from backend.memory.schemas.base import create_urn

class CalendarSyncService:
    """Sync Google Calendar events to canonical storage as JSON files."""

    def __init__(self, user_id: str, credentials: Credentials):
        self.user_id = user_id
        self.service = build('calendar', 'v3', credentials=credentials)
        self.storage: StorageService = get_storage_service()

    async def sync_events(
        self,
        calendar_id: str = 'primary',
        time_min: Optional[datetime] = None,
        time_max: Optional[datetime] = None,
        max_results: int = 100,
        page_token: Optional[str] = None
    ) -> tuple[List[str], Optional[str]]:
        """
        Fetch calendar events and store as JSON files.
        Returns (list of storage paths, next_page_token)
        """
        if not time_min:
            time_min = datetime.utcnow() - timedelta(days=365)
        if not time_max:
            time_max = datetime.utcnow() + timedelta(days=30)

        results = self.service.events().list(
            calendarId=calendar_id,
            timeMin=time_min.isoformat() + 'Z',
            timeMax=time_max.isoformat() + 'Z',
            maxResults=max_results,
            singleEvents=True,
            orderBy='startTime',
            pageToken=page_token
        ).execute()

        events = results.get('items', [])
        next_token = results.get('nextPageToken')

        paths = []
        for event in events:
            path = await self._store_event(event)
            paths.append(path)

        return paths, next_token

    async def _store_event(self, event: dict) -> str:
        """Store calendar event as JSON in canonical storage."""
        attendees = []
        for attendee in event.get('attendees', []):
            attendees.append({
                'email': attendee.get('email'),
                'name': attendee.get('displayName'),
                'response': attendee.get('responseStatus'),
                'organizer': attendee.get('organizer', False)
            })

        content = f"Event: {event.get('summary', 'No title')}\n"
        if event.get('description'):
            content += f"\nDescription:\n{event['description']}\n"
        if event.get('location'):
            content += f"\nLocation: {event['location']}\n"

        raw_data = {
            '@context': 'https://continuum.dev/schema/v1',
            '@type': 'RawCalendarEvent',
            '@id': create_urn('raw-calendar', event['id']),
            'user_id': self.user_id,
            'source_type': 'google_calendar',
            'source_id': event['id'],
            'content_type': 'calendar_event',
            'raw_content': content,
            'metadata': {
                'summary': event.get('summary'),
                'description': event.get('description'),
                'location': event.get('location'),
                'start': event.get('start'),
                'end': event.get('end'),
                'attendees': attendees,
                'organizer': event.get('organizer'),
                'status': event.get('status'),
                'recurring_event_id': event.get('recurringEventId'),
                'html_link': event.get('htmlLink'),
            },
            'fetched_at': datetime.utcnow().isoformat(),
            'status': 'pending'
        }

        path = f"users/{self.user_id}/raw/calendar/{event['id']}.json"
        await self.storage.write_raw_data(
            self.user_id,
            'calendar',
            event['id'],
            raw_data
        )

        return path

    async def sync_all_calendars(self) -> List[str]:
        """Sync events from all calendars."""
        calendars = self.service.calendarList().list().execute()
        all_paths = []

        for calendar in calendars.get('items', []):
            paths, _ = await self.sync_events(calendar_id=calendar['id'])
            all_paths.extend(paths)

        return all_paths
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create Calendar sync service that fetches events and stores as JSON files.

1. Read existing code:
   - backend/integrations/google/auth.py
   - backend/storage/interface.py
   - backend/memory/schemas/base.py

2. Create backend/integrations/google/calendar.py with:
   - CalendarSyncService class
   - sync_events() - fetch and store events as JSON
   - _store_event() - convert event to JSON and write to storage
   - sync_all_calendars() - sync from all user calendars
   - Write JSON files to users/{user_id}/raw/calendar/{event_id}.json

3. Add tests in tests/integrations/test_calendar.py

4. Commit: "Add Calendar sync service with canonical storage"
```

---

### Agent 3: Contacts Sync Service

**Scope:** Fetch contacts and store as JSON files in canonical storage

**Files:**
- `backend/integrations/google/contacts.py` (NEW)

**Deliverables:**
```python
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from typing import List, Optional, Dict, Any
from datetime import datetime

from backend.storage.interface import StorageService, get_storage_service
from backend.memory.schemas.base import create_urn

class ContactsSyncService:
    """Sync Google Contacts to canonical storage as JSON files."""

    def __init__(self, user_id: str, credentials: Credentials):
        self.user_id = user_id
        self.service = build('people', 'v1', credentials=credentials)
        self.storage: StorageService = get_storage_service()

    async def sync_contacts(
        self,
        page_size: int = 100,
        page_token: Optional[str] = None
    ) -> tuple[List[str], Optional[str]]:
        """
        Fetch contacts and store as JSON files.
        Returns (list of storage paths, next_page_token)
        """
        results = self.service.people().connections().list(
            resourceName='people/me',
            pageSize=page_size,
            pageToken=page_token,
            personFields='names,emailAddresses,phoneNumbers,organizations,addresses,birthdays,biographies,relations,photos'
        ).execute()

        connections = results.get('connections', [])
        next_token = results.get('nextPageToken')

        paths = []
        for person in connections:
            path = await self._store_contact(person)
            paths.append(path)

        return paths, next_token

    async def _store_contact(self, person: dict) -> str:
        """Store contact as JSON in canonical storage."""
        names = person.get('names', [{}])
        primary_name = names[0] if names else {}
        display_name = primary_name.get('displayName', 'Unknown')

        emails = [
            {'email': e.get('value'), 'type': e.get('type')}
            for e in person.get('emailAddresses', [])
        ]

        phones = [
            {'number': p.get('value'), 'type': p.get('type')}
            for p in person.get('phoneNumbers', [])
        ]

        orgs = [
            {
                'name': o.get('name'),
                'title': o.get('title'),
                'department': o.get('department')
            }
            for o in person.get('organizations', [])
        ]

        content = f"Contact: {display_name}\n"
        if emails:
            content += f"Email: {emails[0]['email']}\n"
        if orgs and orgs[0].get('name'):
            content += f"Organization: {orgs[0]['name']}\n"
            if orgs[0].get('title'):
                content += f"Title: {orgs[0]['title']}\n"

        resource_name = person.get('resourceName', '')
        contact_id = resource_name.replace('people/', '') if resource_name else str(hash(display_name))

        raw_data = {
            '@context': 'https://continuum.dev/schema/v1',
            '@type': 'RawContact',
            '@id': create_urn('raw-contact', contact_id),
            'user_id': self.user_id,
            'source_type': 'google_contacts',
            'source_id': resource_name,
            'content_type': 'contact',
            'raw_content': content,
            'metadata': {
                'display_name': display_name,
                'given_name': primary_name.get('givenName'),
                'family_name': primary_name.get('familyName'),
                'emails': emails,
                'phones': phones,
                'organizations': orgs,
                'addresses': person.get('addresses', []),
                'birthdays': person.get('birthdays', []),
                'biographies': person.get('biographies', []),
                'relations': person.get('relations', []),
                'photo_url': person.get('photos', [{}])[0].get('url') if person.get('photos') else None,
            },
            'fetched_at': datetime.utcnow().isoformat(),
            'status': 'pending'
        }

        path = f"users/{self.user_id}/raw/contact/{contact_id}.json"
        await self.storage.write_raw_data(
            self.user_id,
            'contact',
            contact_id,
            raw_data
        )

        return path

    async def sync_all(self) -> List[str]:
        """Sync all contacts with pagination."""
        all_paths = []
        page_token = None

        while True:
            paths, page_token = await self.sync_contacts(page_token=page_token)
            all_paths.extend(paths)
            if not page_token:
                break

        return all_paths
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create Contacts sync service that fetches contacts and stores as JSON files.

1. Read existing code:
   - backend/integrations/google/auth.py
   - backend/storage/interface.py
   - backend/memory/schemas/base.py

2. Create backend/integrations/google/contacts.py with:
   - ContactsSyncService class
   - sync_contacts() - fetch and store contacts as JSON
   - _store_contact() - convert contact to JSON and write to storage
   - sync_all() - paginate through all contacts
   - Write JSON files to users/{user_id}/raw/contact/{contact_id}.json

3. Add tests in tests/integrations/test_contacts.py

4. Commit: "Add Contacts sync service with canonical storage"
```

---

### Agent 4: Background Sync Worker

**Scope:** Background worker that orchestrates sync and triggers extraction

**Files:**
- `backend/services/sync_worker.py` (NEW)
- `backend/api/v1/sync.py` (NEW)

**Deliverables:**
```python
from typing import Optional, Dict, Any, List
from datetime import datetime
from uuid import UUID
import asyncio
import logging

from supabase import create_client, Client
from backend.config import settings
from backend.storage.interface import get_storage_service
from backend.integrations.google.auth import GoogleAuthService
from backend.integrations.google.gmail import GmailSyncService
from backend.integrations.google.calendar import CalendarSyncService
from backend.integrations.google.contacts import ContactsSyncService

logger = logging.getLogger(__name__)

class SyncWorker:
    """Background worker for data synchronization."""

    def __init__(self):
        self.google_auth = GoogleAuthService()
        self.storage = get_storage_service()
        self.supabase: Client = create_client(
            settings.supabase_url,
            settings.supabase_service_key
        )

    async def sync_user_sources(self, user_id: str) -> Dict[str, Any]:
        """Sync all data sources for a user."""
        # Get active sources from Postgres
        response = self.supabase.table('data_sources').select('*').eq(
            'user_id', user_id
        ).eq('is_active', True).execute()

        sources = response.data

        results = {
            'synced': [],
            'failed': [],
            'total_files': 0
        }

        for source in sources:
            try:
                paths = await self._sync_source(user_id, source)
                results['synced'].append(source['source_type'])
                results['total_files'] += len(paths)

                # Update last_sync in Postgres
                self.supabase.table('data_sources').update({
                    'last_synced_at': datetime.utcnow().isoformat(),
                    'sync_cursor': source.get('sync_cursor')
                }).eq('id', source['id']).execute()

            except Exception as e:
                logger.error(f"Sync failed for {source['source_type']}: {e}")
                results['failed'].append({
                    'source': source['source_type'],
                    'error': str(e)
                })

        return results

    async def _sync_source(self, user_id: str, source: Dict) -> List[str]:
        """Sync a single data source. Returns list of storage paths."""
        credentials = self.google_auth.get_credentials(source['credentials_encrypted'])

        if source['source_type'] == 'gmail':
            service = GmailSyncService(user_id, credentials)
            paths, _ = await service.sync_messages()
        elif source['source_type'] == 'google_calendar':
            service = CalendarSyncService(user_id, credentials)
            paths, _ = await service.sync_events()
        elif source['source_type'] == 'google_contacts':
            service = ContactsSyncService(user_id, credentials)
            paths, _ = await service.sync_contacts()
        else:
            logger.warning(f"Unknown source type: {source['source_type']}")
            return []

        return paths

    async def run_continuous(self, interval_minutes: int = 30):
        """Run sync worker continuously."""
        logger.info(f"Starting sync worker with {interval_minutes}min interval")

        while True:
            try:
                # Get all users with connected sources
                response = self.supabase.table('data_sources').select(
                    'user_id'
                ).eq('is_active', True).execute()
                
                user_ids = list(set(row['user_id'] for row in response.data))

                for user_id in user_ids:
                    try:
                        results = await self.sync_user_sources(user_id)
                        logger.info(f"User {user_id}: synced {results['total_files']} files")
                    except Exception as e:
                        logger.error(f"Failed to sync user {user_id}: {e}")

            except Exception as e:
                logger.error(f"Sync worker error: {e}")

            await asyncio.sleep(interval_minutes * 60)


# CLI entry point
async def main():
    worker = SyncWorker()
    await worker.run_continuous()

if __name__ == "__main__":
    asyncio.run(main())
```

**API Endpoints:**
```python
# backend/api/v1/sync.py
from fastapi import APIRouter, Depends, BackgroundTasks
from backend.auth.dependencies import get_current_user
from backend.services.sync_worker import SyncWorker

router = APIRouter(prefix="/sync", tags=["sync"])

@router.post("/trigger")
async def trigger_sync(
    background_tasks: BackgroundTasks,
    user = Depends(get_current_user)
):
    """Trigger manual sync for current user."""
    worker = SyncWorker()
    background_tasks.add_task(worker.sync_user_sources, user.id)
    return {"status": "sync_started"}

@router.get("/status")
async def get_sync_status(user = Depends(get_current_user)):
    """Get sync status for current user."""
    # Query data_sources table for status
    pass
```

**Task Prompt:**
```
Working in worktree: ../epic-cognitive-memory/
Branch: epic/cognitive-memory

Create background sync worker for orchestrating data synchronization.

1. Read existing code:
   - backend/integrations/google/*.py (sync services)
   - backend/storage/interface.py (storage service)
   - backend/config.py (Supabase settings)

2. Create backend/services/sync_worker.py with:
   - SyncWorker class
   - sync_user_sources() - sync all sources for a user
   - _sync_source() - sync individual source type
   - run_continuous() - continuous background sync
   - Uses Supabase Postgres for sync state (data_sources table)
   - Writes raw data to canonical storage

3. Create backend/api/v1/sync.py with:
   - POST /sync/trigger - trigger manual sync
   - GET /sync/status - get sync status

4. Commit: "Add background sync worker with canonical storage"
```

---

## Database Schema (Supabase Postgres)

The sync state tracking stays in Supabase Postgres:

```sql
-- Data source tracking (sync metadata, NOT memory data)
CREATE TABLE data_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES auth.users NOT NULL,
    source_type TEXT NOT NULL,  -- gmail, google_calendar, google_contacts
    credentials_encrypted TEXT,
    last_synced_at TIMESTAMPTZ,
    sync_cursor TEXT,  -- history ID or page token
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- RLS
ALTER TABLE data_sources ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users access own sources" ON data_sources
    FOR ALL USING (auth.uid() = user_id);
```

---

## Post-Completion

After all 4 agents complete:

```bash
cd ../epic-cognitive-memory

# Verify files created
ls backend/integrations/google/
# Should see: gmail.py, calendar.py, contacts.py

ls backend/services/
# Should see: sync_worker.py

# Test sync services
uv run pytest tests/integrations/

# Test storage writes
uv run python -c "
from backend.storage import get_storage_service
storage = get_storage_service()
print('Storage service connected')
"

# Merge and continue to Week 5-6
```
