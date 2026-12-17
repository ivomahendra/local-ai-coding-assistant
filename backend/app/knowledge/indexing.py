"""Backfill SQLite knowledge chunks into Qdrant and retrieve semantic matches."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from backend.app.config import get_settings
from backend.app.knowledge.embeddings import create_embedding_client
from backend.app.knowledge.filters import KnowledgeFilters
from backend.app.knowledge.ingestion import initialize_database, search_knowledge
from backend.app.knowledge.vector_store import QdrantVectorStore


def _load_chunks(db_path: Path) -> list[dict[str, Any]]:
    if not db_path.exists():
        return []
    with sqlite3.connect(db_path) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """SELECT c.chunk_id, c.document_id, c.content,
                      d.title, d.source_id, d.canonical_url, d.source_domain,
                      d.license, d.trust_level, d.verification_status, d.version
               FROM knowledge_chunks AS c
               JOIN knowledge_documents AS d ON d.document_id = c.document_id
               ORDER BY d.retrieved_at, c.document_id, c.chunk_index"""
        ).fetchall()
    return [dict(row) for row in rows]


def rebuild_vector_index(
    *,
    db_path: Path | None = None,
    qdrant_path: Path | None = None,
    collection_name: str | None = None,
    batch_size: int = 64,
) -> dict[str, Any]:
    """Rebuild the derived Qdrant index from canonical SQLite chunks.

    Embedding requests remain bounded even when the local knowledge base grows.
    A rebuild intentionally removes the previous collection before re-indexing.
    """
    if not 1 <= batch_size <= 64:
        raise ValueError("Embedding batch size must be between 1 and 64")

    settings = get_settings()
    sqlite_file = Path(db_path or settings.sqlite_path)
    vector_path = Path(qdrant_path or settings.qdrant_path)
    collection = collection_name or settings.qdrant_collection_name
    initialize_database(sqlite_file)
    records = _load_chunks(sqlite_file)

    with QdrantVectorStore(vector_path, collection) as store:
        store.delete_collection()
        if not records:
            return {
                "collection": collection,
                "total_chunks": 0,
                "indexed_chunks": 0,
                "vector_size": None,
            }

        indexed = 0
        vector_size: int | None = None
        with create_embedding_client() as embedder:
            for offset in range(0, len(records), batch_size):
                batch = records[offset : offset + batch_size]
                vectors = embedder.embed([record["content"] for record in batch])
                if not vectors:
                    raise RuntimeError("Embedding provider returned no vectors for a non-empty batch")
                current_size = len(vectors[0])
                if any(len(vector) != current_size for vector in vectors):
                    raise RuntimeError("Embedding provider returned inconsistent vector dimensions")
                if vector_size is None:
                    vector_size = current_size
                    store.ensure_collection(vector_size)
                elif current_size != vector_size:
                    raise RuntimeError("Embedding dimensions changed during the indexing run")
                store.upsert(batch, vectors)
                indexed += len(batch)

        return {
            "collection": collection,
            "total_chunks": len(records),
            "indexed_chunks": indexed,
            "vector_size": vector_size,
        }


def search_semantic(
    query: str,
    *,
    limit: int = 8,
    db_path: Path | None = None,
    qdrant_path: Path | None = None,
    collection_name: str | None = None,
    filters: KnowledgeFilters | None = None,
) -> list[dict[str, Any]]:
    """Search Qdrant, then hydrate canonical rows and apply metadata filters."""
    if not query.strip():
        return []
    settings = get_settings()
    sqlite_file = Path(db_path or settings.sqlite_path)
    vector_path = Path(qdrant_path or settings.qdrant_path)
    collection = collection_name or settings.qdrant_collection_name
    if not sqlite_file.exists():
        return []
    # Apply additive SQLite schema migrations before hydrating legacy records.
    initialize_database(sqlite_file)

    with create_embedding_client() as embedder:
        query_vector = embedder.embed([query])[0]
    active_filters = filters or KnowledgeFilters()
    source_ids = active_filters.resolve_source_ids()
    metadata_filters = {
        field: getattr(active_filters, field)
        for field in ("source_domain", "version", "license", "trust_level", "verification_status")
        if getattr(active_filters, field) is not None
    }
    with QdrantVectorStore(vector_path, collection) as store:
        matches = store.search(
            query_vector,
            limit,
            source_ids=source_ids,
            metadata_filters=metadata_filters,
        )
    if not matches or not sqlite_file.exists():
        return []

    ids = [match["chunk_id"] for match in matches]
    placeholders = ",".join("?" for _ in ids)
    where_sql, filter_params = active_filters.sql_clause()
    with sqlite3.connect(sqlite_file) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            f"""SELECT c.chunk_id, c.document_id, c.chunk_index, c.content,
                       d.title, d.canonical_url, d.source_id, d.source_domain,
                       d.license, d.trust_level, d.verification_status, d.version
                FROM knowledge_chunks AS c
                JOIN knowledge_documents AS d ON d.document_id = c.document_id
                WHERE c.chunk_id IN ({placeholders}) AND {where_sql}""",
            (*ids, *filter_params),
        ).fetchall()
    by_id = {row["chunk_id"]: dict(row) for row in rows}
    results = []
    for match in matches:
        row = by_id.get(match["chunk_id"])
        if row is not None:
            row["vector_score"] = match["score"]
            results.append(row)
    return results[: max(1, min(limit, 20))]


def reciprocal_rank_fusion(
    keyword_results: list[dict[str, Any]],
    semantic_results: list[dict[str, Any]],
    *,
    limit: int = 8,
    rank_constant: int = 60,
) -> list[dict[str, Any]]:
    """Fuse keyword and semantic rankings with Reciprocal Rank Fusion (RRF).

    The same chunk appearing in both candidate lists receives evidence from both
    retrieval methods. Original modality scores are retained for inspection.
    """
    if rank_constant < 1:
        raise ValueError("RRF rank constant must be positive")
    bounded_limit = max(1, min(limit, 20))
    fused: dict[str, dict[str, Any]] = {}

    for modality, candidates in (
        ("keyword", keyword_results),
        ("semantic", semantic_results),
    ):
        for rank, candidate in enumerate(candidates, start=1):
            chunk_id = candidate.get("chunk_id")
            if not isinstance(chunk_id, str):
                continue
            entry = fused.setdefault(
                chunk_id,
                {
                    **candidate,
                    "retrieval_sources": [],
                    "rrf_score": 0.0,
                    "keyword_rank": None,
                    "semantic_rank": None,
                },
            )
            # Prefer the richer row if the same chunk appears in both result sets.
            for key, value in candidate.items():
                if value is not None:
                    entry[key] = value
            entry["retrieval_sources"].append(modality)
            entry["rrf_score"] += 1.0 / (rank_constant + rank)
            entry[f"{modality}_rank"] = rank

    return sorted(
        fused.values(),
        key=lambda item: (-item["rrf_score"], item["chunk_id"]),
    )[:bounded_limit]


def search_hybrid(
    query: str,
    *,
    limit: int = 8,
    db_path: Path | None = None,
    qdrant_path: Path | None = None,
    collection_name: str | None = None,
    filters: KnowledgeFilters | None = None,
) -> list[dict[str, Any]]:
    """Combine keyword and semantic candidates under the same metadata filters."""
    if not query.strip():
        return []
    candidate_limit = max(1, min(limit * 2, 40))
    keyword_results = search_knowledge(
        query, limit=candidate_limit, db_path=db_path, filters=filters
    )
    semantic_results = search_semantic(
        query,
        limit=candidate_limit,
        db_path=db_path,
        qdrant_path=qdrant_path,
        collection_name=collection_name,
        filters=filters,
    )
    return reciprocal_rank_fusion(
        keyword_results,
        semantic_results,
        limit=limit,
    )
