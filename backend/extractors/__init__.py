"""Entity extraction agents for processing raw artifacts.

This module provides extractors that read raw JSON files from storage,
use LLM to extract structured entities, and write canonical records
back to storage with proper provenance tracking.

Available extractors:
- PersonExtractor: Extract Person entities from emails, contacts
- RelationshipExtractor: Extract relationships between user and people
- EventExtractor: Extract Episode records from calendar and email data
- FactExtractor: Extract semantic knowledge facts from content
"""

from backend.extractors.person import PersonExtractor
from backend.extractors.relationship import RelationshipExtractor
from backend.extractors.event import EventExtractor
from backend.extractors.fact import FactExtractor

__all__ = [
    "PersonExtractor",
    "RelationshipExtractor",
    "EventExtractor",
    "FactExtractor",
]
