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

## Verification status

- GitHub update accepted and returned the fix commit above.
- Local pytest has **not yet been rerun** after the correction.
- Do not mark Phase 3 as locally verified until the user pulls the fix and reports a complete passing test run.
- The earlier 5 passing tests were from Phase 2, before the Phase 3 ingestion tests were added; they do not validate this integration.

## Follow-up

After syncing, run:

```bash
git pull --ff-only origin main
python -m pytest -q
```

If tests pass, start the API and verify one registered source ingestion job plus a local FTS search. Record the actual job status and test count in the next experiment entry.
