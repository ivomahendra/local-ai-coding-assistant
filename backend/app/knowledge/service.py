"""Read-only catalog query operations."""

from backend.app.knowledge.registry import get_categories, get_sources
from backend.app.knowledge.schemas import CatalogCategory, KnowledgeSource


def list_categories() -> list[CatalogCategory]:
    return list(get_categories())


def list_sources(*, category: str | None = None, enabled_only: bool = True) -> list[KnowledgeSource]:
    sources = get_sources()
    return [
        source
        for source in sources
        if (not enabled_only or source.enabled)
        and (category is None or category in source.categories)
    ]


def get_source(source_id: str) -> KnowledgeSource | None:
    return next((source for source in get_sources() if source.id == source_id), None)
