"""Raw item construction helpers for extraction processing.

This module provides factory functions for building raw_item dictionaries
that are passed to extractors after sync operations. Each source type
has its own builder function to ensure consistent structure.
"""

from typing import Any


def build_email_raw_item(
    *,
    message_id: str,
    snippet: str,
    subject: str | None,
    from_address: str | None,
    to_address: str | None,
    date: str | None,
    body: str | None,
) -> dict[str, Any]:
    """Build a raw_item dictionary for email messages.

    Args:
        message_id: The unique message identifier.
        snippet: Short text preview of the email.
        subject: Email subject line.
        from_address: Sender email address.
        to_address: Recipient email address.
        date: Email date header.
        body: Full email body text.

    Returns:
        Dictionary with extraction-ready fields for email processing.
    """
    return {
        "id": message_id,
        "snippet": snippet,
        "subject": subject,
        "from": from_address,
        "to": to_address,
        "date": date,
        "body": body,
        "source_type": "google_gmail",
        "source_integration": "gmail",
    }


def build_calendar_raw_item(
    *,
    event_id: str,
    summary: str | None,
    description: str | None,
    attendees: list[dict[str, Any]],
    start: dict[str, Any] | None,
    end: dict[str, Any] | None,
    location: str | None,
) -> dict[str, Any]:
    """Build a raw_item dictionary for calendar events.

    Args:
        event_id: The unique event identifier.
        summary: Event title/summary.
        description: Event description.
        attendees: List of attendee objects with email, displayName, responseStatus.
        start: Start time data from Google Calendar.
        end: End time data from Google Calendar.
        location: Event location string.

    Returns:
        Dictionary with extraction-ready fields for calendar processing.
    """
    return {
        "id": event_id,
        "summary": summary,
        "description": description,
        "attendees": attendees,
        "start": start,
        "end": end,
        "location": location,
        "source_type": "google_calendar",
        "source_integration": "calendar",
    }


def build_contact_raw_item(
    *,
    contact_id: str,
    display_name: str | None,
    email_addresses: list[dict[str, Any]],
    phone_numbers: list[dict[str, Any]],
    organizations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build a raw_item dictionary for contacts.

    Args:
        contact_id: The unique contact identifier.
        display_name: Contact display name.
        email_addresses: List of email address objects.
        phone_numbers: List of phone number objects.
        organizations: List of organization objects.

    Returns:
        Dictionary with extraction-ready fields for contact processing.
    """
    return {
        "id": contact_id,
        "display_name": display_name,
        "email_addresses": email_addresses,
        "phone_numbers": phone_numbers,
        "organizations": organizations,
        "source_type": "google_contacts",
        "source_integration": "contacts",
    }
