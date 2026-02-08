"""Common response schemas used across API endpoints."""

from typing import Any, Dict, Generic, List, Optional, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

# Generic type variable for paginated responses
T = TypeVar("T")


def to_camel(string: str) -> str:
    """Convert snake_case to camelCase."""
    components = string.split("_")
    return components[0] + "".join(x.title() for x in components[1:])


class CamelCaseModel(BaseModel):
    """Base model that converts snake_case to camelCase for JSON serialization."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        serialize_by_alias=True,
    )


class ErrorResponse(BaseModel):
    """Standardized error response format."""

    error: str = Field(..., description="Error type or code")
    message: str = Field(..., description="Human-readable error message")
    details: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Additional error details or context",
    )


class SuccessResponse(BaseModel):
    """Standardized success response for simple operations."""

    success: bool = Field(default=True, description="Operation success status")
    message: str = Field(..., description="Human-readable success message")
    data: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional additional data",
    )


class DeleteResponse(BaseModel):
    """Standardized response for DELETE operations."""

    success: bool = Field(default=True, description="Deletion success status")
    message: str = Field(..., description="Human-readable confirmation message")
    deleted_id: Optional[UUID] = Field(
        default=None,
        description="ID of the deleted resource",
    )


class PaginationMetadata(CamelCaseModel):
    """Metadata for paginated responses."""

    total: int = Field(..., description="Total number of items")
    page: int = Field(..., description="Current page number (1-indexed)")
    page_size: int = Field(..., description="Number of items per page")
    total_pages: int = Field(..., description="Total number of pages")
    has_more: bool = Field(..., description="Whether there are more pages")

    @classmethod
    def from_pagination(
        cls, total: int, page: int, page_size: int
    ) -> "PaginationMetadata":
        """Create PaginationMetadata from total count and page parameters."""
        total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0
        has_more = page < total_pages
        return cls(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            has_more=has_more,
        )


class PaginatedResponse(CamelCaseModel, Generic[T]):
    """
    Standard paginated response format.

    All list endpoints should return this format for consistency:
    {
        "items": [...],
        "pagination": {
            "page": 1,
            "pageSize": 20,
            "total": 100,
            "totalPages": 5,
            "hasMore": true
        }
    }
    """

    items: List[T] = Field(..., description="List of items for the current page")
    pagination: PaginationMetadata = Field(..., description="Pagination metadata")
