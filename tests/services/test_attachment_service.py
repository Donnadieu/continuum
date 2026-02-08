"""Unit tests for attachment_service.py functions.

These are pure unit tests -- no database or HTTP client needed.
"""

from unittest.mock import MagicMock, patch

import pytest

from backend.services.attachment_service import (
    ALLOWED_TYPES,
    _sanitize_filename,
    validate_attachment,
    validate_magic_bytes,
)


class TestValidateAttachment:
    """Tests for the validate_attachment function."""

    def test_validate_attachment_allowed_type(self):
        """Test that an allowed MIME type passes validation."""
        mock_file = MagicMock()
        mock_file.content_type = "text/plain"
        mock_file.size = 100
        # Should not raise
        validate_attachment(mock_file)

    def test_validate_attachment_disallowed_type(self):
        """Test that a disallowed MIME type raises ValueError."""
        mock_file = MagicMock()
        mock_file.content_type = "application/x-msdownload"
        mock_file.size = 100
        with pytest.raises(ValueError, match="not allowed"):
            validate_attachment(mock_file)

    @patch("backend.services.attachment_service.get_settings")
    def test_validate_attachment_oversized(self, mock_settings):
        """Test that an oversized file raises ValueError."""
        settings_instance = MagicMock()
        settings_instance.max_attachment_size_mb = 1
        mock_settings.return_value = settings_instance

        mock_file = MagicMock()
        mock_file.content_type = "text/plain"
        mock_file.size = 2 * 1024 * 1024  # 2 MB exceeds 1 MB limit
        with pytest.raises(ValueError, match="too large"):
            validate_attachment(mock_file)

    @patch("backend.services.attachment_service.get_settings")
    def test_validate_attachment_exactly_at_limit(self, mock_settings):
        """Test that a file exactly at the limit passes validation."""
        settings_instance = MagicMock()
        settings_instance.max_attachment_size_mb = 1
        mock_settings.return_value = settings_instance

        mock_file = MagicMock()
        mock_file.content_type = "text/plain"
        mock_file.size = 1 * 1024 * 1024  # Exactly 1 MB
        # Should not raise
        validate_attachment(mock_file)

    def test_validate_attachment_size_none_skips_check(self):
        """Test that a file with size=None passes the size check.

        Chunked uploads may not provide size upfront.
        """
        mock_file = MagicMock()
        mock_file.content_type = "text/plain"
        mock_file.size = None
        # Should not raise (size check is skipped when size is falsy)
        validate_attachment(mock_file)

    def test_validate_attachment_all_allowed_types(self):
        """Test that all types in ALLOWED_TYPES pass validation."""
        for mime_type in ALLOWED_TYPES:
            mock_file = MagicMock()
            mock_file.content_type = mime_type
            mock_file.size = 100
            # Should not raise for any allowed type
            validate_attachment(mock_file)


class TestSanitizeFilename:
    """Tests for the _sanitize_filename function."""

    def test_sanitize_filename_simple(self):
        """Test that a normal filename passes through unchanged."""
        assert _sanitize_filename("photo.jpg") == "photo.jpg"

    def test_sanitize_filename_path_traversal(self):
        """Test that directory traversal components are stripped."""
        assert _sanitize_filename("../../etc/passwd") == "passwd"

    def test_sanitize_filename_unsafe_chars(self):
        """Test that unsafe characters are replaced with underscores."""
        result = _sanitize_filename("hello world (1).jpg")
        assert result == "hello_world__1_.jpg"

    def test_sanitize_filename_empty(self):
        """Test that an empty filename becomes 'unnamed'."""
        assert _sanitize_filename("") == "unnamed"

    def test_sanitize_filename_backslash_path(self):
        """Test that Windows-style paths are handled."""
        assert _sanitize_filename("C:\\Users\\test\\file.txt") == "file.txt"

    def test_sanitize_filename_mixed_path_separators(self):
        """Test that mixed path separators are handled."""
        assert _sanitize_filename("foo/bar\\baz/file.pdf") == "file.pdf"

    def test_sanitize_filename_dots_only(self):
        """Test that a filename of only dots is sanitized."""
        result = _sanitize_filename("...")
        assert result == "..."

    def test_sanitize_filename_preserves_dashes_and_underscores(self):
        """Test that dashes and underscores are preserved."""
        assert _sanitize_filename("my-file_name.txt") == "my-file_name.txt"


class TestValidateMagicBytes:
    """Tests for the validate_magic_bytes function."""

    def test_magic_bytes_valid_jpeg(self):
        """Test that valid JPEG magic bytes pass validation."""
        jpeg_content = b"\xff\xd8\xff\xe0" + b"\x00" * 100
        # Should not raise
        validate_magic_bytes(jpeg_content, "image/jpeg")

    def test_magic_bytes_valid_png(self):
        """Test that valid PNG magic bytes pass validation."""
        png_content = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        # Should not raise
        validate_magic_bytes(png_content, "image/png")

    def test_magic_bytes_valid_pdf(self):
        """Test that valid PDF magic bytes pass validation."""
        pdf_content = b"%PDF-1.4 some content"
        # Should not raise
        validate_magic_bytes(pdf_content, "application/pdf")

    def test_magic_bytes_valid_gif(self):
        """Test that valid GIF magic bytes pass validation."""
        gif_content = b"GIF89a" + b"\x00" * 100
        # Should not raise
        validate_magic_bytes(gif_content, "image/gif")

    def test_magic_bytes_spoofed_jpeg(self):
        """Test that non-JPEG content with JPEG MIME type raises ValueError."""
        fake_content = b"not a jpeg file at all"
        with pytest.raises(ValueError, match="does not match"):
            validate_magic_bytes(fake_content, "image/jpeg")

    def test_magic_bytes_spoofed_png(self):
        """Test that non-PNG content with PNG MIME type raises ValueError."""
        fake_content = b"definitely not a png"
        with pytest.raises(ValueError, match="does not match"):
            validate_magic_bytes(fake_content, "image/png")

    def test_magic_bytes_spoofed_pdf(self):
        """Test that non-PDF content with PDF MIME type raises ValueError."""
        fake_content = b"this is not a pdf"
        with pytest.raises(ValueError, match="does not match"):
            validate_magic_bytes(fake_content, "application/pdf")

    def test_magic_bytes_text_type_skipped(self):
        """Test that text types skip magic byte validation entirely."""
        arbitrary_content = b"\xff\xfe\xfd random bytes"
        # text/plain has no magic byte entry, so validation is skipped
        validate_magic_bytes(arbitrary_content, "text/plain")

    def test_magic_bytes_csv_type_skipped(self):
        """Test that CSV type skips magic byte validation."""
        csv_content = b"name,email\ntest,test@test.com"
        validate_magic_bytes(csv_content, "text/csv")

    def test_magic_bytes_unknown_type_skipped(self):
        """Test that an unknown MIME type skips magic byte validation."""
        content = b"anything"
        # Unknown types have no magic byte entry, so no error
        validate_magic_bytes(content, "application/octet-stream")
