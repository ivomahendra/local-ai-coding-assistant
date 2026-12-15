"""FastAPI application entry point."""

from fastapi import FastAPI, HTTPException, Query

from backend.app.config import get_settings
from backend.app.knowledge.schemas import KnowledgeCatalogResponse, KnowledgeSourcesResponse
from backend.app.knowledge.service import get_source, list_categories, list_sources

settings = get_settings()
app = FastAPI(
    title="Local AI Coding Assistant API",
    version="0.2.0",
    description="Local-first API for the VS Code coding assistant.",
)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    """Return process health without probing external services."""

    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.app_env,
    }


@app.get("/knowledge/categories", response_model=KnowledgeCatalogResponse, tags=["knowledge"])
async def knowledge_categories() -> KnowledgeCatalogResponse:
    """List the supported knowledge categories and their acquisition priorities."""

    categories = list_categories()
    return KnowledgeCatalogResponse(categories=categories, total=len(categories))


@app.get("/knowledge/sources", response_model=KnowledgeSourcesResponse, tags=["knowledge"])
async def knowledge_sources(
    category: str | None = Query(default=None, min_length=2, max_length=80),
    enabled_only: bool = True,
) -> KnowledgeSourcesResponse:
    """List registered sources, optionally filtered by category."""

    if category is not None and category not in {item.id for item in list_categories()}:
        raise HTTPException(status_code=404, detail=f"Unknown knowledge category: {category}")
    sources = list_sources(category=category, enabled_only=enabled_only)
    return KnowledgeSourcesResponse(sources=sources, total=len(sources))


@app.get("/knowledge/sources/{source_id}", tags=["knowledge"])
async def knowledge_source_detail(source_id: str):
    """Return one registered source by its stable ID."""

    source = get_source(source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Knowledge source not found")
    return source


@app.get("/knowledge/document-schema", tags=["knowledge"])
async def knowledge_document_schema() -> dict:
    """Expose the canonical JSON Schema used for ingested document metadata."""

    from backend.app.knowledge.schemas import KnowledgeDocument

    return KnowledgeDocument.model_json_schema()
