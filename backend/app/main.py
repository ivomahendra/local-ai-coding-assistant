"""FastAPI application entry point."""

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query

from backend.app.config import get_settings
from backend.app.knowledge.embeddings import EmbeddingError
from backend.app.knowledge.filters import KnowledgeFilters
from backend.app.knowledge.indexing import rebuild_vector_index, search_hybrid, search_semantic
from backend.app.knowledge.ingestion import (
    IngestionJobCreate,
    create_job,
    get_job,
    list_jobs,
    run_ingestion_job,
    search_knowledge,
)
from backend.app.knowledge.schemas import KnowledgeCatalogResponse, KnowledgeSourcesResponse
from backend.app.knowledge.service import get_source, list_categories, list_sources
from backend.app.knowledge.vector_store import VectorStoreError

def get_knowledge_filters(
    source_id: str | None = Query(default=None, max_length=100),
    source_domain: str | None = Query(default=None, max_length=255),
    source_type: str | None = Query(default=None, max_length=40),
    category: str | None = Query(default=None, max_length=80),
    technology: str | None = Query(default=None, max_length=100),
    language: str | None = Query(default=None, max_length=20),
    version: str | None = Query(default=None, max_length=80),
    license: str | None = Query(default=None, max_length=100),
    trust_level: str | None = Query(default=None, max_length=30),
    verification_status: str | None = Query(default=None, max_length=30),
) -> KnowledgeFilters:
    """Collect exact-match metadata constraints shared by all retrieval routes."""
    return KnowledgeFilters(
        source_id=source_id,
        source_domain=source_domain,
        source_type=source_type,
        category=category,
        technology=technology,
        language=language,
        version=version,
        license=license,
        trust_level=trust_level,
        verification_status=verification_status,
    )


settings = get_settings()
app = FastAPI(
    title="Local AI Coding Assistant API",
    version="0.3.0",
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


@app.post("/knowledge/ingestion/jobs", status_code=202, tags=["knowledge"])
async def enqueue_knowledge_ingestion(
    request: IngestionJobCreate, background_tasks: BackgroundTasks
) -> dict:
    """Queue one registered source landing page for bounded local ingestion."""

    try:
        job = create_job(request.source_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    background_tasks.add_task(run_ingestion_job, job["job_id"])
    return job


@app.get("/knowledge/ingestion/jobs", tags=["knowledge"])
async def knowledge_ingestion_jobs(
    limit: int = Query(default=50, ge=1, le=100),
) -> dict:
    """List recent persisted acquisition jobs."""

    jobs = list_jobs(limit)
    return {"jobs": jobs, "total": len(jobs)}


@app.get("/knowledge/ingestion/jobs/{job_id}", tags=["knowledge"])
async def knowledge_ingestion_job(job_id: str) -> dict:
    """Return the persisted status of one acquisition job."""

    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Ingestion job not found")
    return job


@app.post("/knowledge/index/rebuild", tags=["knowledge"])
async def rebuild_knowledge_index() -> dict:
    """Rebuild the persistent Qdrant vector index from canonical SQLite chunks."""

    try:
        return rebuild_vector_index()
    except (EmbeddingError, VectorStoreError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/knowledge/search/semantic", tags=["knowledge"])
async def semantic_knowledge_search(
    q: str = Query(min_length=2, max_length=300),
    limit: int = Query(default=8, ge=1, le=20),
    filters: KnowledgeFilters = Depends(get_knowledge_filters),
) -> dict:
    """Retrieve semantically similar chunks using local Ollama embeddings and Qdrant."""

    try:
        results = search_semantic(q, limit=limit, filters=filters)
    except (EmbeddingError, VectorStoreError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"query": q, "results": results, "total": len(results)}


@app.get("/knowledge/search/hybrid", tags=["knowledge"])
async def hybrid_knowledge_search(
    q: str = Query(min_length=2, max_length=300),
    limit: int = Query(default=8, ge=1, le=20),
    filters: KnowledgeFilters = Depends(get_knowledge_filters),
) -> dict:
    """Combine SQLite FTS5 and local Qdrant semantic retrieval with RRF."""

    try:
        results = search_hybrid(q, limit=limit, filters=filters)
    except (EmbeddingError, VectorStoreError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"query": q, "results": results, "total": len(results)}


@app.get("/knowledge/search", tags=["knowledge"])
async def knowledge_search(
    q: str = Query(min_length=2, max_length=300),
    limit: int = Query(default=8, ge=1, le=20),
    filters: KnowledgeFilters = Depends(get_knowledge_filters),
) -> dict:
    """Search locally indexed chunks using SQLite full-text search."""

    results = search_knowledge(q, limit, filters=filters)
    return {"query": q, "results": results, "total": len(results)}
