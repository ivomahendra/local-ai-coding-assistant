# Implementation Plan — Local AI Coding Assistant

Dokumen ini adalah roadmap operasional. README menjelaskan visi dan arsitektur; dokumen ini mengatur urutan pengerjaan, dependensi, deliverable, dan kriteria keluar fase.

## Aturan status

- **Planned**: belum dikerjakan.
- **In progress**: sedang diimplementasikan; belum boleh dianggap selesai.
- **Implemented**: kode tersedia, tetapi bukti runtime/pengujian mungkin belum lengkap.
- **Verified**: kriteria pengujian fase dipenuhi dan bukti dicatat di verification log.
- **Deferred**: sengaja ditunda dengan alasan yang dicatat.

Fase hanya boleh menjadi Verified jika automated tests yang relevan lulus, smoke/integration test yang sesuai berhasil, dokumentasi diperbarui, dan risiko tersisa dinyatakan. Jangan menyamakan unit-test pass dengan validasi kualitas produk.

## Roadmap utama

| Phase | Nama | Status | Hasil utama / kriteria keluar |
|---|---|---|---|
| 0 | Project Foundation | Implemented | Repo, struktur, konfigurasi, aturan keamanan dan dokumentasi dasar tersedia. |
| 1 | Ollama Model Manager & Benchmark | Planned | Inventaris, adapter, routing, tool calling, benchmark model pada perangkat target. |
| 2 | Programming Knowledge Catalog | Implemented | Taxonomy, metadata/schema, registry sumber dan API katalog. Administrasi verifikasi lanjutan masih diperlukan. |
| 3 | Initial Knowledge Acquisition | Verified | Bounded ingestion, parsing, deduplication, SQLite persistence, FTS5 search; job dan pencarian lokal berhasil. Recursive crawling dan quality verification tetap backlog. |
| 4 | RAG Engine | In progress — increment 4.3 verified; 4.4 implemented, verification pending | Embedding Ollama, Qdrant persistence, semantic search, hybrid RRF. Lanjutkan filter, reranking, sufficiency evaluator, benchmark retrieval. |
| 5 | Auto Browser On-Demand | Planned | Research multi-sumber yang dibatasi, pemeriksaan versi/kualitas/lisensi, ingestion ulang, cache dan prompt-injection defense. |
| 6 | Project Context Engine | Planned | Workspace scan aman, ignore/sensitive-file rules, bahasa/dependency/symbol detection, cross-file context. |
| 7 | Coding Agent Core | Planned | Task planning, model routing, tool permissions, file patch, terminal, test/debug loop, approval/audit. |
| 8 | VS Code Extension | Planned | Chat, workspace context, progress, diff approval, test/log viewer, preview. |
| 9 | Website Builder Agent | Planned | Requirement/design planning, multi-file generation, responsive/browser/visual testing, repair loop. |
| 10 | Quality, Maintenance & Improvement | Planned | Regression/security, knowledge freshness, solution validation, benchmark terhadap baseline. |

## Urutan increment berikutnya

### Phase 4 — RAG Engine

| Increment | Deliverable | Status | Exit criteria |
|---|---|---|---|
| 4.1 | Local Ollama embedding adapter | Verified | Validasi input/output, dimensi 768, live probe Ollama dan unit tests. |
| 4.2 | Qdrant persistence + semantic retrieval | Verified | Rebuild index, hydrate canonical content dari SQLite, semantic endpoint, integration tests. |
| 4.3 | Hybrid retrieval via Reciprocal Rank Fusion | Verified | FTS5 + Qdrant, deterministic fusion, rank/provenance fields, 24 tests pass, dua query API HTTP 200. |
| 4.4 | Metadata filtering | Implemented — verification pending | Filter aman dan teruji untuk source/domain, technology/language/version, source type, license/verification status; keyword dan semantic/hybrid behavior konsisten. |
| 4.5 | Reranking | Planned | Candidate rerank terukur; model/resource budget sesuai laptop; fallback dan timeout. |
| 4.6 | Retrieval sufficiency evaluator | Planned | Evaluator memutuskan cukup/tidak cukup berdasarkan evidence, threshold, dan coverage; tidak mengarang kepastian. |
| 4.7 | Curated retrieval benchmark | Planned | Dataset query, expected relevant chunks, metrics (Recall@k, MRR/nDCG), baseline dan regression report. |

Metadata filter dikerjakan sebelum reranking agar kandidat yang tidak layak dapat dikeluarkan lebih awal. Evaluator sufficiency dibangun setelah output retrieval/reranking stabil. Benchmark dimulai dengan dataset kecil sejak awal increment 4.4, lalu diperluas pada 4.7.

### Setelah Phase 4

1. Phase 5 Auto Browser: hanya aktif saat evidence RAG tidak cukup; hasil web dianggap untrusted hingga provenance, versi, kualitas dan lisensinya ditinjau.
2. Phase 6 Project Context: workspace indexing wajib menghormati gitignore, exclusion list, secret scanning, dan persetujuan.
3. Phase 7 Coding Agent: mulai dari read-only plan, lalu patch/diff, baru execution dengan permission gates.
4. Phase 8 VS Code: integrasi setelah API dan task lifecycle stabil.
5. Phase 9 Website Builder: bangun sebagai workflow agent di atas Coding Agent, bukan sistem terpisah yang menggandakan tool.
6. Phase 10 Quality: regression, security, resource profiling, model comparison dan benchmark end-to-end.

## Quality gates lintas fase

- Test unit untuk fungsi murni dan validasi input.
- Integration/API test untuk alur antarkomponen.
- Smoke test runtime lokal untuk dependency eksternal seperti Ollama/Qdrant.
- Regression test atas bug yang pernah ditemukan.
- Catat exact command, environment penting, hasil, warning, dan commit.
- Kegagalan awal dan perbaikannya tidak dihapus dari riwayat.
- Jangan commit raw diagnostic data, database, model weights, secrets, atau data workspace.
- Untuk perubahan yang belum diuji pengguna, tandai implemented — verification pending, bukan Verified.

## Siklus kerja setiap increment

1. Periksa GitHub main dan perubahan terbaru.
2. Tetapkan scope kecil dan acceptance criteria.
3. Implementasi dengan tests.
4. Jalankan pemeriksaan yang dapat dilakukan; bedakan test yang dijalankan assistant dari yang dijalankan pengguna.
5. Minta pengguna menjalankan tes lokal yang memerlukan hardware/runtime miliknya.
6. Diagnosis dari output aktual; catat kegagalan dan penyebab.
7. Perbaiki, rerun, lalu catat bukti final.
8. Update roadmap, experiment log, dan README bila status berubah.
9. Commit ke GitHub, fetch kembali, verifikasi isi dan SHA.
10. Pengguna pull ke clone lokal dan konfirmasi sinkronisasi.

## Status terakhir

Per 2026-12-17, Phase 4.3 terverifikasi lokal: 24 automated tests passed (1 non-fatal Starlette/httpx deprecation warning) dan dua query hybrid mengembalikan HTTP 200. Phase 4.4 metadata filtering telah diimplementasikan pada GitHub; pengujian lokal dan API smoke test oleh pengguna masih menunggu. Rincian ada di verification log.
