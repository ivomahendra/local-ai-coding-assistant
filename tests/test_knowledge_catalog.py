"""Tests for the initial programming knowledge catalog API."""

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.knowledge.registry import get_categories, get_sources

client = TestClient(app)


def test_catalog_categories_are_available() -> None:
    response = client.get("/knowledge/categories")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] >= 10
    assert "programming_fundamentals" in {item["id"] for item in payload["categories"]}


def test_source_registry_is_valid_and_references_known_categories() -> None:
    categories = {item.id for item in get_categories()}
    sources = get_sources()

    assert len(sources) >= 10
    assert all(set(source.categories).issubset(categories) for source in sources)


def test_sources_can_be_filtered_by_category() -> None:
    response = client.get("/knowledge/sources", params={"category": "frontend_knowledge"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] > 0
    assert all("frontend_knowledge" in item["categories"] for item in payload["sources"])


def test_unknown_source_returns_404() -> None:
    response = client.get("/knowledge/sources/not-a-real-source")

    assert response.status_code == 404
