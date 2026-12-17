"""Metadata filters shared by keyword, semantic, and hybrid retrieval."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.app.knowledge.registry import get_sources


@dataclass(frozen=True)
class KnowledgeFilters:
    """Exact-match filters for indexed document provenance and catalog metadata."""

    source_id: str | None = None
    source_domain: str | None = None
    source_type: str | None = None
    category: str | None = None
    technology: str | None = None
    language: str | None = None
    version: str | None = None
    license: str | None = None
    trust_level: str | None = None
    verification_status: str | None = None

    def has_catalog_constraints(self) -> bool:
        return any((self.source_type, self.category, self.technology, self.language))

    def resolve_source_ids(self) -> list[str] | None:
        """Resolve registry-backed filters to source IDs; None means no source restriction."""
        if not self.has_catalog_constraints() and self.source_id is None:
            return None

        matches = []
        for source in get_sources():
            if self.source_id and source.id.casefold() != self.source_id.casefold():
                continue
            if self.source_type and source.source_type.casefold() != self.source_type.casefold():
                continue
            if self.category and not any(
                item.casefold() == self.category.casefold() for item in source.categories
            ):
                continue
            if self.technology and not any(
                item.casefold() == self.technology.casefold() for item in source.technologies
            ):
                continue
            if self.language and source.language.casefold() != self.language.casefold():
                continue
            matches.append(source.id)
        return matches

    def sql_clause(self, *, alias: str = "d") -> tuple[str, list[Any]]:
        """Build parameterized SQL predicates for fields stored on the document row."""
        clauses: list[str] = []
        params: list[Any] = []
        source_ids = self.resolve_source_ids()
        if source_ids is not None:
            if not source_ids:
                return "0 = 1", []
            placeholders = ",".join("?" for _ in source_ids)
            clauses.append(f"{alias}.source_id IN ({placeholders})")
            params.extend(source_ids)

        for field in (
            "source_domain",
            "version",
            "license",
            "trust_level",
            "verification_status",
        ):
            value = getattr(self, field)
            if value is not None:
                clauses.append(f"lower({alias}.{field}) = lower(?)")
                params.append(value)

        return (" AND ".join(clauses) if clauses else "1 = 1"), params
