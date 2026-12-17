"""Persistent local Qdrant vector index.

SQLite remains the canonical store. Qdrant stores deterministic point IDs and
small provenance payloads only; chunk text is always loaded from SQLite.
"""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from qdrant_client import QdrantClient, models


class VectorStoreError(RuntimeError):
    """Raised when the local vector collection is incompatible or unavailable."""


class QdrantVectorStore:
    """A single-process Qdrant local-mode adapter."""

    def __init__(self, path: Path, collection_name: str = "knowledge_chunks") -> None:
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name
        self._client = QdrantClient(path=str(self.path))

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "QdrantVectorStore":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    @staticmethod
    def point_id(chunk_id: str) -> str:
        """Map an arbitrary stable chunk key to a deterministic Qdrant UUID."""
        return str(uuid.uuid5(uuid.NAMESPACE_URL, chunk_id))

    def collection_exists(self) -> bool:
        return self._client.collection_exists(self.collection_name)

    def delete_collection(self) -> None:
        if self.collection_exists():
            self._client.delete_collection(self.collection_name)

    def ensure_collection(self, vector_size: int) -> None:
        if vector_size < 1:
            raise ValueError("Vector size must be positive")
        if not self.collection_exists():
            self._client.create_collection(
                collection_name=self.collection_name,
                vectors_config=models.VectorParams(
                    size=vector_size,
                    distance=models.Distance.COSINE,
                ),
            )
            return

        info = self._client.get_collection(self.collection_name)
        configured = info.config.params.vectors
        existing_size = (
            configured.get("size")
            if isinstance(configured, dict)
            else getattr(configured, "size", None)
        )
        if existing_size != vector_size:
            raise VectorStoreError(
                f"Qdrant collection dimension is {existing_size}, but the embedding "
                f"model returned {vector_size}. Rebuild the index after confirming "
                "the configured embedding model."
            )

    def upsert(
        self,
        records: list[dict[str, Any]],
        vectors: list[list[float]],
    ) -> None:
        if len(records) != len(vectors):
            raise ValueError("Each vector must correspond to exactly one chunk")
        if not records:
            return
        points = []
        for record, vector in zip(records, vectors, strict=True):
            payload = {
                key: record[key]
                for key in ("chunk_id", "document_id", "source_id", "title", "canonical_url")
            }
            for key in (
                "source_domain",
                "license",
                "trust_level",
                "verification_status",
                "version",
            ):
                if record.get(key) is not None:
                    payload[key] = str(record[key]).casefold()
            points.append(
                models.PointStruct(
                    id=self.point_id(str(record["chunk_id"])),
                    vector=vector,
                    payload=payload,
                )
            )
        self._client.upsert(
            collection_name=self.collection_name,
            points=points,
            wait=True,
        )

    def search(
        self,
        vector: list[float],
        limit: int = 8,
        source_ids: list[str] | None = None,
        metadata_filters: dict[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        """Search vectors, optionally restricting candidates to registered source IDs."""
        if not self.collection_exists() or source_ids == []:
            return []
        must_conditions = []
        if source_ids is not None:
            must_conditions.append(
                models.FieldCondition(
                    key="source_id",
                    match=models.MatchAny(any=source_ids),
                )
            )
        for key, value in (metadata_filters or {}).items():
            must_conditions.append(
                models.FieldCondition(
                    key=key,
                    match=models.MatchValue(value=str(value).casefold()),
                )
            )
        query_filter = models.Filter(must=must_conditions) if must_conditions else None
        response = self._client.query_points(
            collection_name=self.collection_name,
            query=vector,
            query_filter=query_filter,
            limit=max(1, min(limit, 20)),
            with_payload=True,
            with_vectors=False,
        )
        results: list[dict[str, Any]] = []
        for point in response.points:
            payload = point.payload or {}
            chunk_id = payload.get("chunk_id")
            if isinstance(chunk_id, str):
                results.append({"chunk_id": chunk_id, "score": float(point.score)})
        return results
