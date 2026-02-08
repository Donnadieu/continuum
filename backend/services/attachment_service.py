"""Attachment service for file upload handling in chat."""

import re
from uuid import UUID, uuid4

import structlog
from fastapi import UploadFile

from backend.config import get_settings
from supabase import create_client

logger = structlog.get_logger(__name__)

ALLOWED_TYPES = {
    "image/jpeg", "image/png", "image/gif", "image/webp",
    "application/pdf", "text/plain", "text/csv", "text/markdown",
}

# Magic byte signatures for binary file type validation.
# Text types are excluded — they have no reliable magic bytes.
MAGIC_BYTES: dict[str, list[bytes]] = {
    "image/jpeg": [b"\xff\xd8\xff"],
    "image/png": [b"\x89PNG\r\n\x1a\n"],
    "image/gif": [b"GIF8"],
    "image/webp": [b"RIFF"],
    "application/pdf": [b"%PDF"],
}

def _max_size_bytes() -> int:
    """Get max attachment size in bytes from config."""
    return get_settings().max_attachment_size_mb * 1024 * 1024

# Regex to strip anything that isn't alphanumeric, dash, underscore, or dot
_SAFE_FILENAME_RE = re.compile(r"[^\w.\-]", re.ASCII)


def _sanitize_filename(raw: str) -> str:
    """Sanitize a user-supplied filename to prevent path traversal."""
    # Take only the basename (strip any directory components)
    basename = raw.replace("\\", "/").split("/")[-1]
    # Replace unsafe characters
    safe = _SAFE_FILENAME_RE.sub("_", basename)
    # Ensure not empty
    return safe or "unnamed"


def _get_supabase_storage():
    """Get the Supabase storage bucket client for binary uploads."""
    settings = get_settings()
    client = create_client(settings.supabase_url, settings.supabase_service_role_key)
    return client.storage.from_(settings.storage_bucket)


def validate_magic_bytes(content: bytes, declared_mime: str) -> None:
    """Validate file content matches declared MIME type via magic bytes.

    Raises ValueError if magic bytes don't match. Skips validation for
    text types which have no reliable magic byte signatures.
    """
    signatures = MAGIC_BYTES.get(declared_mime)
    if signatures is None:
        return

    for sig in signatures:
        if content[: len(sig)] == sig:
            if declared_mime == "image/webp":
                if len(content) >= 12 and content[8:12] == b"WEBP":
                    return
                continue
            return

    raise ValueError(
        f"File content does not match declared type '{declared_mime}'. "
        "The file may be corrupted or mislabeled."
    )


def validate_attachment(file: UploadFile) -> None:
    """Validate file type and size before upload.

    Raises ValueError with descriptive message on validation failure.
    """
    if file.content_type not in ALLOWED_TYPES:
        raise ValueError(
            f"File type '{file.content_type}' not allowed. "
            f"Allowed types: {', '.join(sorted(ALLOWED_TYPES))}"
        )

    max_bytes = _max_size_bytes()
    if file.size and file.size > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise ValueError(f"File too large. Maximum size is {max_mb:.0f} MB.")


async def upload_attachment(
    user_id: UUID,
    file: UploadFile,
) -> dict:
    """Upload a file to storage and return metadata.

    Args:
        user_id: Owner user ID
        file: The uploaded file

    Returns:
        Dict with id, filename, mime_type, size_bytes, storage_path
    """
    validate_attachment(file)

    attachment_id = uuid4()
    filename = _sanitize_filename(file.filename or "unnamed")
    storage_path = f"users/{user_id}/attachments/{attachment_id}/{filename}"

    content = await file.read()

    # Post-read size check for chunked uploads where file.size is None
    max_bytes = _max_size_bytes()
    if len(content) > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise ValueError(f"File too large. Maximum size is {max_mb:.0f} MB.")

    # Validate magic bytes match declared MIME type
    validate_magic_bytes(content, file.content_type or "")

    mime_type = file.content_type or "application/octet-stream"

    # Upload binary content directly via Supabase Storage
    storage = _get_supabase_storage()
    storage.upload(
        storage_path,
        content,
        file_options={
            "content-type": mime_type,
            "upsert": "true",
        },
    )

    logger.info(
        "attachment_uploaded",
        attachment_id=str(attachment_id),
        filename=filename,
        size_bytes=len(content),
    )

    return {
        "id": attachment_id,
        "filename": filename,
        "mime_type": mime_type,
        "size_bytes": len(content),
        "storage_path": storage_path,
    }


async def extract_text_content(
    storage_path: str,
    mime_type: str,
) -> str:
    """Extract text content from an attachment for LLM context.

    Args:
        storage_path: Path in storage
        mime_type: MIME type of the file

    Returns:
        Extracted text content
    """
    try:
        # Download binary content directly via Supabase Storage
        storage = _get_supabase_storage()
        content: bytes = storage.download(storage_path)

        if mime_type in ("text/plain", "text/csv", "text/markdown"):
            return content.decode("utf-8", errors="replace")[:5000]

        if mime_type == "application/pdf":
            try:
                import io

                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(content))
                text = "\n".join(
                    page.extract_text() or ""
                    for page in reader.pages[:10]
                )
                return text[:5000]
            except ImportError:
                return "[PDF content - install pypdf for text extraction]"

        if mime_type.startswith("image/"):
            return f"[Image: {storage_path.split('/')[-1]}]"

        return "[Unsupported file type for text extraction]"

    except Exception as e:
        logger.warning("text_extraction_failed", path=storage_path, error=str(e))
        return "[Could not extract content from attachment]"
