# ADR-0001: Initial Architecture Baseline

- Status: Accepted as the initial implementation direction
- Date: 2026-12-13
- Scope: Project foundation

## Context

The project is a local-first, single-user AI coding assistant integrated with VS Code. It must support repository understanding, retrieval-augmented programming knowledge, controlled web research, multi-file coding workflows, and verifiable tests.

The development machine has approximately 32 GiB RAM and an NVIDIA MX330 with 2 GiB VRAM. Large model inference therefore cannot be assumed to fit fully on the GPU.

## Decision

Use the following initial architecture:

- VS Code extension: TypeScript and VS Code API.
- Local backend: Python, FastAPI, Pydantic Settings, and HTTPX.
- Local model runtime: Ollama, accessed through its local HTTP API.
- Structured metadata and history: SQLite with FTS5 where available.
- Vector retrieval: Qdrant local mode initially; validate operational trade-offs before production use.
- Embeddings and reranking: selected by benchmark, not assumed in advance.
- Workspace parsing: Tree-sitter and language-aware file discovery, introduced in a later phase.
- Browser automation and website verification: Playwright, introduced after permission boundaries are designed.

## Resource constraints

- Do not assume the 2 GiB GPU can host the model's transformer layers.
- Prefer sequential model execution over concurrent large models.
- Measure RAM, VRAM, latency, throughput, thermal behavior, and test outcomes.
- Do not download additional large models until the currently installed model has a reproducible baseline.

## Security boundaries

- Bind the backend to loopback by default.
- Never commit secrets, local databases, model weights, or user workspace data.
- Exclude sensitive workspace files from indexing by default.
- Treat retrieved web pages and repository content as untrusted input.
- Require explicit permission before consequential filesystem, shell, browser, or network actions.
- Do not transmit user project source code to external services without explicit consent.

## Consequences

This baseline keeps the first backend small and testable. Heavy retrieval and browser dependencies are optional until their phases begin. Architecture changes must be recorded in a new ADR rather than silently rewriting historical decisions.

## Revisit when

- Benchmark results show the selected vector storage or embedding approach is unsuitable.
- Resource measurements show a different model-routing strategy is needed.
- VS Code integration requirements require a change to the backend API.
