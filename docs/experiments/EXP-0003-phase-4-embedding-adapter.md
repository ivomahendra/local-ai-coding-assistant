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
- [ ] No live request has yet been made to the user's Ollama embedding model from the new adapter.
- [ ] Qdrant collection, vector backfill, semantic endpoint, and hybrid fusion are not implemented yet.

## Local verification steps

After pulling the latest `main`:

```bash
python -m pytest -q
ollama list
ollama show nomic-embed-text:latest
```

The model name can be overridden through `OLLAMA_EMBEDDING_MODEL`. Do not run embeddings on hosted services; this adapter is intentionally local-only.

## Next increment

Implement Qdrant local persistent collection management, deterministic point IDs, chunk backfill from SQLite, and semantic search. Then add hybrid rank fusion with FTS5 and run a live embedding smoke test. Treat embedding model or vector dimension changes as an index migration.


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
