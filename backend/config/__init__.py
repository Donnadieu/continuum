"""Backend configuration module.

Provides application settings and configuration loading utilities.
"""

import structlog
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

# Re-export Settings and get_settings for backward compatibility
from backend.config.settings import Settings, get_settings

logger = structlog.get_logger(__name__)

# Path to the extraction registry YAML file
EXTRACTION_REGISTRY_PATH = Path(__file__).parent / "extraction_registry.yaml"


@lru_cache(maxsize=1)
def load_extraction_registry() -> dict[str, Any]:
    """Load the extraction registry configuration.

    Returns a mapping of source types to their extractor configurations.
    The registry is cached after first load for performance.

    Returns:
        Dictionary mapping source types to extractor configurations.
        Each source type maps to a dict with 'extractors' key containing
        a list of extractor class names.

    Raises:
        FileNotFoundError: If the registry file doesn't exist.
        yaml.YAMLError: If the YAML is malformed.

    Example:
        >>> registry = load_extraction_registry()
        >>> registry["google_gmail"]["extractors"]
        ['PersonExtractor', 'RelationshipExtractor', 'FactExtractor']
    """
    if not EXTRACTION_REGISTRY_PATH.exists():
        raise FileNotFoundError(
            f"Extraction registry not found at {EXTRACTION_REGISTRY_PATH}"
        )

    with open(EXTRACTION_REGISTRY_PATH, encoding="utf-8") as f:
        registry: dict[str, Any] = yaml.safe_load(f) or {}

    if not registry:
        logger.warning("Extraction registry is empty")
        return {}

    logger.debug("Loaded extraction registry", source_types=len(registry))
    return registry


def get_extractors_for_source(source_type: str) -> list[str]:
    """Get the list of extractor class names for a source type.

    Args:
        source_type: The type of data source (e.g., 'google_gmail').

    Returns:
        List of extractor class names to run for this source type.
        Returns empty list if source type not found in registry.

    Example:
        >>> get_extractors_for_source("google_gmail")
        ['PersonExtractor', 'RelationshipExtractor', 'FactExtractor']
        >>> get_extractors_for_source("unknown_source")
        []
    """
    registry = load_extraction_registry()
    source_config = registry.get(source_type, {})

    if not source_config:
        logger.warning("No extractors configured for source type", source_type=source_type)
        return []

    extractors: list[str] = source_config.get("extractors", [])
    return extractors


def clear_extraction_registry_cache() -> None:
    """Clear the cached extraction registry.

    Useful for testing or when the registry file has been modified.
    """
    load_extraction_registry.cache_clear()


__all__ = [
    # Settings (from settings.py)
    "Settings",
    "get_settings",
    # Extraction registry
    "load_extraction_registry",
    "get_extractors_for_source",
    "clear_extraction_registry_cache",
    "EXTRACTION_REGISTRY_PATH",
]
