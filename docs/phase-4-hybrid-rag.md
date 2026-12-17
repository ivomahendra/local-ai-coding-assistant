# Phase 4 — Hybrid RAG and Semantic Retrieval

## Goal

Extend the working Phase 3 SQLite FTS5 retrieval path with local semantic vectors while retaining local privacy and bounded resource usage.

## Architecture decision

See [ADR-0003](architecture/decisions/ADR-0003-local-embeddings-qdrant.md).

- Ollama `/api/embed` with `nomic-embed-text:latest` is the initial local embedding provider.
- SQLite remains canonical for documents, chunks, provenance, and keyword search.
- Qdrant local persistent mode is a rebuildable vector index under `data/qdrant/`.
- Hybrid retrieval will combine FTS5 and vector candidates; metadata/provenance remain attached to every result.
- A change in embedding model or vector dimensions requires a fresh collection/re-index, never mixed vectors.

## Increment 4.1 — Embedding adapter

Implemented in this increment:

- Configurable Ollama embedding model and timeout.
- HTTP client for local `POST /api/embed`.
- Bounded batches (maximum 64 inputs).
- Validation of response count, dimensions, numeric values, and finite floats.
- Unit tests using HTTPX MockTransport; no Ollama daemon is needed for these unit tests.
- Removed the optional Sentence Transformers dependency from the knowledge extra to avoid an unnecessary second ML runtime on the target laptop.

## Increment 4.2 — Qdrant persistence and semantic retrieval

Implemented in this increment:

- Persistent Qdrant local-mode collection under the configured `data/qdrant/` path.
- Deterministic UUID point IDs derived from SQLite chunk IDs.
- Small provenance payloads only; canonical chunk text and document metadata remain in SQLite.
- Dimension compatibility checks to prevent mixing vectors from different embedding configurations.
- Bounded SQLite-to-Qdrant rebuild in batches of at most 64 chunks.
- Semantic retrieval endpoint that embeds the query locally, searches Qdrant, then hydrates content and provenance from SQLite.
- Unit tests for Qdrant persistence, deterministic retrieval, dimension mismatch, rebuild, and SQLite hydration.

Rebuild is a destructive refresh of the derived collection. Run it as a single process; do not run multiple API workers or concurrent rebuilds against the same Qdrant path.

## Remaining Phase 4 work

- Reranking.
- Retrieval sufficiency evaluation.
- Curated retrieval benchmark.

Metadata filtering is implemented in Increment 4.4 below; its local verification is pending.

## Increment 4.3 — Hybrid rank fusion

Implemented:

- SQLite FTS5 and Qdrant semantic candidate retrieval in parallel sequence.
- Reciprocal Rank Fusion (RRF) with a configurable function-level rank constant (default 60).
- Duplicate chunks receive evidence from both modalities.
- Results retain `keyword_rank`, `semantic_rank`, `retrieval_sources`, `vector_score` when available, and `rrf_score`.
- Candidate pool is bounded to at most 40 per modality and final results to at most 20.
- API endpoint: `GET /knowledge/search/hybrid?q=...`.

RRF combines ranks rather than mixing raw BM25 and cosine scores, whose scales are not directly comparable. It is a baseline fusion strategy; retrieval quality still requires a curated relevance benchmark.

## Local setup for this increment

The adapter uses the already installed HTTPX dependency. Qdrant local mode requires installing the `knowledge` extra:

```bash
python -m pip install -e ".[dev,documents,knowledge]"
```

Confirm the embedding model exists locally:

```bash
ollama list
ollama show nomic-embed-text:latest
```

A minimal runtime probe can be run after the next API/test increment; do not consider this adapter runtime-verified merely because unit tests pass.

## Verification

Increment 4.1–4.3 verification results are recorded below and in the experiment log. Increment 4.4 has been implemented, but its new tests and API smoke checks still require user execution.


## Updated verification record — 2026-12-15

This section supersedes the earlier pending-verification statements above.

The user confirmed:
- Full local test suite: 24 passed, 1 warning in 0.61s.
- Hybrid query for Python tutorial: HTTP 200, 3 results.
- Hybrid query for Python list comprehension: HTTP 200, 3 results.

The missing search_knowledge import was corrected in commit 78560f35ea5847ad74fb968d6b4e13a83b3e407b. The user pulled commit 856e718 and confirmed the rerun. Increment 4.3 is verified locally. The remaining Starlette/httpx deprecation warning is non-fatal.

The small current corpus contains only three chunks from the Python documentation landing page. This verifies the integration path, not retrieval relevance/coverage. A curated benchmark remains required.


## Increment 4.4 — Metadata filtering (implementation committed; local verification pending)

Implemented:
- A shared immutable `KnowledgeFilters` model used by keyword, semantic, and hybrid retrieval.
- Exact-match filters exposed as query parameters on all three search endpoints:
  `source_id`, `source_domain`, `source_type`, `category`, `technology`, `language`, `version`, `license`, `trust_level`, and `verification_status`.
- Catalog-backed filters (`source_type`, `category`, `technology`, `language`) resolve to registered source IDs. This is intentionally source-level metadata, not inferred from document body text.
- SQLite remains canonical. An additive migration adds nullable `knowledge_documents.version` for existing databases; a registered source's optional `version` is copied to newly ingested documents.
- FTS5 applies metadata predicates in SQL before ranking and limiting.
- Qdrant stores filterable provenance payload fields and applies source-ID plus scalar metadata predicates before vector ranking. SQLite rechecks the same constraints when hydrating results.
- Hybrid search passes the same filter object to both retrieval paths before RRF.
- Tests were added for catalog metadata matching, source-domain/version/license/status constraints, hybrid filter parity, Qdrant source prefiltering, and Qdrant scalar payload filters.

### Important migration and operational note

The existing Qdrant collection does not contain the new scalar metadata payload fields. After pulling this increment, rebuild the derived vector index once using `POST /knowledge/index/rebuild`. The rebuild is destructive to the derived Qdrant collection but does not delete canonical SQLite documents or chunks. Run it as a single process and do not search concurrently against the same local Qdrant path during rebuild.

### Metadata availability caveat

- `source_type`, `category`, `technology`, and `language` are resolved from the checked-in source registry. A source may list multiple categories and technologies.
- `version` is nullable. It becomes filterable for a source only after its optional `version` is explicitly declared in the source registry and the document is ingested again (or its metadata is otherwise populated). No version is guessed from a URL or page content.
- Existing documents receive a null version through the additive migration; their other provenance values are preserved.
- License values such as `review_required` are metadata labels, not legal approval. A `verified` document status is separate from license review.

### Local verification required

After pulling the latest main:
1. Run `python -m pytest -q`.
2. Run `POST /knowledge/index/rebuild` once to refresh Qdrant metadata payloads.
3. Smoke-test keyword, semantic, and hybrid endpoints with matching and non-matching filters.
4. Confirm an empty/non-matching filter returns zero results and that unfiltered queries still return results.

Do not mark Increment 4.4 Verified until the user supplies the actual test output and API smoke-test results.
