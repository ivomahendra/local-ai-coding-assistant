# EXP-0002 — Phase 3 ingestion integration failure and recovery

## Context

The user synchronized the Phase 3 ingestion implementation from `main`, installed the project with `python -m pip install -e ".[dev,documents]"`, and exercised the API and test suite on Python 3.14 in the project virtual environment.

## Initial failure: package syntax

Test collection initially stopped with three import errors affecting:

- `tests/test_health.py`
- `tests/test_knowledge_catalog.py`
- `tests/test_knowledge_ingestion.py`

All three errors had the same root cause: Python raised `SyntaxError: unexpected character after line continuation character` at line 1 of `backend/app/knowledge/__init__.py`.

The file contained the two literal characters `\\n` after the package docstring instead of an actual newline. This was introduced while updating the package description through the GitHub file API.

### Root cause and correction

- Root cause: escaped newline text was committed as source code.
- Correction: replace the file with a valid one-line module docstring terminated by a real newline.
- Fix commit: `3a10b79639876ac455fe49c5d773759ebb2a9840`.

## Environment/interpreter issue (2026-12-15)

After pulling commit `5bd3abb`, the user initially ran commands with the system interpreter `/usr/bin/python`, which did not have pytest or uvicorn installed. The API consequently did not start, and the first ingestion request could not connect.

This was an environment/interpreter selection issue, not evidence of an application endpoint failure. The user recovered by creating and activating `.venv` and installing the project extras:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev,documents]"
```

## Successful API and ingestion/search smoke test (2026-12-15)

From the activated project virtual environment, the user successfully started the API:

```bash
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8765 --reload
```

Observed:
- Uvicorn listened on `127.0.0.1:8765`.
- Application startup completed.
- `POST /knowledge/ingestion/jobs` returned HTTP `202 Accepted`.
- The created job was `f0e99565-3a70-48e7-9e64-06ff23008254`, source `python-docs`, canonical URL `https://docs.python.org/3/`.

The subsequent status request returned:
- Job status: `completed`.
- Error: `null`.
- Document ID: `4e3dd136499dfbc912d351bcce343123475e1ffd1704d2f2059904ab4fbc5682`.

The user then searched with `GET /knowledge/search?q=Python tutorial`. The endpoint returned 3 matching chunks, all associated with the ingested document ID above. The returned content included the Python documentation landing page, its tutorial entry, documentation sections, and licensing information.

This confirms the local vertical slice from registered source selection through job enqueue, fetch/parse, document/chunk persistence, and FTS5 keyword retrieval for this smoke-test source.

## Automated test result (2026-12-15)

The user ran `python -m pytest -q` from the activated `.venv` and reported:

```text
10 passed, 1 warning in 0.20s
```

The warning is a `StarletteDeprecationWarning` emitted by `fastapi/testclient.py`: using `httpx` with `starlette.testclient` is deprecated and the warning recommends installing `httpx2`. Tests passed; this is a dependency/test-client compatibility maintenance item, not a test failure.

## Verification status

- [x] Project virtual environment and editable install with `[dev,documents]`.
- [x] API starts and completes application startup.
- [x] Ingestion API accepts a registered source and returns HTTP 202.
- [x] Background ingestion reaches `completed` with no reported error.
- [x] A document ID is persisted and returned by the job status endpoint.
- [x] FTS5 search returns 3 chunks for the ingested document.
- [x] Automated suite: 10 passed.
- [ ] Resolve or deliberately pin/document the Starlette test-client deprecation warning.
- [ ] Review source-version policy: the fetched landing page identifies itself as Python 3.15.3, while the user's local runtime is Python 3.14.10. Decide whether source catalog entries should target the current stable docs, a pinned Python documentation version, or retain version metadata explicitly.
- [ ] Review why the returned search records currently show `verification_status: pending`; define what evidence or workflow changes that status to verified.

**Phase 3 initial ingestion + local keyword-search vertical slice: smoke-tested successfully.** This does not mean the entire future RAG platform is complete: vector embeddings, semantic retrieval, recursive crawling, automated source/version validation, OCR, and Auto Browser discovery remain outside this implementation.

## Follow-up engineering notes

1. Add a documented source-version policy and preserve the fetched documentation version in provenance metadata.
2. Define explicit source/document verification semantics; successful fetching and parsing alone should not silently imply technical or licensing verification.
3. Review the Starlette/httpx deprecation warning and choose a compatible test-client dependency strategy.
4. Continue with the next planned RAG increment only after preserving this smoke-test evidence in the repository.
