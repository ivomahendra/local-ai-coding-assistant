# EXP-0002 — Phase 3 ingestion integration failure

## Context

The user synchronized the Phase 3 ingestion implementation from `main`, installed the project with `python -m pip install -e ".[dev,documents]"`, and ran `python -m pytest -q` on Python 3.14.

## Observed result

Test collection stopped with three import errors affecting:

- `tests/test_health.py`
- `tests/test_knowledge_catalog.py`
- `tests/test_knowledge_ingestion.py`

All three errors had the same root cause: Python raised `SyntaxError: unexpected character after line continuation character` at line 1 of `backend/app/knowledge/__init__.py`.

The file contained the two literal characters `\\n` after the package docstring instead of an actual newline. This was introduced while updating the package description through the GitHub file API.

## Root cause and correction

- Root cause: escaped newline text was committed as source code.
- Correction: replace the file with a valid one-line module docstring terminated by a real newline.
- Fix commit: `3a10b79639876ac455fe49c5d773759ebb2a9840`.

## Follow-up environment issue (2026-12-15)

After pulling commit `5bd3abb`, the user ran the commands from the repository directory but the shell resolved `python` to `/usr/bin/python`. That interpreter reported:

- `No module named pytest` when running `python -m pytest -q`.
- `No module named uvicorn` when starting the API with `python -m uvicorn ...`.
- The subsequent ingestion `curl` request could not connect because the API process had not started.

This is an environment/interpreter selection issue, not evidence of a Phase 3 source-code or endpoint failure. The repository defines core dependencies (including FastAPI and Uvicorn) and a `dev` extra (including pytest) in `pyproject.toml`.

### Recovery procedure

From the repository root, create and activate the project virtual environment, then install the required extras:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev,documents]"
```

Confirm that `python` resolves inside `.venv` before testing:

```bash
which python
python -m pytest -q
```

## Follow-up API smoke test (2026-12-15)

The user later activated `.venv`, installed the editable project successfully, and started Uvicorn successfully:

- Uvicorn bound to `127.0.0.1:8765`.
- Application startup completed.
- `POST /knowledge/ingestion/jobs` returned HTTP `202 Accepted`.
- API response created job `f0e99565-3a70-48e7-9e64-06ff23008254` for registered source `python-docs`, canonical URL `https://docs.python.org/3/`, initial status `queued`.

This confirms the local virtual-environment setup, API startup, and ingestion-job enqueue path. It does **not** yet confirm that background ingestion completed, a document/chunks were stored, or FTS search returns results. The final job status and search result are still pending.

## Verification status

- GitHub update accepted and returned the fix commit above.
- The earlier system-interpreter attempt did not reach test collection because pytest was absent from that interpreter.
- The API initially did not start because Uvicorn was absent from that interpreter.
- The user subsequently started the API successfully from `.venv` and received `202 Accepted` when enqueuing the Python documentation source.
- The current report does not include the post-venv pytest output; test-suite status is therefore **not yet confirmed**.
- Phase 3 remains **partially verified, not complete** until tests pass, the job reaches a terminal successful state, and local search retrieves the ingested content.
- The earlier 5 passing tests were from Phase 2, before the Phase 3 ingestion tests were added; they do not validate this integration.

## Follow-up

With the API still running, query the job status:

```bash
curl http://127.0.0.1:8765/knowledge/ingestion/jobs/f0e99565-3a70-48e7-9e64-06ff23008254
```

Poll if it remains `queued` or `running`. Once completed, run a relevant local knowledge search, for example:

```bash
curl --get http://127.0.0.1:8765/knowledge/search --data-urlencode "q=Python tutorial"
```

Also run `python -m pytest -q` from the activated `.venv` and record the actual output. Do not mark Phase 3 complete until both automated tests and the ingestion/search vertical slice are verified.
