"""Tests for hybrid keyword and semantic retrieval fusion."""

from backend.app.knowledge.indexing import reciprocal_rank_fusion, search_hybrid


def test_rrf_rewards_chunks_found_by_both_retrievers() -> None:
    keyword = [
        {"chunk_id": "shared", "content": "keyword version", "title": "A"},
        {"chunk_id": "keyword-only", "content": "keyword only"},
    ]
    semantic = [
        {"chunk_id": "shared", "content": "semantic version", "vector_score": 0.9},
        {"chunk_id": "semantic-only", "content": "semantic only", "vector_score": 0.8},
    ]

    results = reciprocal_rank_fusion(keyword, semantic, limit=3)

    assert results[0]["chunk_id"] == "shared"
    assert results[0]["retrieval_sources"] == ["keyword", "semantic"]
    assert results[0]["keyword_rank"] == 1
    assert results[0]["semantic_rank"] == 1
    assert results[0]["rrf_score"] > results[1]["rrf_score"]


def test_rrf_is_deterministic_and_respects_limit() -> None:
    keyword = [{"chunk_id": f"k-{i}"} for i in range(5)]
    semantic = [{"chunk_id": f"s-{i}"} for i in range(5)]
    first = reciprocal_rank_fusion(keyword, semantic, limit=3)
    second = reciprocal_rank_fusion(keyword, semantic, limit=3)

    assert first == second
    assert len(first) == 3


def test_rrf_rejects_invalid_rank_constant() -> None:
    try:
        reciprocal_rank_fusion([], [], rank_constant=0)
    except ValueError as exc:
        assert "positive" in str(exc)
    else:
        raise AssertionError("Expected non-positive RRF constant to fail")


def test_search_hybrid_combines_both_sources(monkeypatch) -> None:
    monkeypatch.setattr(
        "backend.app.knowledge.indexing.search_knowledge",
        lambda query, limit, db_path, filters=None: [{"chunk_id": "from-fts", "content": "keyword"}],
    )
    monkeypatch.setattr(
        "backend.app.knowledge.indexing.search_semantic",
        lambda query, limit, db_path, qdrant_path, collection_name, filters=None: [
            {"chunk_id": "from-vector", "content": "semantic"}
        ],
    )

    results = search_hybrid("python tutorial", limit=5)

    assert {item["chunk_id"] for item in results} == {"from-fts", "from-vector"}
    assert all(item["rrf_score"] > 0 for item in results)



def test_search_hybrid_passes_same_filters_to_both_retrievers(monkeypatch) -> None:
    seen = {}
    filters = object()

    def keyword(query, limit, db_path, filters=None):
        seen["keyword"] = filters
        return [{"chunk_id": "keyword-hit"}]

    def semantic(query, limit, db_path, qdrant_path, collection_name, filters=None):
        seen["semantic"] = filters
        return [{"chunk_id": "semantic-hit"}]

    monkeypatch.setattr("backend.app.knowledge.indexing.search_knowledge", keyword)
    monkeypatch.setattr("backend.app.knowledge.indexing.search_semantic", semantic)

    search_hybrid("python tutorial", filters=filters)

    assert seen == {"keyword": filters, "semantic": filters}
