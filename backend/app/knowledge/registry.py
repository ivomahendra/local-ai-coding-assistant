"""Load and validate the checked-in knowledge catalog and source registry."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from backend.app.knowledge.schemas import CatalogCategory, KnowledgeSource

_DATA_DIR = Path(__file__).resolve().parent


def _read_json(filename: str) -> dict[str, Any]:
    path = _DATA_DIR / filename
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Unable to load knowledge registry: {filename}") from exc


@lru_cache(maxsize=1)
def get_categories() -> tuple[CatalogCategory, ...]:
    payload = _read_json("catalog.json")
    categories = tuple(CatalogCategory.model_validate(item) for item in payload["categories"])
    ids = [item.id for item in categories]
    if len(ids) != len(set(ids)):
        raise RuntimeError("Duplicate category IDs in knowledge catalog")
    return categories


@lru_cache(maxsize=1)
def get_sources() -> tuple[KnowledgeSource, ...]:
    payload = _read_json("sources.json")
    sources = tuple(KnowledgeSource.model_validate(item) for item in payload["sources"])
    ids = [item.id for item in sources]
    if len(ids) != len(set(ids)):
        raise RuntimeError("Duplicate source IDs in knowledge registry")
    category_ids = {item.id for item in get_categories()}
    for source in sources:
        unknown = set(source.categories) - category_ids
        if unknown:
            raise RuntimeError(f"Source {source.id} references unknown categories: {sorted(unknown)}")
    return sources
