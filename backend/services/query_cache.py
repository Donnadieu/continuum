"""Query cache service for Neo4j query results.

Provides caching layer for Neo4j query results with:
- TTL-based expiration (default 5 minutes)
- User-scoped cache keys
- Entity-based invalidation
- No caching of negative results (empty results)
- Graceful degradation when Neo4j unavailable (serve from cache)

Cache keys are structured as: {user_id}:{intent_type}:{sorted_entities_hash}
"""

import hashlib
import structlog
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = structlog.get_logger(__name__)

# Default TTL of 5 minutes (300 seconds)
DEFAULT_CACHE_TTL = 300


@dataclass
class CacheEntry:
    """A single cache entry with TTL tracking."""

    data: List[Dict[str, Any]]
    created_at: float
    ttl: float
    intent_type: str
    entities: List[str] = field(default_factory=list)

    @property
    def is_expired(self) -> bool:
        """Check if this cache entry has expired."""
        return time.time() - self.created_at > self.ttl


class QueryCacheService:
    """In-memory cache for Neo4j query results.

    Provides:
    - TTL-based expiration
    - User-scoped cache isolation
    - Entity-based cache invalidation
    - Negative result exclusion (empty results not cached)

    Usage:
        cache = QueryCacheService(ttl=300)  # 5 minute TTL

        # Check cache
        cached = cache.get(user_id, "who_is", ["Sarah"])
        if cached is not None:
            return cached

        # Execute query and store result
        result = await neo4j_query(...)
        cache.set(user_id, "who_is", ["Sarah"], result)
    """

    def __init__(self, ttl: float = DEFAULT_CACHE_TTL):
        """Initialize the cache service.

        Args:
            ttl: Time-to-live in seconds for cache entries (default 5 minutes)
        """
        self._cache: Dict[str, CacheEntry] = {}
        self._ttl = ttl
        # Track which cache keys are associated with each entity for invalidation
        self._entity_keys: Dict[str, set[str]] = {}  # entity_lower -> set of cache keys

    def _make_key(self, user_id: str, intent_type: str, entities: List[str]) -> str:
        """Generate a cache key from user_id, intent type, and entities.

        Args:
            user_id: User ID for data isolation
            intent_type: Query intent type (who_is, how_do_i_know, etc.)
            entities: List of entities mentioned in the query

        Returns:
            A unique cache key string
        """
        # Sort entities for consistent key generation
        sorted_entities = sorted([e.lower() for e in entities])
        entities_str = ",".join(sorted_entities)
        # Hash the entities to keep keys manageable
        entities_hash = hashlib.md5(entities_str.encode()).hexdigest()[:12]
        return f"{user_id}:{intent_type}:{entities_hash}"

    def get(
        self,
        user_id: str,
        intent_type: str,
        entities: List[str],
    ) -> Optional[List[Dict[str, Any]]]:
        """Get cached query results if available and not expired.

        Args:
            user_id: User ID for data isolation
            intent_type: Query intent type
            entities: List of entities mentioned in the query

        Returns:
            Cached results if found and not expired, None otherwise
        """
        key = self._make_key(user_id, intent_type, entities)
        entry = self._cache.get(key)

        if entry is None:
            logger.debug(
                "cache_miss",
                user_id=user_id,
                intent_type=intent_type,
                entities=entities,
            )
            return None

        if entry.is_expired:
            logger.debug(
                "cache_expired",
                user_id=user_id,
                intent_type=intent_type,
                entities=entities,
            )
            # Clean up expired entry
            self._remove_key(key, entry.entities)
            return None

        logger.info(
            "cache_hit",
            user_id=user_id,
            intent_type=intent_type,
            entities=entities,
            age_seconds=round(time.time() - entry.created_at, 1),
        )
        return entry.data

    def set(
        self,
        user_id: str,
        intent_type: str,
        entities: List[str],
        data: List[Dict[str, Any]],
    ) -> bool:
        """Store query results in cache.

        Negative results (empty lists) are NOT cached per acceptance criteria.

        Args:
            user_id: User ID for data isolation
            intent_type: Query intent type
            entities: List of entities mentioned in the query
            data: Query results to cache

        Returns:
            True if data was cached, False if skipped (empty result)
        """
        # Don't cache negative results (no data found)
        if not data:
            logger.debug(
                "cache_skip_empty",
                user_id=user_id,
                intent_type=intent_type,
                entities=entities,
            )
            return False

        key = self._make_key(user_id, intent_type, entities)
        entry = CacheEntry(
            data=data,
            created_at=time.time(),
            ttl=self._ttl,
            intent_type=intent_type,
            entities=[e.lower() for e in entities],
        )

        self._cache[key] = entry

        # Track entity -> key mapping for invalidation
        for entity in entry.entities:
            if entity not in self._entity_keys:
                self._entity_keys[entity] = set()
            self._entity_keys[entity].add(key)

        logger.debug(
            "cache_set",
            user_id=user_id,
            intent_type=intent_type,
            entities=entities,
            result_count=len(data),
        )
        return True

    def invalidate_for_entity(self, user_id: str, entity_name: str) -> int:
        """Invalidate all cache entries that reference a specific entity.

        Called when new memory is extracted for an entity to ensure
        subsequent queries return fresh data.

        Args:
            user_id: User ID for data isolation
            entity_name: Name of the entity whose cache entries should be invalidated

        Returns:
            Number of cache entries invalidated
        """
        entity_lower = entity_name.lower()
        keys_to_remove = self._entity_keys.get(entity_lower, set()).copy()

        # Filter to only keys for this user
        user_keys = [k for k in keys_to_remove if k.startswith(f"{user_id}:")]

        count = 0
        for key in user_keys:
            entry = self._cache.get(key)
            if entry:
                self._remove_key(key, entry.entities)
                count += 1

        if count > 0:
            logger.info(
                "cache_invalidated",
                user_id=user_id,
                entity=entity_name,
                entries_removed=count,
            )

        return count

    def invalidate_for_user(self, user_id: str) -> int:
        """Invalidate all cache entries for a user.

        Args:
            user_id: User ID whose cache entries should be invalidated

        Returns:
            Number of cache entries invalidated
        """
        keys_to_remove = [k for k in self._cache.keys() if k.startswith(f"{user_id}:")]

        count = 0
        for key in keys_to_remove:
            entry = self._cache.get(key)
            if entry:
                self._remove_key(key, entry.entities)
                count += 1

        if count > 0:
            logger.info(
                "cache_invalidated_for_user",
                user_id=user_id,
                entries_removed=count,
            )

        return count

    def _remove_key(self, key: str, entities: List[str]) -> None:
        """Remove a cache key and clean up entity mappings.

        Args:
            key: Cache key to remove
            entities: List of entities associated with the key
        """
        self._cache.pop(key, None)

        # Clean up entity -> key mappings
        for entity in entities:
            if entity in self._entity_keys:
                self._entity_keys[entity].discard(key)
                if not self._entity_keys[entity]:
                    del self._entity_keys[entity]

    def clear(self) -> int:
        """Clear all cache entries.

        Returns:
            Number of entries cleared
        """
        count = len(self._cache)
        self._cache.clear()
        self._entity_keys.clear()
        logger.info("cache_cleared", entries_removed=count)
        return count

    def cleanup_expired(self) -> int:
        """Remove all expired cache entries.

        Call this periodically to prevent memory growth.

        Returns:
            Number of expired entries removed
        """
        now = time.time()
        expired_keys = [
            key for key, entry in self._cache.items()
            if now - entry.created_at > entry.ttl
        ]

        count = 0
        for key in expired_keys:
            entry = self._cache.get(key)
            if entry:
                self._remove_key(key, entry.entities)
                count += 1

        if count > 0:
            logger.debug("cache_cleanup", expired_entries_removed=count)

        return count

    @property
    def size(self) -> int:
        """Get the current number of entries in the cache."""
        return len(self._cache)

    @property
    def ttl(self) -> float:
        """Get the configured TTL in seconds."""
        return self._ttl


# Global cache instance for the application
_query_cache: Optional[QueryCacheService] = None


def get_query_cache(ttl: float = DEFAULT_CACHE_TTL) -> QueryCacheService:
    """Get the global query cache instance.

    Args:
        ttl: TTL in seconds (only used on first call)

    Returns:
        The global QueryCacheService instance
    """
    global _query_cache
    if _query_cache is None:
        _query_cache = QueryCacheService(ttl=ttl)
    return _query_cache


def invalidate_cache_for_entity(user_id: str, entity_name: str) -> int:
    """Convenience function to invalidate cache for an entity.

    This is the main entry point for cache invalidation when
    new memory is extracted.

    Args:
        user_id: User ID for data isolation
        entity_name: Name of the entity that was updated

    Returns:
        Number of cache entries invalidated
    """
    return get_query_cache().invalidate_for_entity(user_id, entity_name)
