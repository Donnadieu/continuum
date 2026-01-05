# Week 3-4: Google Sync Services

## Prerequisites
- Week 1-2 complete (schema models exist, migrations applied)
- Google OAuth working (already implemented)

## Launch 4 Parallel Agents

---

### Agent 1: Gmail Sync Service

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Gmail sync service that fetches emails and stores as RawArtifacts.

1. Read existing code:
   - backend/integrations/google/auth.py (OAuth patterns)
   - backend/db/models/raw_artifact.py (storage model)
   - backend/db/models/data_source.py (source tracking)

2. Create backend/integrations/google/gmail.py:

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from typing import List, Optional
from datetime import datetime
import base64

from backend.db.models import RawArtifact, DataSource
from backend.integrations.google.auth import GoogleAuthService

class GmailSyncService:
    """Sync Gmail messages to RawArtifacts."""

    def __init__(self, user_id: str, credentials: Credentials):
        self.user_id = user_id
        self.service = build('gmail', 'v1', credentials=credentials)

    async def sync_messages(
        self,
        max_results: int = 100,
        after_date: Optional[datetime] = None,
        page_token: Optional[str] = None
    ) -> tuple[List[RawArtifact], Optional[str]]:
        """
        Fetch messages and convert to RawArtifacts.
        Returns (artifacts, next_page_token)
        """
        # Build query
        query = ""
        if after_date:
            query = f"after:{after_date.strftime('%Y/%m/%d')}"

        # List messages
        results = self.service.users().messages().list(
            userId='me',
            q=query,
            maxResults=max_results,
            pageToken=page_token
        ).execute()

        messages = results.get('messages', [])
        next_token = results.get('nextPageToken')

        artifacts = []
        for msg in messages:
            artifact = await self._message_to_artifact(msg['id'])
            if artifact:
                artifacts.append(artifact)

        return artifacts, next_token

    async def _message_to_artifact(self, message_id: str) -> Optional[RawArtifact]:
        """Convert a Gmail message to RawArtifact."""
        msg = self.service.users().messages().get(
            userId='me',
            id=message_id,
            format='full'
        ).execute()

        headers = {h['name']: h['value'] for h in msg['payload']['headers']}

        # Extract body
        body = self._extract_body(msg['payload'])

        return RawArtifact(
            user_id=self.user_id,
            source_type='gmail',
            source_id=message_id,
            content_type='email',
            raw_content=body,
            metadata={
                'from': headers.get('From'),
                'to': headers.get('To'),
                'cc': headers.get('Cc'),
                'subject': headers.get('Subject'),
                'date': headers.get('Date'),
                'thread_id': msg.get('threadId'),
                'labels': msg.get('labelIds', []),
            },
            fetched_at=datetime.utcnow(),
            status='pending'
        )

    def _extract_body(self, payload: dict) -> str:
        """Extract text body from email payload."""
        # Handle multipart
        if 'parts' in payload:
            for part in payload['parts']:
                if part['mimeType'] == 'text/plain':
                    data = part['body'].get('data', '')
                    return base64.urlsafe_b64decode(data).decode('utf-8')
            # Fallback to first part
            return self._extract_body(payload['parts'][0])

        # Handle simple body
        data = payload['body'].get('data', '')
        if data:
            return base64.urlsafe_b64decode(data).decode('utf-8')
        return ''

    async def get_sync_token(self) -> Optional[str]:
        """Get history ID for incremental sync."""
        profile = self.service.users().getProfile(userId='me').execute()
        return profile.get('historyId')

    async def sync_incremental(self, start_history_id: str) -> List[RawArtifact]:
        """Incremental sync using history API."""
        results = self.service.users().history().list(
            userId='me',
            startHistoryId=start_history_id,
            historyTypes=['messageAdded']
        ).execute()

        artifacts = []
        for history in results.get('history', []):
            for msg in history.get('messagesAdded', []):
                artifact = await self._message_to_artifact(msg['message']['id'])
                if artifact:
                    artifacts.append(artifact)

        return artifacts

3. Add tests in tests/integrations/test_gmail.py

4. Commit: "Add Gmail sync service"
```

---

### Agent 2: Calendar Sync Service

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Calendar sync service that fetches events and stores as RawArtifacts.

1. Read existing code:
   - backend/integrations/google/auth.py
   - backend/db/models/raw_artifact.py

2. Create backend/integrations/google/calendar.py:

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from typing import List, Optional
from datetime import datetime, timedelta

from backend.db.models import RawArtifact

class CalendarSyncService:
    """Sync Google Calendar events to RawArtifacts."""

    def __init__(self, user_id: str, credentials: Credentials):
        self.user_id = user_id
        self.service = build('calendar', 'v3', credentials=credentials)

    async def sync_events(
        self,
        calendar_id: str = 'primary',
        time_min: Optional[datetime] = None,
        time_max: Optional[datetime] = None,
        max_results: int = 100,
        page_token: Optional[str] = None
    ) -> tuple[List[RawArtifact], Optional[str]]:
        """
        Fetch calendar events and convert to RawArtifacts.
        Returns (artifacts, next_page_token)
        """
        if not time_min:
            time_min = datetime.utcnow() - timedelta(days=365)  # Last year
        if not time_max:
            time_max = datetime.utcnow() + timedelta(days=30)   # Next month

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

        artifacts = []
        for event in events:
            artifact = self._event_to_artifact(event)
            artifacts.append(artifact)

        return artifacts, next_token

    def _event_to_artifact(self, event: dict) -> RawArtifact:
        """Convert a Calendar event to RawArtifact."""
        # Extract attendees
        attendees = []
        for attendee in event.get('attendees', []):
            attendees.append({
                'email': attendee.get('email'),
                'name': attendee.get('displayName'),
                'response': attendee.get('responseStatus'),
                'organizer': attendee.get('organizer', False)
            })

        # Build content from event details
        content = f"Event: {event.get('summary', 'No title')}\n"
        if event.get('description'):
            content += f"\nDescription:\n{event['description']}\n"
        if event.get('location'):
            content += f"\nLocation: {event['location']}\n"

        return RawArtifact(
            user_id=self.user_id,
            source_type='google_calendar',
            source_id=event['id'],
            content_type='calendar_event',
            raw_content=content,
            metadata={
                'summary': event.get('summary'),
                'description': event.get('description'),
                'location': event.get('location'),
                'start': event.get('start'),
                'end': event.get('end'),
                'attendees': attendees,
                'organizer': event.get('organizer'),
                'recurring_event_id': event.get('recurringEventId'),
                'status': event.get('status'),
                'html_link': event.get('htmlLink'),
                'conference_data': event.get('conferenceData'),
            },
            fetched_at=datetime.utcnow(),
            status='pending'
        )

    async def list_calendars(self) -> List[dict]:
        """List all calendars accessible to user."""
        results = self.service.calendarList().list().execute()
        return results.get('items', [])

    async def sync_all_calendars(self) -> List[RawArtifact]:
        """Sync events from all calendars."""
        calendars = await self.list_calendars()
        all_artifacts = []

        for cal in calendars:
            artifacts, _ = await self.sync_events(calendar_id=cal['id'])
            all_artifacts.extend(artifacts)

        return all_artifacts

3. Add tests in tests/integrations/test_calendar.py

4. Commit: "Add Calendar sync service"
```

---

### Agent 3: Contacts Sync Service

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create Contacts sync service that fetches contacts and stores as RawArtifacts.

1. Read existing code:
   - backend/integrations/google/auth.py
   - backend/db/models/raw_artifact.py

2. Create backend/integrations/google/contacts.py:

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from typing import List, Optional
from datetime import datetime

from backend.db.models import RawArtifact

class ContactsSyncService:
    """Sync Google Contacts to RawArtifacts."""

    def __init__(self, user_id: str, credentials: Credentials):
        self.user_id = user_id
        self.service = build('people', 'v1', credentials=credentials)

    async def sync_contacts(
        self,
        page_size: int = 100,
        page_token: Optional[str] = None
    ) -> tuple[List[RawArtifact], Optional[str]]:
        """
        Fetch contacts and convert to RawArtifacts.
        Returns (artifacts, next_page_token)
        """
        results = self.service.people().connections().list(
            resourceName='people/me',
            pageSize=page_size,
            pageToken=page_token,
            personFields='names,emailAddresses,phoneNumbers,organizations,addresses,birthdays,biographies,photos,relations,memberships'
        ).execute()

        connections = results.get('connections', [])
        next_token = results.get('nextPageToken')

        artifacts = []
        for person in connections:
            artifact = self._person_to_artifact(person)
            artifacts.append(artifact)

        return artifacts, next_token

    def _person_to_artifact(self, person: dict) -> RawArtifact:
        """Convert a Google Contact to RawArtifact."""
        # Extract primary name
        names = person.get('names', [{}])
        primary_name = names[0] if names else {}
        display_name = primary_name.get('displayName', 'Unknown')

        # Extract emails
        emails = [
            {'email': e.get('value'), 'type': e.get('type')}
            for e in person.get('emailAddresses', [])
        ]

        # Extract phones
        phones = [
            {'number': p.get('value'), 'type': p.get('type')}
            for p in person.get('phoneNumbers', [])
        ]

        # Extract organizations
        orgs = [
            {
                'name': o.get('name'),
                'title': o.get('title'),
                'department': o.get('department')
            }
            for o in person.get('organizations', [])
        ]

        # Build content
        content = f"Contact: {display_name}\n"
        if emails:
            content += f"Email: {emails[0]['email']}\n"
        if orgs and orgs[0].get('name'):
            content += f"Organization: {orgs[0]['name']}\n"
            if orgs[0].get('title'):
                content += f"Title: {orgs[0]['title']}\n"

        return RawArtifact(
            user_id=self.user_id,
            source_type='google_contacts',
            source_id=person.get('resourceName'),
            content_type='contact',
            raw_content=content,
            metadata={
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
            fetched_at=datetime.utcnow(),
            status='pending'
        )

    async def sync_all(self) -> List[RawArtifact]:
        """Sync all contacts with pagination."""
        all_artifacts = []
        page_token = None

        while True:
            artifacts, page_token = await self.sync_contacts(page_token=page_token)
            all_artifacts.extend(artifacts)
            if not page_token:
                break

        return all_artifacts

3. Add tests in tests/integrations/test_contacts.py

4. Commit: "Add Contacts sync service"
```

---

### Agent 4: Background Sync Worker

```
Working in: /Users/donnadieu/Repos/continuum
Branch: epic/cognitive-memory

Create background job runner for sync operations.

1. Read existing code:
   - backend/integrations/google/*.py (sync services)
   - backend/db/repositories/ (data access patterns)

2. Create backend/services/sync_worker.py:

from typing import Optional
from datetime import datetime
from uuid import UUID
import asyncio
import logging

from backend.db.session import get_session
from backend.db.models import DataSource, RawArtifact, User
from backend.db.repositories.data_source import DataSourceRepository
from backend.db.repositories.raw_artifact import RawArtifactRepository
from backend.integrations.google.auth import GoogleAuthService
from backend.integrations.google.gmail import GmailSyncService
from backend.integrations.google.calendar import CalendarSyncService
from backend.integrations.google.contacts import ContactsSyncService

logger = logging.getLogger(__name__)

class SyncWorker:
    """Background worker for data synchronization."""

    def __init__(self):
        self.google_auth = GoogleAuthService()

    async def sync_user_sources(self, user_id: UUID) -> dict:
        """Sync all data sources for a user."""
        async with get_session() as session:
            repo = DataSourceRepository(session)
            sources = await repo.get_by_user(user_id)

            results = {
                'synced': [],
                'failed': [],
                'total_artifacts': 0
            }

            for source in sources:
                try:
                    count = await self._sync_source(user_id, source)
                    results['synced'].append(source.source_type)
                    results['total_artifacts'] += count

                    # Update last_sync
                    await repo.update(source.id, {'last_synced_at': datetime.utcnow()})

                except Exception as e:
                    logger.error(f"Sync failed for {source.source_type}: {e}")
                    results['failed'].append({
                        'source': source.source_type,
                        'error': str(e)
                    })

            return results

    async def _sync_source(self, user_id: UUID, source: DataSource) -> int:
        """Sync a single data source. Returns artifact count."""
        credentials = self.google_auth.get_credentials(source.credentials_encrypted)

        if source.source_type == 'gmail':
            service = GmailSyncService(str(user_id), credentials)
            artifacts, _ = await service.sync_messages()
        elif source.source_type == 'google_calendar':
            service = CalendarSyncService(str(user_id), credentials)
            artifacts, _ = await service.sync_events()
        elif source.source_type == 'google_contacts':
            service = ContactsSyncService(str(user_id), credentials)
            artifacts, _ = await service.sync_contacts()
        else:
            logger.warning(f"Unknown source type: {source.source_type}")
            return 0

        # Save artifacts
        async with get_session() as session:
            artifact_repo = RawArtifactRepository(session)
            for artifact in artifacts:
                # Check for duplicates by source_id
                existing = await artifact_repo.get_by_source_id(
                    user_id, source.source_type, artifact.source_id
                )
                if not existing:
                    await artifact_repo.create(artifact)

        return len(artifacts)

    async def run_continuous(self, interval_minutes: int = 30):
        """Run sync worker continuously."""
        logger.info(f"Starting sync worker with {interval_minutes}min interval")

        while True:
            try:
                async with get_session() as session:
                    # Get all users with connected sources
                    users = await session.execute(
                        "SELECT DISTINCT user_id FROM data_sources WHERE is_active = true"
                    )
                    user_ids = [row[0] for row in users]

                for user_id in user_ids:
                    try:
                        results = await self.sync_user_sources(user_id)
                        logger.info(f"User {user_id}: synced {results['total_artifacts']} artifacts")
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

3. Create backend/api/v1/sync.py with endpoints:
   - POST /api/v1/sync/trigger - trigger manual sync
   - GET /api/v1/sync/status - get sync status

4. Add RawArtifactRepository if not exists

5. Commit: "Add background sync worker"
```

---

## Post-Completion

After all 4 agents complete:

```bash
cd ../epic-cognitive-memory

# Test sync services
uv run pytest tests/integrations/

# Test manual sync
uv run python -c "
from backend.services.sync_worker import SyncWorker
import asyncio
worker = SyncWorker()
# Test with a user ID
"

# Merge and continue to Week 5-6
```
