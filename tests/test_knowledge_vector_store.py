"""Tests for the persistent local Qdrant adapter and SQLite backfill."""

import sqlite3
from pathlib import Path

from backend.app.knowledge.indexing import rebuild_vector_index, search_semantic
from backend.app.knowledge.vector_store import QdrantVectorStore, VectorStoreError


def test_qdrant_collection_upsert_and_search_persist(tmp_path: Path) -> None:
    path = tmp_path / "qdrant"
    record = {
        "chunk_id": "a" * 64,
        "document_id": "doc-1",
        "source_id": "python-docs",
        "title": "Python lists",
        "canonical_url": "https://docs.python.org/3/tutorial/",
    }
    with QdrantVectorStore(path) as store:
        store.ensure_collection(3)
        store.upsert([record], [[0.1, 0.2, 0.3]])
        results = store.search([0.1, 0.2, 0.3], limit=5)
        assert len(results) == 1
        assert results[0]["chunk_id"] == record["chunk_id"]
        assert results[0]["score"] > 0.99

    with QdrantVectorStore(path) as reopened:
        assert reopened.collection_exists()
        assert reopened.search([0.1, 0.2, 0.3])[0]["chunk_id"] == record["chunk_id"]


def test_qdrant_rejects_dimension_mismatch(tmp_path: Path) -> None:
    with QdrantVectorStore(tmp_path / "qdrant") as store:
        store.ensure_collection(3)
        try:
            store.ensure_collection(4)
        except VectorStoreError as exc:
            assert "dimension" in str(exc)
        else:
            raise AssertionError("Expected a dimension mismatch to be rejected")


def _seed_database(path: Path) -> None:
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE knowledge_documents (
                document_id TEXT PRIMARY KEY, title TEXT, canonical_url TEXT,
                source_id TEXT, source_domain TEXT, retrieved_at TEXT,
                license TEXT, trust_level TEXT, verification_status TEXT
            );
            CREATE TABLE knowledge_chunks (
                chunk_id TEXT PRIMARY KEY, document_id TEXT, chunk_index INTEGER, content TEXT
            );
            """
        )
        connection.execute(
            """INSERT INTO knowledge_documents VALUES
               ('doc-1','Python lists','https://docs.python.org/3/tutorial/',
                'python-docs','docs.python.org','2026-12-15T00:00:00+00:00',
                'review_required','primary','pending')"""
        )
        connection.execute(
            """INSERT INTO knowledge_chunks VALUES
               ('chunk-1','doc-1',0,'Python lists store ordered values.')"""
        )


def test_rebuild_indexes_chunks_and_semantic_search_hydrates_sqlite(
    tmp_path: Path, monkeypatch
) -> None:
    db_path = tmp_path / "knowledge.sqlite3"
    _seed_database(db_path)

    class FakeEmbedder:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def embed(self, texts):
            return [[1.0, 0.0, 0.0] for _ in texts]

    monkeypatch.setattr(
        "backend.app.knowledge.indexing.create_embedding_client",
        lambda: FakeEmbedder(),
    )
    result = rebuild_vector_index(
        db_path=db_path,
        qdrant_path=tmp_path / "qdrant",
        collection_name="test_chunks",
    )
    assert result == {
        "collection": "test_chunks",
        "total_chunks": 1,
        "indexed_chunks": 1,
        "vector_size": 3,
    }

    results = search_semantic(
        "python list",
        limit=5,
        db_path=db_path,
        qdrant_path=tmp_path / "qdrant",
        collection_name="test_chunks",
    )
    assert len(results) == 1
    assert results[0]["content"] == "Python lists store ordered values."
    assert results[0]["source_id"] == "python-docs"
    assert results[0]["verification_status"] == "pending"
    assert results[0]["vector_score"] > 0.99



def test_qdrant_search_can_prefilter_by_source_id(tmp_path: Path) -> None:
    path = tmp_path / "qdrant-filter"
    records = [
        {
            "chunk_id": "chunk-python",
            "document_id": "doc-python",
            "source_id": "python-docs",
            "title": "Python",
            "canonical_url": "https://docs.python.org/",
            "source_domain": "docs.python.org",
            "license": "review_required",
            "trust_level": "primary",
            "verification_status": "pending",
            "version": "3.15",
        },
        {
            "chunk_id": "chunk-mdn",
            "document_id": "doc-mdn",
            "source_id": "mdn-web",
            "title": "MDN",
            "canonical_url": "https://developer.mozilla.org/",
            "source_domain": "developer.mozilla.org",
            "license": "review_required",
            "trust_level": "primary",
            "verification_status": "pending",
        },
    ]
    with QdrantVectorStore(path) as store:
        store.ensure_collection(3)
        store.upsert(records, [[1.0, 0.0, 0.0], [0.9, 0.1, 0.0]])
        results = store.search(
            [1.0, 0.0, 0.0],
            limit=10,
            source_ids=["python-docs"],
            metadata_filters={
                "source_domain": "docs.python.org",
                "verification_status": "pending",
                "version": "3.15",
            },
        )
        wrong_license = store.search(
            [1.0, 0.0, 0.0],
            limit=10,
            source_ids=["python-docs"],
            metadata_filters={"license": "Apache-2.0"},
        )

    assert [item["chunk_id"] for item in results] == ["chunk-python"]
    assert wrong_license == []
    assert QdrantVectorStore.point_id("chunk-python")
