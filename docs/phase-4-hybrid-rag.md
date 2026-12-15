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

## Not yet implemented

- Qdrant collection lifecycle and persistent vector adapter.
- Backfill/rebuild of vectors from SQLite chunks.
- Semantic search API and hybrid rank fusion.
- Metadata filters and retrieval evaluation.
- Runtime smoke test against the user's installed Ollama embedding model.

## Local setup for this increment

The adapter uses the already installed HTTPX dependency. The next Qdrant increment will require installing the `knowledge` extra:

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

The code and unit tests are committed, but have not been run in the user's local environment yet. Record the actual `python -m pytest -q` output and Ollama probe result in the experiment log before marking this increment verified.
