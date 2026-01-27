"""Tests for the query cache service.

Tests cover:
- Cache hit/miss behavior
- TTL expiration
- Entity-based invalidation
- Negative result exclusion
- User isolation
"""

import pytest
import time
from unittest.mock import patch

from backend.services.query_cache import (
    QueryCacheService,
    CacheEntry,
    DEFAULT_CACHE_TTL,
    get_query_cache,
    invalidate_cache_for_entity,
)


# ==============================================================================
# CacheEntry Tests
# ==============================================================================


class TestCacheEntry:
    """Tests for CacheEntry dataclass."""

    def test_entry_not_expired_when_fresh(self):
        """Test that fresh entries are not expired."""
        entry = CacheEntry(
            data=[{"name": "Sarah"}],
            created_at=time.time(),
            ttl=300,
            intent_type="who_is",
            entities=["sarah"],
        )
        assert entry.is_expired is False

    def test_entry_expired_after_ttl(self):
        """Test that entries are expired after TTL."""
        entry = CacheEntry(
            data=[{"name": "Sarah"}],
            created_at=time.time() - 400,  # 400 seconds ago
            ttl=300,  # 5 minute TTL
            intent_type="who_is",
            entities=["sarah"],
        )
        assert entry.is_expired is True

    def test_entry_not_expired_at_ttl_boundary(self):
        """Test that entries are not expired exactly at TTL."""
        entry = CacheEntry(
            data=[{"name": "Sarah"}],
            created_at=time.time() - 299,  # 299 seconds ago
            ttl=300,  # 5 minute TTL
            intent_type="who_is",
            entities=["sarah"],
        )
        assert entry.is_expired is False


# ==============================================================================
# QueryCacheService Basic Tests
# ==============================================================================


class TestQueryCacheServiceBasic:
    """Basic tests for QueryCacheService."""

    @pytest.fixture
    def cache(self):
        """Create a fresh cache instance for each test."""
        return QueryCacheService(ttl=300)

    def test_cache_miss_returns_none(self, cache):
        """Test that cache miss returns None."""
        result = cache.get("user-123", "who_is", ["Sarah"])
        assert result is None

    def test_cache_hit_returns_data(self, cache):
        """Test that cache hit returns stored data."""
        data = [{"name": "Sarah", "type": "entity"}]
        cache.set("user-123", "who_is", ["Sarah"], data)

        result = cache.get("user-123", "who_is", ["Sarah"])
        assert result == data

    def test_cache_set_returns_true(self, cache):
        """Test that cache set returns True for valid data."""
        data = [{"name": "Sarah"}]
        result = cache.set("user-123", "who_is", ["Sarah"], data)
        assert result is True

    def test_cache_size_increases_after_set(self, cache):
        """Test that cache size increases after set."""
        assert cache.size == 0
        cache.set("user-123", "who_is", ["Sarah"], [{"name": "Sarah"}])
        assert cache.size == 1

    def test_cache_ttl_property(self, cache):
        """Test that TTL property returns configured value."""
        assert cache.ttl == 300


# ==============================================================================
# Negative Result Exclusion Tests
# ==============================================================================


class TestNegativeResultExclusion:
    """Tests for negative result (empty list) caching behavior."""

    @pytest.fixture
    def cache(self):
        """Create a fresh cache instance."""
        return QueryCacheService(ttl=300)

    def test_empty_list_not_cached(self, cache):
        """Test that empty results are NOT cached."""
        result = cache.set("user-123", "who_is", ["Unknown"], [])
        assert result is False
        assert cache.size == 0

    def test_empty_list_cache_miss(self, cache):
        """Test that empty result set doesn't create cache entry."""
        cache.set("user-123", "who_is", ["Unknown"], [])
        result = cache.get("user-123", "who_is", ["Unknown"])
        assert result is None


# ==============================================================================
# TTL Expiration Tests
# ==============================================================================


class TestTTLExpiration:
    """Tests for TTL-based cache expiration."""

    def test_expired_entry_returns_none(self):
        """Test that expired entries return None and are removed."""
        cache = QueryCacheService(ttl=1)  # 1 second TTL
        data = [{"name": "Sarah"}]
        cache.set("user-123", "who_is", ["Sarah"], data)

        # Verify data is cached
        assert cache.get("user-123", "who_is", ["Sarah"]) == data

        # Wait for TTL to expire
        time.sleep(1.1)

        # Verify data is no longer returned
        result = cache.get("user-123", "who_is", ["Sarah"])
        assert result is None

    def test_cleanup_expired_removes_entries(self):
        """Test that cleanup_expired removes expired entries."""
        cache = QueryCacheService(ttl=1)  # 1 second TTL
        cache.set("user-123", "who_is", ["Sarah"], [{"name": "Sarah"}])
        cache.set("user-123", "who_is", ["John"], [{"name": "John"}])

        assert cache.size == 2

        # Wait for TTL to expire
        time.sleep(1.1)

        # Cleanup should remove both entries
        removed = cache.cleanup_expired()
        assert removed == 2
        assert cache.size == 0


# ==============================================================================
# Entity-Based Invalidation Tests
# ==============================================================================


class TestEntityInvalidation:
    """Tests for entity-based cache invalidation."""

    @pytest.fixture
    def cache(self):
        """Create a fresh cache instance."""
        return QueryCacheService(ttl=300)

    def test_invalidate_removes_matching_entries(self, cache):
        """Test that invalidation removes entries for the entity."""
        cache.set("user-123", "who_is", ["Sarah"], [{"name": "Sarah"}])
        cache.set("user-123", "how_do_i_know", ["Sarah"], [{"rel": "friend"}])

        assert cache.size == 2

        # Invalidate for Sarah
        removed = cache.invalidate_for_entity("user-123", "Sarah")
        assert removed == 2
        assert cache.size == 0

    def test_invalidate_preserves_unrelated_entries(self, cache):
        """Test that invalidation preserves entries for other entities."""
        cache.set("user-123", "who_is", ["Sarah"], [{"name": "Sarah"}])
        cache.set("user-123", "who_is", ["John"], [{"name": "John"}])

        # Invalidate for Sarah only
        cache.invalidate_for_entity("user-123", "Sarah")

        # John's entry should still exist
        assert cache.get("user-123", "who_is", ["John"]) is not None
        assert cache.size == 1

    def test_invalidate_case_insensitive(self, cache):
        """Test that invalidation is case-insensitive."""
        cache.set("user-123", "who_is", ["Sarah"], [{"name": "Sarah"}])

        # Invalidate with different case
        removed = cache.invalidate_for_entity("user-123", "SARAH")
        assert removed == 1

    def test_invalidate_for_user_removes_all_user_entries(self, cache):
        """Test that user invalidation removes all entries for that user."""
        cache.set("user-123", "who_is", ["Sarah"], [{"name": "Sarah"}])
        cache.set("user-123", "who_is", ["John"], [{"name": "John"}])
        cache.set("user-456", "who_is", ["Alice"], [{"name": "Alice"}])

        # Invalidate for user-123
        removed = cache.invalidate_for_user("user-123")
        assert removed == 2
        assert cache.size == 1

        # Alice's entry should still exist
        assert cache.get("user-456", "who_is", ["Alice"]) is not None


# ==============================================================================
# User Isolation Tests
# ==============================================================================


class TestUserIsolation:
    """Tests for user-scoped cache isolation."""

    @pytest.fixture
    def cache(self):
        """Create a fresh cache instance."""
        return QueryCacheService(ttl=300)

    def test_different_users_have_separate_cache(self, cache):
        """Test that different users have isolated cache entries."""
        cache.set("user-123", "who_is", ["Sarah"], [{"name": "Sarah", "user": "123"}])
        cache.set("user-456", "who_is", ["Sarah"], [{"name": "Sarah", "user": "456"}])

        result_123 = cache.get("user-123", "who_is", ["Sarah"])
        result_456 = cache.get("user-456", "who_is", ["Sarah"])

        assert result_123[0]["user"] == "123"
        assert result_456[0]["user"] == "456"

    def test_invalidation_scoped_to_user(self, cache):
        """Test that invalidation only affects the specified user."""
        cache.set("user-123", "who_is", ["Sarah"], [{"name": "Sarah", "user": "123"}])
        cache.set("user-456", "who_is", ["Sarah"], [{"name": "Sarah", "user": "456"}])

        # Invalidate only for user-123
        cache.invalidate_for_entity("user-123", "Sarah")

        # user-123 should be gone
        assert cache.get("user-123", "who_is", ["Sarah"]) is None
        # user-456 should still exist
        assert cache.get("user-456", "who_is", ["Sarah"]) is not None


# ==============================================================================
# Cache Key Generation Tests
# ==============================================================================


class TestCacheKeyGeneration:
    """Tests for cache key generation."""

    @pytest.fixture
    def cache(self):
        """Create a fresh cache instance."""
        return QueryCacheService(ttl=300)

    def test_entity_order_independent(self, cache):
        """Test that entity order doesn't affect cache key."""
        data = [{"result": "multi-entity"}]
        cache.set("user-123", "relationship", ["Sarah", "John"], data)

        # Should find with reversed order
        result = cache.get("user-123", "relationship", ["John", "Sarah"])
        assert result == data

    def test_different_intent_types_separate_keys(self, cache):
        """Test that different intent types have separate cache entries."""
        cache.set("user-123", "who_is", ["Sarah"], [{"type": "who_is"}])
        cache.set("user-123", "how_do_i_know", ["Sarah"], [{"type": "how_do_i_know"}])

        result_who_is = cache.get("user-123", "who_is", ["Sarah"])
        result_how = cache.get("user-123", "how_do_i_know", ["Sarah"])

        assert result_who_is[0]["type"] == "who_is"
        assert result_how[0]["type"] == "how_do_i_know"


# ==============================================================================
# Clear Cache Tests
# ==============================================================================


class TestClearCache:
    """Tests for cache clearing."""

    @pytest.fixture
    def cache(self):
        """Create a fresh cache instance."""
        return QueryCacheService(ttl=300)

    def test_clear_removes_all_entries(self, cache):
        """Test that clear removes all entries."""
        cache.set("user-123", "who_is", ["Sarah"], [{"name": "Sarah"}])
        cache.set("user-123", "who_is", ["John"], [{"name": "John"}])
        cache.set("user-456", "who_is", ["Alice"], [{"name": "Alice"}])

        removed = cache.clear()
        assert removed == 3
        assert cache.size == 0


# ==============================================================================
# Global Cache Instance Tests
# ==============================================================================


class TestGlobalCacheInstance:
    """Tests for global cache instance and helper functions."""

    def test_get_query_cache_returns_instance(self):
        """Test that get_query_cache returns a cache instance."""
        cache = get_query_cache()
        assert isinstance(cache, QueryCacheService)

    def test_get_query_cache_returns_same_instance(self):
        """Test that get_query_cache returns the same global instance."""
        cache1 = get_query_cache()
        cache2 = get_query_cache()
        assert cache1 is cache2

    def test_invalidate_cache_for_entity_helper(self):
        """Test the invalidate_cache_for_entity convenience function."""
        # Reset global cache for this test
        cache = get_query_cache()
        cache.clear()

        # Set some data
        cache.set("user-123", "who_is", ["Sarah"], [{"name": "Sarah"}])

        # Use the helper function
        removed = invalidate_cache_for_entity("user-123", "Sarah")
        assert removed == 1


# ==============================================================================
# Edge Cases Tests
# ==============================================================================


class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""

    @pytest.fixture
    def cache(self):
        """Create a fresh cache instance."""
        return QueryCacheService(ttl=300)

    def test_empty_entities_list(self, cache):
        """Test caching with empty entities list."""
        cache.set("user-123", "general", [], [{"type": "general"}])
        result = cache.get("user-123", "general", [])
        assert result is not None

    def test_special_characters_in_entity_name(self, cache):
        """Test caching with special characters in entity names."""
        cache.set("user-123", "who_is", ["O'Brien"], [{"name": "O'Brien"}])
        result = cache.get("user-123", "who_is", ["O'Brien"])
        assert result is not None

    def test_unicode_in_entity_name(self, cache):
        """Test caching with unicode characters in entity names."""
        cache.set("user-123", "who_is", ["José García"], [{"name": "José García"}])
        result = cache.get("user-123", "who_is", ["José García"])
        assert result is not None

    def test_very_long_entity_name(self, cache):
        """Test caching with very long entity names."""
        long_name = "A" * 1000
        cache.set("user-123", "who_is", [long_name], [{"name": long_name}])
        result = cache.get("user-123", "who_is", [long_name])
        assert result is not None

    def test_invalidate_nonexistent_entity(self, cache):
        """Test invalidating an entity that doesn't exist in cache."""
        cache.set("user-123", "who_is", ["Sarah"], [{"name": "Sarah"}])
        removed = cache.invalidate_for_entity("user-123", "NonExistent")
        assert removed == 0
        assert cache.size == 1  # Sarah still there

    def test_invalidate_nonexistent_user(self, cache):
        """Test invalidating a user that doesn't exist in cache."""
        cache.set("user-123", "who_is", ["Sarah"], [{"name": "Sarah"}])
        removed = cache.invalidate_for_user("user-nonexistent")
        assert removed == 0
        assert cache.size == 1  # user-123's entry still there
