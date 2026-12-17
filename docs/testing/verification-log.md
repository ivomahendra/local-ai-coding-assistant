# Verification Log — Local AI Coding Assistant

Catatan kronologis hasil pengujian dan eksperimen. Kegagalan dipertahankan sebagai bagian dari engineering history; jangan menghapusnya ketika hasil akhir sudah lulus.

## Konvensi pencatatan

Setiap entri idealnya berisi tanggal dan commit yang diuji; environment dan command; expected vs actual result; status (PASS / FAIL / BLOCKED / WARNING); diagnosis/root cause; perubahan korektif dan commit; hasil pengujian ulang; serta risiko atau pekerjaan tersisa.

**Sumber bukti:** output terminal yang dikirim pengguna, hasil CI, atau hasil tool yang benar-benar dijalankan. Jangan mengarang output. Bedakan unit test, integration test, runtime smoke test, dan penilaian kualitas retrieval.

## Ringkasan status

| Area | Bukti terakhir | Status |
|---|---|---|
| Phase 3 ingestion + FTS5 | 10 passed; ingestion job completed; 3 chunks ditemukan | Verified |
| Phase 4.1 Ollama embeddings | 17 passed; live probe 2 vectors, dimensi 768, semua finite | Verified |
| Phase 4.2 Qdrant + semantic search | 20 passed; rebuild 3/3 chunks; semantic endpoint 3 results | Verified |
| Phase 4.3 Hybrid RRF | 24 passed; dua hybrid query HTTP 200 | Verified |
| Phase 4.4 metadata filtering | Implementasi + regression tests committed; belum dijalankan pengguna | Verification pending |

## Phase 3 — Initial Knowledge Acquisition

### Local verification — 2026-12-15

**Automated tests**
- Command: python -m pytest -q
- Result: **10 passed, 1 warning in 0.20s**.

**Ingestion API**
- POST /knowledge/ingestion/jobs dengan source_id python-docs mengembalikan HTTP 202.
- Job ID: f0e99565-3a70-48e7-9e64-06ff23008254.
- Job selesai dan menghasilkan document ID 4e3dd136499dfbc912d351bcce343123475e1ffd1704d2f2059904ab4fbc5682.
- GET /knowledge/search?q=Python%20tutorial mengembalikan 3 chunks.

**Interpretasi dan caveat**
- Sumber adalah dokumentasi resmi Python, tetapi record masih menunjukkan license review_required dan verification_status pending.
- Trust label primary bukan pengganti license review atau verification.
- Recursive crawling, robots-aware acquisition, dan quality verification belum dibuktikan.

## Phase 4.1 — Local Ollama embedding adapter

### Test-fixture failure and correction — 2026-12-13

- Initial result: **1 failed, 16 passed, 1 warning in 0.31s**.
- Failing test: test_rejects_non_finite_values.
- Root cause: HTTPX json encoder menolak NaN saat membangun mock response; adapter tidak pernah menerima payload untuk menguji math.isfinite.
- Correction: fixture memakai raw JSON bytes berisi 1e999, yang diparse Python menjadi infinity. Production adapter tidak diubah.
- Correction commit: 9649cb001dbb440067126fdec997781d79c0ac0a.

### Successful rerun and live probe — 2026-12-13

- Automated tests: **17 passed, 1 warning in 0.23s**.
- Live Ollama probe: 2 embeddings; vector dimension 768; all values finite.
- ollama show nomic-embed-text:latest: nomic-bert, 137M parameters, context 2048, embedding dimension 768, F16, embedding capability; Ollama reported Apache 2.0.
- Status: adapter behavior verified locally.

## Phase 4.2 — Qdrant persistence and semantic retrieval

### Local verification — 2026-12-15

- Dependency installation: python -m pip install -e ".[dev,documents,knowledge]" completed.
- Automated tests: **20 passed, 1 warning in 0.62s**.
- POST /knowledge/index/rebuild response: collection knowledge_chunks, total chunks 3, indexed chunks 3, vector size 768.
- GET /knowledge/search/semantic?q=Python%20tutorial: 3 results, vector scores approximately 0.645–0.673.
- SQLite remained canonical for content and provenance; Qdrant was the derived vector index.
- Result metadata continued to report verification_status pending and license review_required.

### Operational note — duplicate server attempt

- A second Uvicorn process on port 8765 failed with [Errno 98] Address already in use.
- Diagnosis: an existing API server was already listening; subsequent API requests succeeded.
- This was a process/port collision, not evidence of an application defect. Reuse the running server or stop it before starting another process.

## Phase 4.3 — Hybrid RRF retrieval

### Initial failure — 2026-12-15

- Commit under test: cb637bd.
- First test invocation outside the project virtual environment used /usr/bin/python and returned No module named pytest. This was an interpreter/environment selection issue, not a project test failure.
- After activating .venv, test result: **1 failed, 23 passed, 1 warning in 0.66s**.
- Failing test: test_search_hybrid_combines_both_sources.
- Root cause from test traceback: indexing.py referenced search_knowledge without importing it from ingestion. The monkeypatch could not resolve the missing module attribute.
- The hybrid endpoint also returned HTTP 500 before the correction. The Uvicorn traceback was not captured; the missing import was identified from source/test evidence and is the code-level defect corrected.
- Reinstallation of editable extras completed successfully; setuptools license-table and editable-install warnings were non-fatal and unrelated.

### Correction

- Added missing search_knowledge import in backend/app/knowledge/indexing.py.
- Fix commit: 78560f35ea5847ad74fb968d6b4e13a83b3e407b.
- User pulled subsequent main commit 856e718, which included the fix and updated experiment documentation.

### Successful re-verification — 2026-12-15

- Command: python -m pytest -q inside .venv.
- Result: **24 passed, 1 warning in 0.61s**.
- API smoke test GET /knowledge/search/hybrid?q=Python%20tutorial: HTTP 200, 3 results.
- API smoke test GET /knowledge/search/hybrid?q=Python%20list%20comprehension: HTTP 200, 3 results.
- Results include retrieval_sources containing both keyword and semantic, keyword_rank, semantic_rank, rrf_score, and vector_score.
- Status: Phase 4.3 verified locally.

### Outstanding warning

Starlette emits a deprecation warning because starlette.testclient is used with httpx, recommending httpx2. Tests pass. No dependency migration was made; assess compatibility in a dedicated maintenance change rather than mixing it into the RRF fix.

### Retrieval quality limitation

The test corpus contains only three chunks from the Python documentation landing page. Hybrid search returning three results and HTTP 200 proves integration/fusion behavior, not that the most relevant passage for a specific programming concept is retrieved. A curated corpus and relevance labels are required for Recall@k, MRR/nDCG, and sufficiency evaluation.

## Rules for future entries

- Append new results; do not rewrite history to hide failed runs.
- If a failure was caused by command/environment usage, record it separately from code defects.
- Do not mark a feature verified based only on unit tests when a local runtime smoke test is required.
- Never include secrets, tokens, raw private logs, personal data, or full unfiltered diagnostic dumps.
- Link each substantial entry to the experiment document, source commit, and relevant test files when available.


## Phase 4.4 — Metadata filtering

### Implementation record — 2026-12-17

**Status: implemented on GitHub; local test and runtime verification pending.**

Changes committed:
- Added `backend/app/knowledge/filters.py` with a shared exact-match filter model.
- Added query parameters to keyword, semantic, and hybrid search routes: source ID/domain, source type, category, technology, language, version, license, trust level, and verification status.
- Registry-backed attributes resolve to source IDs; they are not inferred from arbitrary page text.
- Added an additive SQLite migration for nullable document version metadata. Registered source version is copied to newly ingested documents when explicitly provided.
- Added filterable provenance payload fields to Qdrant and source-ID restrictions; SQLite rechecks predicates after vector candidate hydration.
- Added regression tests for keyword filters, catalog filters, version, source domain, hybrid filter parity, and Qdrant payload filtering.

**Operational requirement:** the existing Qdrant collection predates the new metadata payload. After pulling, run `POST /knowledge/index/rebuild` once before testing filtered semantic/hybrid search. This rebuild refreshes only the derived vector collection; canonical SQLite chunks/documents remain intact. Run it without concurrent searches or multiple API workers sharing the local Qdrant path.

**Verification not yet claimed:**
- No pytest result has been supplied for this increment.
- No API smoke-test output has been supplied for filtered keyword/semantic/hybrid routes.
- Increment 4.4 remains verification pending until those checks pass.

**Known metadata limitation:** version remains null unless explicitly set on a registered source; the system does not guess a version from a URL or content. License status and content verification status remain independent fields.
