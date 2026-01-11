"""Google Contacts sync service with canonical storage.

This module provides a service for synchronizing Google Contacts data
and storing contacts as JSON-LD files in canonical storage.
"""

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

import structlog
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from pydantic import BaseModel, ConfigDict, Field

from backend.memory.schemas.base import SCHEMA_CONTEXT, create_urn
from backend.storage.interface import StorageService, get_storage_service

logger = structlog.get_logger()


class ContactRecord(BaseModel):
    """Canonical JSON-LD record for a Google Contact.

    Stores contact information in JSON-LD format with proper
    @context, @type, and @id fields for linked data compatibility.
    """
    model_config = ConfigDict(populate_by_name=True)

    context: str = Field(
        alias='@context',
        default=SCHEMA_CONTEXT,
        description="JSON-LD context URL"
    )
    type_name: str = Field(
        alias='@type',
        default='Contact',
        description="Record type for JSON-LD"
    )
    id: str = Field(
        alias='@id',
        description="Unique URN identifier for this contact"
    )

    # Core fields
    user_id: str = Field(description="Owner user ID for data isolation")
    google_resource_name: str = Field(description="Google People API resource name")

    # Name fields
    display_name: Optional[str] = Field(default=None, description="Full display name")
    given_name: Optional[str] = Field(default=None, description="First name")
    family_name: Optional[str] = Field(default=None, description="Last name")

    # Contact information
    email_addresses: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of email addresses with type and value"
    )
    phone_numbers: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of phone numbers with type and value"
    )

    # Organization
    organizations: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of organizations (companies, roles)"
    )

    # Additional metadata
    photo_url: Optional[str] = Field(default=None, description="URL to contact photo")
    birthday: Optional[str] = Field(default=None, description="Birthday in ISO format")
    addresses: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of physical addresses"
    )

    # Sync metadata
    synced_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When this record was last synced"
    )
    source_etag: Optional[str] = Field(
        default=None,
        description="Google API etag for change detection"
    )


class SyncResult(BaseModel):
    """Result of a contacts sync operation."""

    total_contacts: int = Field(default=0, description="Total contacts fetched")
    synced_contacts: int = Field(default=0, description="Contacts successfully stored")
    failed_contacts: int = Field(default=0, description="Contacts that failed to store")
    errors: List[str] = Field(default_factory=list, description="Error messages")
    raw_items: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Raw contact items for extraction processing"
    )


class ContactsSyncService:
    """Service for syncing Google Contacts to canonical storage.

    Fetches contacts from Google People API and stores them as
    JSON-LD files in the configured storage backend.

    Storage path pattern: users/{user_id}/raw/contact/{contact_id}.json
    """

    def __init__(
        self,
        storage_service: Optional[StorageService] = None,
    ):
        """Initialize the contacts sync service.

        Args:
            storage_service: Optional storage service override for testing.
        """
        self._storage = storage_service or get_storage_service()

    def _build_people_service(self, credentials: Credentials):
        """Build the Google People API service client.

        Args:
            credentials: Google OAuth credentials.

        Returns:
            Google People API service resource.
        """
        return build('people', 'v1', credentials=credentials)

    def _extract_contact_id(self, resource_name: str) -> str:
        """Extract the contact ID from a Google resource name.

        Args:
            resource_name: Google People API resource name (e.g., 'people/c12345')

        Returns:
            The contact ID portion (e.g., 'c12345')
        """
        # Resource names are in format 'people/c12345'
        if '/' in resource_name:
            return resource_name.split('/')[-1]
        return resource_name

    def _parse_google_contact(
        self,
        google_contact: Dict[str, Any],
        user_id: UUID,
    ) -> ContactRecord:
        """Parse a Google contact into a ContactRecord.

        Args:
            google_contact: Raw contact data from Google People API.
            user_id: The user ID for ownership.

        Returns:
            Parsed ContactRecord with JSON-LD structure.
        """
        resource_name = google_contact.get('resourceName', '')
        contact_id = self._extract_contact_id(resource_name)

        # Generate URN for this contact
        urn = create_urn('contact', str(user_id), contact_id)

        # Extract names
        names = google_contact.get('names', [])
        primary_name = names[0] if names else {}

        # Extract email addresses
        emails = []
        for email in google_contact.get('emailAddresses', []):
            emails.append({
                'value': email.get('value'),
                'type': email.get('type', 'other'),
                'primary': email.get('metadata', {}).get('primary', False),
            })

        # Extract phone numbers
        phones = []
        for phone in google_contact.get('phoneNumbers', []):
            phones.append({
                'value': phone.get('value'),
                'type': phone.get('type', 'other'),
                'primary': phone.get('metadata', {}).get('primary', False),
            })

        # Extract organizations
        orgs = []
        for org in google_contact.get('organizations', []):
            orgs.append({
                'name': org.get('name'),
                'title': org.get('title'),
                'department': org.get('department'),
                'type': org.get('type', 'work'),
                'current': org.get('current', False),
            })

        # Extract photo URL
        photos = google_contact.get('photos', [])
        photo_url = photos[0].get('url') if photos else None

        # Extract birthday
        birthdays = google_contact.get('birthdays', [])
        birthday = None
        if birthdays:
            date = birthdays[0].get('date', {})
            if date:
                year = date.get('year', '')
                month = str(date.get('month', '')).zfill(2)
                day = str(date.get('day', '')).zfill(2)
                if year and month and day:
                    birthday = f"{year}-{month}-{day}"
                elif month and day:
                    birthday = f"--{month}-{day}"  # No year available

        # Extract addresses
        addresses = []
        for addr in google_contact.get('addresses', []):
            addresses.append({
                'formatted': addr.get('formattedValue'),
                'street': addr.get('streetAddress'),
                'city': addr.get('city'),
                'region': addr.get('region'),
                'postal_code': addr.get('postalCode'),
                'country': addr.get('country'),
                'type': addr.get('type', 'other'),
            })

        # Get etag for change detection
        etag = google_contact.get('etag')

        return ContactRecord(
            **{'@id': urn},  # Using dict for aliased field
            user_id=str(user_id),
            google_resource_name=resource_name,
            display_name=primary_name.get('displayName'),
            given_name=primary_name.get('givenName'),
            family_name=primary_name.get('familyName'),
            email_addresses=emails,
            phone_numbers=phones,
            organizations=orgs,
            photo_url=photo_url,
            birthday=birthday,
            addresses=addresses,
            source_etag=etag,
        )

    async def _store_contact(
        self,
        contact: ContactRecord,
        user_id: UUID,
    ) -> tuple[str, Dict[str, Any]]:
        """Store a contact as JSON in canonical storage.

        Args:
            contact: The contact record to store.
            user_id: The user ID for storage path.

        Returns:
            Tuple of (storage_path, raw_item):
                - storage_path: The storage path where the contact was written.
                - raw_item: Dict with extraction-ready fields (id, display_name,
                  email_addresses, phone_numbers, organizations, source_type,
                  source_integration).
        """
        # Extract contact ID from URN for filename
        contact_id = self._extract_contact_id(contact.google_resource_name)

        # Build storage path: users/{user_id}/raw/contact/{contact_id}.json
        # Convert Pydantic model to dict for storage
        contact_data = contact.model_dump(by_alias=True)

        # Write to storage using write_raw_data
        path = await self._storage.write_raw_data(
            user_id=user_id,
            data_type="contact",
            data_id=contact_id,
            data=contact_data,
        )

        logger.debug(
            "Stored contact",
            path=path,
            contact_id=contact_id,
            display_name=contact.display_name,
        )

        # Build raw item for extraction processing
        raw_item: Dict[str, Any] = {
            "id": contact_id,
            "display_name": contact.display_name,
            "email_addresses": contact.email_addresses,
            "phone_numbers": contact.phone_numbers,
            "organizations": contact.organizations,
            "source_type": "google_contacts",
            "source_integration": "contacts",
        }

        return path, raw_item

    async def sync_contacts(
        self,
        user_id: UUID,
        credentials: Credentials,
        page_size: int = 100,
    ) -> SyncResult:
        """Sync contacts from Google and store as JSON files.

        Fetches a single page of contacts and stores them.
        Use sync_all() for full pagination.

        Args:
            user_id: The user ID for storage and ownership.
            credentials: Google OAuth credentials.
            page_size: Number of contacts to fetch per page.

        Returns:
            SyncResult with counts, errors, and raw_items for extraction.
        """
        result = SyncResult()

        try:
            service = self._build_people_service(credentials)

            # Fetch contacts with required fields
            response = service.people().connections().list(
                resourceName='people/me',
                pageSize=page_size,
                personFields='names,emailAddresses,phoneNumbers,organizations,photos,birthdays,addresses,metadata',
            ).execute()

            connections = response.get('connections', [])
            result.total_contacts = len(connections)

            for google_contact in connections:
                try:
                    # Parse and store each contact
                    contact = self._parse_google_contact(google_contact, user_id)
                    _path, raw_item = await self._store_contact(contact, user_id)
                    result.synced_contacts += 1
                    result.raw_items.append(raw_item)
                except Exception as e:
                    result.failed_contacts += 1
                    resource_name = google_contact.get('resourceName', 'unknown')
                    error_msg = f"Failed to sync contact {resource_name}: {str(e)}"
                    result.errors.append(error_msg)
                    logger.warning(error_msg)

            logger.info(
                "Contacts sync completed",
                user_id=str(user_id),
                total=result.total_contacts,
                synced=result.synced_contacts,
                failed=result.failed_contacts,
            )

        except Exception as e:
            error_msg = f"Contacts sync failed: {str(e)}"
            result.errors.append(error_msg)
            logger.error(error_msg, user_id=str(user_id))

        return result

    async def sync_all(
        self,
        user_id: UUID,
        credentials: Credentials,
        page_size: int = 100,
    ) -> SyncResult:
        """Sync all contacts with pagination.

        Paginates through all contacts and stores each one.

        Args:
            user_id: The user ID for storage and ownership.
            credentials: Google OAuth credentials.
            page_size: Number of contacts to fetch per page.

        Returns:
            SyncResult with aggregate counts, errors, and raw_items for extraction.
        """
        result = SyncResult()
        next_page_token = None

        try:
            service = self._build_people_service(credentials)

            while True:
                # Build request with pagination
                request_kwargs = {
                    'resourceName': 'people/me',
                    'pageSize': page_size,
                    'personFields': 'names,emailAddresses,phoneNumbers,organizations,photos,birthdays,addresses,metadata',
                }
                if next_page_token:
                    request_kwargs['pageToken'] = next_page_token

                response = service.people().connections().list(**request_kwargs).execute()

                connections = response.get('connections', [])
                result.total_contacts += len(connections)

                for google_contact in connections:
                    try:
                        contact = self._parse_google_contact(google_contact, user_id)
                        _path, raw_item = await self._store_contact(contact, user_id)
                        result.synced_contacts += 1
                        result.raw_items.append(raw_item)
                    except Exception as e:
                        result.failed_contacts += 1
                        resource_name = google_contact.get('resourceName', 'unknown')
                        error_msg = f"Failed to sync contact {resource_name}: {str(e)}"
                        result.errors.append(error_msg)
                        logger.warning(error_msg)

                # Check for next page
                next_page_token = response.get('nextPageToken')
                if not next_page_token:
                    break

                logger.debug(
                    "Fetching next page of contacts",
                    user_id=str(user_id),
                    synced_so_far=result.synced_contacts,
                )

            logger.info(
                "Full contacts sync completed",
                user_id=str(user_id),
                total=result.total_contacts,
                synced=result.synced_contacts,
                failed=result.failed_contacts,
            )

        except Exception as e:
            error_msg = f"Contacts sync failed: {str(e)}"
            result.errors.append(error_msg)
            logger.error(error_msg, user_id=str(user_id))

        return result


def get_contacts_sync_service(
    storage_service: Optional[StorageService] = None,
) -> ContactsSyncService:
    """Factory function to create ContactsSyncService.

    Args:
        storage_service: Optional storage service override.

    Returns:
        Configured ContactsSyncService instance.
    """
    return ContactsSyncService(storage_service=storage_service)
