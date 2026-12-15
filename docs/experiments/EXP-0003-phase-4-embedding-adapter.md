# EXP-0003 — Phase 4 local embedding adapter

## Context

Phase 3's SQLite FTS5 ingestion/search vertical slice was verified locally on 2026-12-15. Phase 4 begins semantic retrieval without adding a second machine-learning runtime to the target laptop.

The target environment has 32 GB RAM, an NVIDIA MX330 with 2 GB VRAM, Ollama, and the already-installed `nomic-embed-text:latest` model.

## Decision

Use Ollama's local `POST /api/embed` endpoint as the embedding provider. Keep HTTPX as the transport dependency. Keep Qdrant as a planned local persistent derived index and SQLite as the canonical metadata/chunk store.

The optional `knowledge` extra retains `qdrant-client` but removes `sentence-transformers`; this avoids installing a separate PyTorch/Sentence Transformers stack for the initial local embedding path.

## Changes committed

- Added `backend/app/knowledge/embeddings.py` with a configurable Ollama embedding client.
- Added `OLLAMA_EMBEDDING_MODEL` (default `nomic-embed-text:latest`) and `OLLAMA_EMBEDDING_TIMEOUT_SECONDS` settings.
- Enforced a maximum batch size of 64, non-empty inputs, response-count consistency, consistent dimensions, numeric values, and finite floats.
- Added HTTPX MockTransport unit tests for success, empty input, response count, dimensions, invalid values, blank input, and batch limit.
- Added ADR-0003 documenting local embeddings and Qdrant local persistent mode.
- Added Phase 4 implementation notes and updated README roadmap/status.

## Verification status

- [x] Changes committed to GitHub and fetched back for content verification.
- [ ] User has not yet run the new test suite locally; no test pass is claimed for this increment.
- [x] User executed the live adapter probe: 2 embeddings returned, dimension 768, all values finite.
- [x] Qdrant persistent adapter, SQLite backfill, and semantic search API implemented in Increment 4.2.
- [ ] User must install the knowledge extra and run the Qdrant test suite and API smoke test.
- [ ] Hybrid rank fusion, metadata filters, reranking, and retrieval evaluation remain pending.

## Local verification steps

After pulling the latest `main`:

```bash
python -m pytest -q
ollama list
ollama show nomic-embed-text:latest
```

The model name can be overridden through `OLLAMA_EMBEDDING_MODEL`. Do not run embeddings on hosted services; this adapter is intentionally local-only.

## Increment 4.2 implementation (2026-12-15)

Added:
- `backend/app/knowledge/vector_store.py`: persistent Qdrant local adapter, deterministic UUIDs, collection dimension checks, upsert, and vector search.
- `backend/app/knowledge/indexing.py`: bounded SQLite chunk backfill and semantic retrieval that hydrates canonical text/provenance from SQLite.
- `POST /knowledge/index/rebuild`: refreshes the local vector collection from SQLite.
- `GET /knowledge/search/semantic?q=...`: local semantic retrieval endpoint.
- `tests/test_knowledge_vector_store.py`: persistence, dimension mismatch, indexing, and hydration coverage.

The API rebuild operation is intentionally single-process and destructive for the derived collection. Do not run concurrent workers or searches against the same Qdrant path during rebuild. A failed rebuild may require rerunning the operation after fixing the cause.

### Pending local verification

Install the Qdrant dependency and run:

```bash
python -m pip install -e ".[dev,documents,knowledge]"
python -m pytest -q
```

Then use the API smoke-test instructions in the assistant response. Do not mark Qdrant or semantic retrieval verified until the user provides the actual output.

## Next increment

Implement hybrid rank fusion between SQLite FTS5 and Qdrant semantic candidates, then metadata filters, reranking, and a small retrieval benchmark. Treat embedding model or vector dimension changes as an index migration.


## First local test run and test-fixture correction (2026-12-15)

The user pulled commit `f1cdc70` and ran `python -m pytest -q`:

```text
1 failed, 16 passed, 1 warning in 0.31s
```

The only failure was `test_rejects_non_finite_values`. The test attempted to construct an HTTPX response with `json={"embeddings": [[float("nan")]]}`. HTTPX's JSON encoder rejects NaN while constructing the mock response, before the embedding adapter can inspect the returned vector. The adapter consequently surfaced its generic request error, so the test never reached the finite-value guard.

The user's `ollama show nomic-embed-text:latest` output independently confirmed:
- Architecture: `nomic-bert`
- Parameters: 137M
- Context length: 2048
- Embedding length: 768
- Quantization: F16
- Capability: embedding
- License shown by Ollama: Apache License 2.0

### Correction committed

Commit `9649cb001dbb440067126fdec997781d79c0ac0a` changes the test fixture to send raw JSON bytes containing `1e999`. This is valid JSON number syntax that Python's JSON parser converts to positive infinity, allowing the adapter's `math.isfinite` validation to be exercised without HTTPX's `json=` encoder rejecting the fixture first.

This is a test-fixture correction; no production adapter behavior was changed.

### Pending re-verification

- [x] Root cause identified from the traceback.
- [x] Test fixture corrected and committed.
- [ ] User must pull the correction and rerun `python -m pytest -q`.
- [ ] Live embedding probe against the local Ollama model is still pending.
- [ ] Do not claim Increment 4.1 tests pass until the user supplies the rerun output.


## User verification of Increment 4.2 (2026-12-15)

The user installed the `knowledge` extra and reported:

- `python -m pytest -q`: **20 passed, 1 warning in 0.62s**.
- The only warning is Starlette's deprecation notice for using `httpx` with `starlette.testclient`, recommending `httpx2`; it did not fail tests.
- Starting a second Uvicorn process on port 8765 returned `[Errno 98] Address already in use`. The existing server was still serving requests; the user successfully called both API endpoints, so this was a duplicate-server/port conflict rather than an application failure.
- `POST /knowledge/index/rebuild` returned `{"collection":"knowledge_chunks","total_chunks":3,"indexed_chunks":3,"vector_size":768}`.
- `GET /knowledge/search/semantic?q=Python%20tutorial` returned 3 chunks with provenance and vector scores (approximately 0.645–0.673).
- All returned document rows retained `verification_status: pending` and `license: review_required`; semantic similarity must not be confused with source/license verification.

Increment 4.2 is therefore verified in the user's local environment.

## Increment 4.3 — Hybrid retrieval

Added SQLite FTS5 + Qdrant semantic candidate fusion using Reciprocal Rank Fusion (RRF). The implementation preserves per-modality ranks, source labels, and the fused score. Unit tests cover overlap rewards, deterministic ordering, limit enforcement, and hybrid composition. User execution of the new test suite and endpoint remains pending.


## Increment 4.3 — first local verification and import fix (2026-12-15)

The user pulled the hybrid retrieval implementation and ran the test suite from the project virtual environment.

Initial result:

```text
1 failed, 23 passed, 1 warning in 0.66s
```

The failing test was `test_search_hybrid_combines_both_sources`. Pytest's monkeypatch could not resolve `backend.app.knowledge.indexing.search_knowledge` because `indexing.py` called that function without importing it. This also explains the hybrid endpoint's HTTP 500 at the code level; the Uvicorn traceback was not supplied, so the runtime exception itself has not been independently captured.

### Correction committed

Commit `78560f35ea5847ad74fb968d6b4e13a83b3e407b` imports `search_knowledge` from `backend.app.knowledge.ingestion` into `indexing.py`. The ingestion module does not depend on the indexing module, so this import does not introduce a circular dependency.

The user also confirmed that the project virtual environment is active and that `python -m pip install -e ".[dev,documents,knowledge]"` completed successfully. The setuptools license-table deprecation and editable-install warnings were non-fatal and are not part of the hybrid search defect.

### Re-verification required

- [x] Root cause identified from the failing test output and source inspection.
- [x] Missing import fixed and committed.
- [ ] User must pull the fix and rerun `python -m pytest -q`.
- [ ] User must retry `GET /knowledge/search/hybrid?q=Python%20tutorial`.
- [ ] Do not mark Increment 4.3 verified until both checks succeed.


## Increment 4.3 — successful local verification (2026-12-15)

The user pulled commit `856e718`, which includes the missing `search_knowledge` import correction, then reran the project test suite inside `.venv`.

Final test result:

```text
24 passed, 1 warning in 0.61s
```

The remaining warning is Starlette's deprecation notice about using `httpx` with `starlette.testclient` and its recommendation to install `httpx2`. It is non-fatal; no dependency change was made as part of this fix.

The user also verified both hybrid API queries against the running local API:

- `GET /knowledge/search/hybrid?q=Python%20tutorial` — HTTP 200, 3 results.
- `GET /knowledge/search/hybrid?q=Python%20list%20comprehension` — HTTP 200, 3 results.

The returned results include `retrieval_sources` with both `keyword` and `semantic`, the individual `keyword_rank` and `semantic_rank`, `rrf_score`, and `vector_score`. This confirms that SQLite FTS5 and Qdrant candidates are being fused and that provenance/rank metadata is returned.

### Increment 4.3 status

- [x] Missing import corrected.
- [x] Full test suite passes locally: 24 passed.
- [x] Hybrid endpoint verified for two queries: HTTP 200.
- [x] Verification evidence recorded in this experiment log.

The source metadata in these test results still reports `license: review_required` and `verification_status: pending`. Successful retrieval does not approve source licensing or establish content verification.

Increment 4.3 is verified in the user's local environment.
