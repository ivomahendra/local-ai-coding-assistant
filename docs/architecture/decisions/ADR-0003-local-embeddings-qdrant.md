# ADR-0003 — Local embeddings through Ollama

- Status: Accepted
- Date: 2026-12-15

## Context

Phase 3 now persists knowledge documents and chunks in SQLite and exposes keyword search through FTS5. Phase 4 needs semantic vectors while preserving the project's local-first and resource-conscious constraints.

The target laptop has 32 GB RAM and an NVIDIA MX330 with 2 GB VRAM. The local Ollama inventory already includes `nomic-embed-text:latest`. Downloading and running a separate Sentence Transformers/PyTorch stack would add substantial package and memory overhead and may compete with the coding model.

## Decision

1. Generate vectors through the local Ollama `POST /api/embed` endpoint using the configurable `OLLAMA_EMBEDDING_MODEL`, defaulting to `nomic-embed-text:latest`.
2. Keep the embedding adapter on the existing `httpx` dependency; do not add a hosted embedding API or a second ML runtime.
3. Use bounded batches (maximum 64 texts), finite numeric values, consistent vector dimensions, and explicit errors.
4. Keep SQLite as the source of truth for document/chunk metadata and FTS5. Qdrant will be a derived, rebuildable vector index, not the canonical document store.
5. Use Qdrant local persistent mode for the initial single-user deployment, avoiding a permanently running database service. Revisit server mode only if concurrent access, scale, or operational needs justify it.
6. Keep vector storage under the ignored local `data/` directory. Never commit embeddings, document content, model files, or the Qdrant database to GitHub.
7. Treat model changes as an index migration: vectors from different embedding models or dimensions must not be mixed in one collection.

## Qdrant implementation constraints

- Use one local Qdrant client/process for a given storage path; multiple backend workers must not share the same local path.
- Store only stable chunk/document identifiers and provenance fields in Qdrant payloads. Fetch canonical chunk text from SQLite after retrieval.
- Rebuild vectors in bounded batches (maximum 64) through the local Ollama embedding adapter.
- Reject vector dimension mismatches. Changing the embedding model or its dimensions requires a deliberate full index rebuild.
- The initial rebuild endpoint refreshes the derived collection destructively; avoid concurrent rebuilds or searches during that operation.

## Consequences

- Embedding inference stays local and uses the existing Ollama runtime.
- Vector indexing can be rebuilt from SQLite if the Qdrant directory is lost.
- Embedding model, vector dimension, and collection configuration must be recorded alongside the index.
- The first implementation is single-process/local; Qdrant local mode is not intended for multiple backend workers sharing the same path.
- Semantic retrieval is not complete until the Qdrant adapter, indexing/rebuild workflow, API, and retrieval tests are implemented and exercised locally.
