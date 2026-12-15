# Phase 3 — Initial Knowledge Acquisition

## Scope of this increment

This milestone introduces a runnable, bounded ingestion vertical slice:

1. An API caller selects a source by its registered `source_id`; arbitrary URLs are never accepted.
2. A persisted job is created in the local SQLite database.
3. A background task fetches the source's registered HTTPS landing page.
4. The fetcher restricts requests to the registered host, rejects non-public DNS answers, disables environment proxies, does not follow cross-host redirects, applies a 5 MiB response ceiling, and accepts only HTML, XHTML, plain text, Markdown, or PDF.
5. HTML/text is parsed with the Python standard library. PDF parsing is optional via the `documents` extra and has a 100-page ceiling.
6. Content is normalized, hashed, chunked, and stored with source provenance in SQLite.
7. SQLite FTS5 indexes chunks for local keyword search.
8. Job state and concise errors survive process restarts.

## API

- `POST /knowledge/ingestion/jobs` — body: `{"source_id":"python-docs"}`; returns HTTP 202 and a job record.
- `GET /knowledge/ingestion/jobs` — list recent jobs.
- `GET /knowledge/ingestion/jobs/{job_id}` — inspect one job.
- `GET /knowledge/search?q=python%20list` — search locally indexed chunks.

The API fetches one registered landing page per job. It does not recursively crawl links, perform web search, embed vectors, or claim that retrieved material is verified.

## Local setup

Base ingestion and HTML/text parsing use existing project dependencies and the Python standard library. Install optional PDF support with:

```bash
python -m pip install -e ".[documents,dev]"
```

The default database is `data/assistant.sqlite3`, which is local runtime data and must not be committed.

## Safety and limitations

- Only enabled catalog sources can be queued; callers cannot supply a URL.
- Requests are HTTPS-only, restricted to the registered hostname and public DNS answers, with redirects revalidated and restricted to that same host.
- Environment proxy settings are ignored. Request timeout and response size are bounded.
- The DNS check is a defense-in-depth check, not a complete network sandbox against every DNS rebinding or compromised upstream scenario. Keep the backend bound to loopback and use OS/network egress controls for stronger isolation.
- Source HTML is treated as untrusted data. Scripts and common non-content elements are excluded; no retrieved code is executed.
- `review_required` license metadata is preserved; this implementation does not grant redistribution rights. Indexed material remains local. Review each source's terms and robots policy before broad automated acquisition or redistribution.
- Dynamic JavaScript-heavy pages may yield limited text. The initial parser is intentionally static and bounded.
- PDF support is optional and limited to text extraction; scanned PDFs need OCR, which is not included.
- SQLite FTS5 is the initial searchable store. Embeddings, Qdrant, reranking, recursive crawling, robots-aware crawling, and multi-source research belong to later increments.

## Verification

The automated tests cover HTML extraction, chunk bounds, empty input, and SQLite FTS5 initialization. A successful test run does not prove external source fetches are available from every network. Verify ingestion on the local machine with the commands in the README and inspect the resulting job status.
