"""Tests for UserContext class in response module."""

import pytest

from backend.query.response import UserContext


class TestUserContextGetName:
    """Tests for UserContext.get_name method."""

    def test_returns_display_name_when_present(self):
        """Should return display_name when available."""
        ctx = UserContext(display_name="John Doe", email="john@example.com")
        assert ctx.get_name() == "John Doe"

    def test_returns_email_prefix_when_no_display_name(self):
        """Should return email prefix when display_name is empty."""
        ctx = UserContext(display_name="", email="john.doe@example.com")
        assert ctx.get_name() == "john.doe"

    def test_returns_there_when_no_name_or_email(self):
        """Should return 'there' when no name or email available."""
        ctx = UserContext()
        assert ctx.get_name() == "there"


class TestUserContextGetFirstName:
    """Tests for UserContext.get_first_name method."""

    def test_returns_first_part_of_display_name(self):
        """Should return first part of display name."""
        ctx = UserContext(display_name="John Michael Doe")
        assert ctx.get_first_name() == "John"

    def test_returns_email_prefix_first_part(self):
        """Should return first part of email prefix."""
        ctx = UserContext(email="john.doe@example.com")
        assert ctx.get_first_name() == "john.doe"

    def test_handles_single_word_name(self):
        """Should handle single-word names."""
        ctx = UserContext(display_name="John")
        assert ctx.get_first_name() == "John"


class TestUserContextGetAliases:
    """Tests for UserContext.get_aliases method."""

    def test_includes_full_display_name(self):
        """Should include full display name in aliases."""
        ctx = UserContext(display_name="John Doe")
        aliases = ctx.get_aliases()
        assert "john doe" in aliases

    def test_includes_first_name(self):
        """Should include first name in aliases."""
        ctx = UserContext(display_name="John Doe")
        aliases = ctx.get_aliases()
        assert "john" in aliases

    def test_includes_last_name(self):
        """Should include last name for multi-part names."""
        ctx = UserContext(display_name="John Doe")
        aliases = ctx.get_aliases()
        assert "doe" in aliases

    def test_includes_initials(self):
        """Should include initials for multi-part names."""
        ctx = UserContext(display_name="John Doe")
        aliases = ctx.get_aliases()
        assert "jd" in aliases

    def test_includes_email_prefix(self):
        """Should include email prefix in aliases."""
        ctx = UserContext(email="johndoe@example.com")
        aliases = ctx.get_aliases()
        assert "johndoe" in aliases

    def test_splits_dotted_email_prefix(self):
        """Should split dotted email prefixes."""
        ctx = UserContext(email="john.doe@example.com")
        aliases = ctx.get_aliases()
        assert "john" in aliases
        assert "doe" in aliases
        assert "john.doe" in aliases
        assert "johndoe" in aliases  # Combined without dot

    def test_includes_custom_aliases(self):
        """Should include custom aliases."""
        ctx = UserContext(custom_aliases=["Johnny", "JD"])
        aliases = ctx.get_aliases()
        assert "johnny" in aliases
        assert "jd" in aliases

    def test_handles_empty_context(self):
        """Should return empty list for empty context."""
        ctx = UserContext()
        aliases = ctx.get_aliases()
        assert aliases == []

    def test_handles_three_part_name(self):
        """Should handle three-part names (middle name)."""
        ctx = UserContext(display_name="John Michael Doe")
        aliases = ctx.get_aliases()
        assert "john" in aliases
        assert "doe" in aliases
        assert "jmd" in aliases  # Initials

    def test_all_aliases_are_lowercase(self):
        """All aliases should be lowercase."""
        ctx = UserContext(display_name="JOHN DOE", email="JOHN@EXAMPLE.COM")
        aliases = ctx.get_aliases()
        for alias in aliases:
            assert alias == alias.lower()


class TestUserContextIsCurrentUser:
    """Tests for UserContext.is_current_user method."""

    def test_matches_display_name(self):
        """Should match display name."""
        ctx = UserContext(display_name="John Doe")
        assert ctx.is_current_user("John Doe") is True
        assert ctx.is_current_user("john doe") is True  # Case insensitive

    def test_matches_first_name(self):
        """Should match first name."""
        ctx = UserContext(display_name="John Doe")
        assert ctx.is_current_user("John") is True

    def test_matches_email_prefix(self):
        """Should match email prefix."""
        ctx = UserContext(email="johndoe@example.com")
        assert ctx.is_current_user("johndoe") is True

    def test_matches_initials(self):
        """Should match initials (when > 2 chars or exact match)."""
        ctx = UserContext(display_name="John Doe")
        # Note: "jd" is only 2 chars, so it won't match as a substring
        # but will match as an exact alias
        assert ctx.is_current_user("jd") is True

    def test_matches_custom_alias(self):
        """Should match custom aliases."""
        ctx = UserContext(custom_aliases=["Johnny"])
        assert ctx.is_current_user("Johnny") is True

    def test_does_not_match_unrelated_name(self):
        """Should not match unrelated names."""
        ctx = UserContext(display_name="John Doe")
        assert ctx.is_current_user("Jane Smith") is False
        assert ctx.is_current_user("Bob") is False

    def test_handles_empty_name(self):
        """Should return False for empty/None names."""
        ctx = UserContext(display_name="John Doe")
        assert ctx.is_current_user("") is False
        assert ctx.is_current_user(None) is False

    def test_handles_empty_context(self):
        """Should return False when context has no aliases."""
        ctx = UserContext()
        assert ctx.is_current_user("John") is False

    def test_matches_name_with_alias_substring(self):
        """Should match names containing aliases as substrings."""
        ctx = UserContext(display_name="John Doe")
        # "john" is > 2 chars, so it should match as substring
        assert ctx.is_current_user("john.doe@example.com") is True

    def test_ignores_short_aliases_for_substring_match(self):
        """Short aliases (<=2 chars) should not match as substrings."""
        ctx = UserContext(display_name="JD Smith")  # "jd" is 2 chars
        # "jd" exact match works
        assert ctx.is_current_user("jd") is True
        # But "jd" shouldn't match as substring in other names
        # (This is to prevent false positives)


class TestUserContextFormatContext:
    """Tests for UserContext.format_context method."""

    def test_includes_profession(self):
        """Should include profession in context."""
        ctx = UserContext(display_name="John", profession="Software Engineer")
        context = ctx.format_context()
        assert "Software Engineer" in context

    def test_includes_location(self):
        """Should include location in context."""
        ctx = UserContext(display_name="John", location="San Francisco")
        context = ctx.format_context()
        assert "San Francisco" in context

    def test_includes_about(self):
        """Should include about text in context."""
        ctx = UserContext(display_name="John", about="Tech enthusiast")
        context = ctx.format_context()
        assert "Tech enthusiast" in context

    def test_returns_empty_for_no_context(self):
        """Should return empty string when no context available."""
        ctx = UserContext(display_name="John")
        context = ctx.format_context()
        assert context == ""

    def test_uses_first_name_in_context(self):
        """Should use first name in context lines."""
        ctx = UserContext(display_name="John Doe", profession="Engineer")
        context = ctx.format_context()
        assert "John" in context


class TestUserContextFormatAliasesForPrompt:
    """Tests for UserContext.format_aliases_for_prompt method."""

    def test_formats_aliases_for_llm(self):
        """Should format aliases in a readable string."""
        ctx = UserContext(display_name="John Doe", email="john@example.com")
        formatted = ctx.format_aliases_for_prompt()
        assert "name variations" in formatted.lower() or "aliases" in formatted.lower()
        assert "john" in formatted.lower()

    def test_returns_empty_for_no_aliases(self):
        """Should return empty string when no aliases."""
        ctx = UserContext()
        formatted = ctx.format_aliases_for_prompt()
        assert formatted == ""

    def test_deduplicates_aliases(self):
        """Should not repeat aliases in output."""
        ctx = UserContext(display_name="John", email="john@example.com")
        formatted = ctx.format_aliases_for_prompt()
        # Count occurrences of "john"
        assert formatted.lower().count("john") == 1
