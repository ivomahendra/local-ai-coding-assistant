# EXP-0004 — Phase 4.4 Metadata Filtering

## Objective

Add consistent metadata filtering to the three knowledge retrieval paths:
- SQLite FTS5 keyword search
- Qdrant semantic search
- Hybrid RRF search

The filter layer must preserve SQLite as the canonical metadata store and use Qdrant payload filtering to narrow vector candidates.

## Implementation record — 2026-12-17

Committed to GitHub main:
- `backend/app/knowledge/filters.py`: immutable `KnowledgeFilters`, registry-backed source resolution, and parameterized SQL predicates.
- `backend/app/main.py`: common query parameters for all retrieval endpoints.
- `backend/app/knowledge/ingestion.py`: additive SQLite migration for nullable `version`; keyword search applies metadata predicates before ranking/limit; ingestion stores optional source version and refreshes catalog-controlled license/trust/version metadata when a duplicate document is encountered.
- `backend/app/knowledge/schemas.py`: optional `version` field on `KnowledgeSource`.
- `backend/app/knowledge/indexing.py`: semantic and hybrid paths receive the same filter object; Qdrant candidates are hydrated and rechecked against SQLite.
- `backend/app/knowledge/vector_store.py`: scalar metadata payload and Qdrant exact-match filter support.
- Tests updated/added for keyword filter behavior, registry metadata, domain/version/license/status, hybrid filter parity, source ID filtering, and Qdrant payload predicates.

## Filter contract

| Query parameter | Source of truth | Matching behavior |
|---|---|---|
| `source_id` | Registered source catalog | Exact source ID |
| `source_domain` | SQLite document metadata + Qdrant payload | Case-insensitive exact match |
| `source_type` | Source registry | Exact registered type |
| `category` | Source registry | Exact category membership |
| `technology` | Source registry | Exact technology membership |
| `language` | Source registry | Exact language |
| `version` | SQLite document metadata + Qdrant payload | Case-insensitive exact match |
| `license` | SQLite document metadata + Qdrant payload | Case-insensitive exact match |
| `trust_level` | SQLite document metadata + Qdrant payload | Case-insensitive exact match |
| `verification_status` | SQLite document metadata + Qdrant payload | Case-insensitive exact match |

Catalog-derived filters resolve to source IDs; they are not inferred from page text. If multiple filters are supplied, they are combined with AND semantics.

## Migration and operational requirements

- Existing SQLite databases are migrated additively by adding nullable `knowledge_documents.version`; existing rows are preserved.
- Existing Qdrant payloads do not contain the new scalar metadata fields. After pulling this change, rebuild the derived vector collection once with `POST /knowledge/index/rebuild`. Rebuild again after catalog metadata changes affect already-indexed documents.
- Rebuild deletes/recreates only the derived Qdrant collection. Canonical documents and chunks in SQLite are not deleted.
- Run rebuild as a single process. Do not run concurrent searches or multiple API workers against the same local Qdrant path during rebuild.
- Version remains unset unless a registered source explicitly declares `version`. No version is guessed from URL paths or page content.

## Verification plan — pending user execution

Run inside the project virtual environment:

```bash
python -m pytest -q
```

Then, with the existing API process running, rebuild the vector index once:

```bash
curl -X POST http://127.0.0.1:8765/knowledge/index/rebuild
```

Smoke-test all retrieval modes:

```bash
curl --get http://127.0.0.1:8765/knowledge/search \
  --data-urlencode "q=Python tutorial" \
  --data-urlencode "technology=Python" \
  --data-urlencode "language=en"

curl --get http://127.0.0.1:8765/knowledge/search/semantic \
  --data-urlencode "q=Python tutorial" \
  --data-urlencode "source_id=python-docs"

curl --get http://127.0.0.1:8765/knowledge/search/hybrid \
  --data-urlencode "q=Python tutorial" \
  --data-urlencode "source_type=official_docs" \
  --data-urlencode "verification_status=pending"

curl --get http://127.0.0.1:8765/knowledge/search/hybrid \
  --data-urlencode "q=Python tutorial" \
  --data-urlencode "technology=Rust"
```

Expected:
- Matching metadata filters retain matching chunks.
- Non-matching filters return zero results.
- Unfiltered and matching queries continue returning results.
- The semantic and hybrid filters are honored by Qdrant before vector ranking and rechecked by SQLite during hydration.

## Verification status

**Implemented — verification pending.** No local test or API result is claimed yet. Append the user's exact command output, failures, diagnosis, correction commit, and successful rerun here and in `docs/testing/verification-log.md`.
