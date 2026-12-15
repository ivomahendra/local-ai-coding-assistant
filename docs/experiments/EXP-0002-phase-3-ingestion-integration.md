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

Only after the tests pass, start the API and verify ingestion/search. Do not mark Phase 3 as locally verified until the user reports the actual test result and a successful local ingestion/search.

## Verification status

- GitHub update accepted and returned the fix commit above.
- The latest local test attempt did not reach test collection because pytest was absent from the selected system interpreter.
- The API did not start because Uvicorn was absent from that interpreter.
- Phase 3 remains **not locally verified**.
- The earlier 5 passing tests were from Phase 2, before the Phase 3 ingestion tests were added; they do not validate this integration.

## Follow-up

After activating and installing into `.venv`, run:

```bash
python -m pytest -q
```

If tests pass, start the API and verify one registered source ingestion job plus a local FTS search. Record the actual job status and test count in the next experiment entry.
