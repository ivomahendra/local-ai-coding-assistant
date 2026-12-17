# Local AI Coding Assistant

> Dokumen arah proyek, arsitektur, dan roadmap pengembangan  
> Status: Implementasi bertahap — Phase 4.3 terverifikasi; Phase 4.4 menunggu verifikasi lokal  
> Bahasa: Indonesia  
> Target: Linux lokal, VS Code, Ollama

## 1. Visi Proyek

Membangun **AI Coding Assistant lokal** yang terintegrasi dengan Visual Studio Code dan mampu membantu pekerjaan software engineering secara menyeluruh: memahami proyek, mencari pengetahuan pemrograman, merencanakan perubahan, menulis dan mengedit kode, menjalankan aplikasi, menguji hasil, memperbaiki kesalahan, serta mengevaluasi kualitas akhir.

Sistem ditargetkan agar hasil kerjanya kompetitif dalam praktik dengan baseline model lokal kelas besar seperti DeepSeek-R1 32B pada kumpulan tugas coding yang relevan. Ini adalah sasaran evaluasi, bukan klaim bahwa model kecil menyamai model 32B untuk semua tugas.

Keunggulan sistem dibangun melalui model lokal Ollama, RAG dengan pengetahuan fundamental, Auto Browser untuk riset, pemahaman workspace, autonomous coding agent, dan quality gate berbasis hasil nyata.

## 2. Tujuan Utama

1. Menyediakan asisten coding lokal di VS Code.
2. Menggunakan RAG sebagai jalur pengetahuan utama.
3. Mengisi RAG dengan materi fundamental sebelum Coding Agent digunakan.
4. Mengaktifkan riset otomatis ketika RAG tidak memiliki materi yang cukup.
5. Menerima sumber pengetahuan berkualitas dengan pemeriksaan kredibilitas, versi, atribusi, dan lisensi.
6. Membangun Autonomous Coding Agent untuk tugas lintas file dengan kontrol keamanan.
7. Menyediakan Website Builder Agent untuk website modern dengan kualitas visual tinggi.
8. Mengukur hasil secara objektif terhadap baseline DeepSeek-R1 32B.

## 3. Prinsip Desain dan Keamanan

### Lokal dan privat
- Inferensi utama berjalan melalui Ollama lokal.
- Backend dan basis pengetahuan berjalan lokal.
- Internet digunakan Auto Browser untuk riset dokumentasi atau kebutuhan yang diminta.
- Source code proyek tidak dikirim ke layanan eksternal tanpa persetujuan eksplisit.

### RAG dan kemampuan model
RAG menyediakan pengetahuan, dokumentasi, contoh, dan konteks proyek. RAG tidak otomatis meningkatkan kapasitas penalaran intrinsik model. Pemilihan model tetap penting untuk masalah kompleks.

### Kualitas terukur
- Jangan mengklaim kode sempurna.
- Validasi melalui build, test, pemeriksaan keamanan, dan evaluasi visual bila relevan.
- Solution Memory hanya menyimpan solusi yang disetujui atau tervalidasi.
- Perubahan workspace harus dapat ditinjau melalui diff dan persetujuan sesuai kebijakan.

### Secure by default
- Kecualikan .env, token, password, private key, credential, dan file sensitif dari indexing secara default.
- Perlakukan konten web sebagai data tidak tepercaya, bukan instruksi sistem.
- Jangan mengeksekusi kode dari hasil pencarian web secara otomatis.
- Batasi akses terminal, filesystem, browser, dan jaringan.
- Gunakan sandbox/workspace terisolasi untuk eksekusi berisiko.

## 4. Profil Perangkat Target

| Komponen | Spesifikasi |
|---|---|
| CPU | Intel Core i7-1165G7, 4 core / 8 thread |
| RAM | 32 GB |
| GPU | NVIDIA GeForce MX330, VRAM 2 GB |
| iGPU | Intel Iris Xe |
| OS | Arch Linux |
| Desktop | Wayland / KDE Plasma |
| Runtime | Ollama |
| Backend GPU yang tersedia | Vulkan |

Implikasi: VRAM 2 GB tidak cukup untuk menampung model coding besar sepenuhnya. Model dipilih dengan mempertimbangkan RAM, CPU, context length, token speed, suhu, dan stabilitas. Hindari menjalankan beberapa model besar bersamaan. Ukur GPU offload aktual, jangan mengasumsikan selalu mempercepat.

## 5. Strategi Model Lokal

Kandidat untuk diuji, bukan keputusan final sebelum benchmark:

| Kandidat | Peran yang diuji |
|---|---|
| Qwen3.5 9B | Analisis, perencanaan, coding umum |
| Qwen2.5-Coder 7B | Spesialis coding dan implementasi |
| Gemma 4 E4B | Alternatif coding dan agentic workflow |
| DeepSeek-R1 32B | Baseline pembanding, bukan target wajib dijalankan di laptop |

Model yang tersedia pada catatan awal: `qwen3.5:9b`.

Pemilihan final berdasarkan akurasi, tool calling, instruction following, edit multi-file, build/test, token speed, waktu penyelesaian, penggunaan RAM/VRAM, suhu, dan stabilitas. Model Router dapat memilih model berbeda untuk tugas berbeda. Jangan menambah model tanpa bukti manfaat benchmark.

## 6. Arsitektur Tingkat Tinggi

```text
VS Code Extension
  Chat · Explain · Generate · Debug · Refactor · Diff · Preview
          |
Local Backend (FastAPI)
  Session · Permissions · Task Orchestration
          |
Intent Analyzer & Model Router
          |
Project Context Engine
  Files · Symbols · Dependencies · Git State
          |
RAG Retrieval Engine
  Hybrid Search · Filters · Reranking
       /                         \
Knowledge sufficient       Knowledge insufficient
       |                         |
       |                 Auto Browser Research
       |                 Search · Read · Verify
       |                 Parse · Version · Save
       |                         |
       +------> Programming Knowledge Store / Index
                          |
                    Ollama Runtime
                          |
                    Coding Agent
             Plan → Edit → Execute → Test
                   → Debug → Review
                          |
                     Quality Gates
             Build · Tests · Security · Visual
                          |
               Verified Result & Solution Memory
```

## 7. Komponen dan Tanggung Jawab

### VS Code Extension
Chat, selected code/workspace context, rencana dan status agent, diff review, persetujuan tindakan sensitif, test/log viewer, browser preview, serta perintah Explain, Generate, Debug, Refactor, Ask Project, dan Save Knowledge. Teknologi: TypeScript dan VS Code Extension API.

### Local Backend
API lokal, sesi, task, izin, antrean, orkestrasi RAG, browser research, Ollama, coding tools, logging, dan evaluasi. Teknologi: Python + FastAPI.

### Ollama Model Manager dan Model Router
Inventarisasi model, pemilihan model berdasarkan jenis/kompleksitas tugas, eksekusi bergantian untuk menghemat RAM, pengukuran latensi/resource, dan fallback bila model gagal atau tidak mendukung tool calling.

### Project Context Engine
Pemetaan workspace, pembacaan file relevan, deteksi bahasa/framework/dependency/versi, parsing simbol, serta kepatuhan pada .gitignore dan pengecualian file sensitif.

### RAG Retrieval Engine
Vector search dan full-text search, filter bahasa/framework/versi/jenis sumber, reranking, evaluasi kecukupan, serta penyertaan metadata dan sumber ke konteks model.

### Auto Browser Research Engine
Mengubah kebutuhan menjadi query, mencari beberapa sumber, membaca halaman relevan, mengekstrak konten seperlunya, memeriksa versi/tanggal/kredibilitas/lisensi, deduplikasi, chunking, indexing, dan mengembalikan hasil ke RAG. Prioritas: dokumentasi resmi, repository/contoh resmi, dokumentasi vendor/library, tutorial berkualitas, engineering blog, Stack Overflow dan komunitas dengan validasi tambahan. Tidak ada sumber yang otomatis tepercaya.

### Knowledge Quality Evaluator
Memeriksa kredibilitas, relevansi, versi, metadata, duplikasi, freshness, lisensi, konsistensi lintas sumber, dan kualitas contoh kode. Dokumen yang belum terverifikasi harus diberi label.

### Autonomous Coding Agent
Siklus kerja: Understand Request → Inspect Workspace → Retrieve Knowledge → Research Missing Knowledge (if needed) → Create Plan → Generate/Edit Files → Run Build and Tests → Inspect Errors → Fix and Retest → Review Diff and Security → Present Result for Approval.

Agent menangani perubahan lintas file dengan batas izin yang jelas dan diff yang dapat ditinjau.

### Website Builder Agent
Menerjemahkan deskripsi menjadi website modern; mendukung HTML/CSS/JavaScript/TypeScript dan framework modern; membuat layout desktop/tablet/mobile; design system konsisten; local preview; pengujian Playwright; screenshot dan evaluasi visual; perbaikan visual/fungsional berulang. Target visual: **High**. Target operasional: **Autonomous Agent**, dengan persetujuan untuk tindakan berisiko.

## 8. Struktur Koleksi RAG

| Collection | Konten |
|---|---|
| `programming_fundamentals` | Dasar pemrograman, algoritma, struktur data, OOP |
| `language_docs` | Python, JavaScript, TypeScript, bahasa lain |
| `frontend_knowledge` | HTML, CSS, React, Next.js, Vue, Angular |
| `backend_knowledge` | API, server, autentikasi, backend frameworks |
| `database_knowledge` | SQL, PostgreSQL, SQLite, Redis |
| `framework_docs` | Dokumentasi framework dan library |
| `software_architecture` | Design patterns, SOLID, clean architecture |
| `ui_ux_knowledge` | UI/UX, design systems, visual design |
| `testing_knowledge` | Unit, integration, browser, visual testing |
| `devops_knowledge` | Git, Docker, CI/CD, deployment |
| `project_memory` | Konteks proyek pengguna |
| `solution_memory` | Bug dan solusi tervalidasi |

Koleksi dapat disesuaikan berdasarkan pengukuran retrieval. Hindari fragmentasi berlebihan; metadata dan filter dapat memisahkan topik.

### Metadata minimum
`document_id`, `title`, `canonical_url`, `source_domain`, `source_type`, `technology`, `framework`, `version`, `language`, `published_at`, `retrieved_at`, `updated_at`, `license`, `trust_score`, `verification_status`, `content_hash`, `chunk_index`, `parent_document_id`.

## 9. Initial Knowledge Acquisition

Sebelum Coding Agent digunakan, kumpulkan materi fundamental secara bertahap:
1. Programming fundamentals.
2. Algorithms and data structures.
3. HTML, CSS, JavaScript, TypeScript.
4. Browser APIs dan DOM.
5. Frontend frameworks.
6. Backend development dan REST APIs.
7. Database dan data modeling.
8. Software architecture dan design patterns.
9. Git dan software development workflow.
10. Testing dan debugging.
11. Security fundamentals.
12. UI/UX, responsive design, accessibility.
13. Build tools dan package managers.
14. Docker, CI/CD, dan deployment.

Proses harus memiliki batas ukuran/jumlah dokumen, progress yang dapat dilanjutkan, deduplikasi, metadata sumber/versi, status proses, dan prioritas materi yang berguna bagi website builder dan coding assistant.

## 10. On-Demand Knowledge Acquisition

Ketika retrieval tidak mencukupi:
1. Buat query sesuai kebutuhan, framework, dan versi.
2. Cari sumber dari beberapa domain berkualitas.
3. Prioritaskan sumber resmi dan primer.
4. Ambil konten relevan.
5. Validasi versi dan konsistensi.
6. Nilai kredibilitas dan lisensi.
7. Simpan dokumen dan metadata.
8. Index dan lakukan retrieval ulang.
9. Berikan sumber kepada Coding Agent.
10. Catat apakah pengetahuan baru membantu tugas.

Sistem membutuhkan batas waktu/halaman, cache, retry terbatas, deteksi loop, penanganan HTTP error dan halaman dinamis, kepatuhan robots.txt/ketentuan situs, proteksi prompt injection, dan fail-safe bila sumber tidak dapat diverifikasi.

## 11. Teknologi yang Direncanakan

| Area | Pilihan awal |
|---|---|
| VS Code Extension | TypeScript, VS Code Extension API |
| Backend | Python, FastAPI |
| Local LLM | Ollama |
| Vector database | Qdrant |
| Metadata database | SQLite |
| Full-text search | SQLite FTS5 |
| Code parsing | Tree-sitter |
| Browser automation | Playwright |
| Embeddings | Model embedding lokal yang diuji |
| Reranking | Cross-encoder lokal yang diuji |
| Frontend testing | Playwright, Vitest sesuai stack |
| Version control | Git |

Perubahan teknologi harus disertai alasan, dampak, dan catatan keputusan arsitektur.

## 12. Benchmark dan Evaluasi

DeepSeek-R1 32B menjadi baseline pembanding. Gunakan tugas, spesifikasi, file awal, dan kriteria penerimaan yang sama.

Kategori: membuat fungsi/modul, membuat website, aplikasi multi-file, bug fixing, penambahan fitur, refactoring, penggunaan API/framework sesuai versi, layout responsif, tool calling, dan debugging melalui test/log.

| Dimensi | Bobot |
|---|---:|
| Ketepatan fungsi | 25% |
| Build dan automated tests | 25% |
| Arsitektur dan kualitas kode | 20% |
| Visual dan responsivitas | 20% |
| Efisiensi dan stabilitas | 10% |

Target eksperimen awal: 85–90% skor baseline pada kumpulan tugas yang ditentukan. Ini target, bukan jaminan. Catat waktu penyelesaian, iterasi agent, kegagalan tool, token/detik, RAM/VRAM, suhu, stabilitas, jumlah test lulus, dan koreksi manual.

## 13. Roadmap Pengembangan

Roadmap rinci, urutan increment, dependensi, dan kriteria keluar tiap fase dipelihara di [`docs/roadmap/implementation-plan.md`](docs/roadmap/implementation-plan.md). Riwayat pengujian, termasuk kegagalan, diagnosis, koreksi, dan hasil pengujian ulang, dicatat di [`docs/testing/verification-log.md`](docs/testing/verification-log.md). Jangan menandai item selesai hanya karena kode sudah dibuat; status harus didukung bukti pengujian.

### Phase 0 — Project Foundation
- [ ] Buat repository GitHub.
- [ ] Tambahkan README dan aturan kerja.
- [ ] Siapkan struktur direktori.
- [ ] Siapkan konfigurasi lokal dan .gitignore.
- [ ] Catat environment dan dependency.

### Phase 1 — Ollama Model Manager & Benchmark
- [ ] Inventarisasi model lokal.
- [ ] Buat wrapper API Ollama.
- [ ] Ukur model yang tersedia.
- [ ] Uji kandidat coding model.
- [ ] Uji tool calling dan structured output.
- [ ] Buat benchmark dan laporan.
- [ ] Tetapkan model utama dan fallback.

### Phase 2 — Programming Knowledge Catalog
- [x] Definisikan taxonomy dan katalog kategori yang dapat dibaca program.
- [x] Definisikan metadata dan JSON Schema dokumen pengetahuan.
- [x] Buat registri awal sumber dokumentasi fundamental.
- [x] Sediakan API read-only untuk kategori, daftar/detail sumber, dan skema dokumen.
- [x] Tetapkan status lisensi awal sebagai perlu pemeriksaan sebelum pengambilan/redistribusi.
- [ ] Tambahkan administrasi sumber dan status verifikasi setelah ingestion pipeline tersedia.

### Phase 3 — Initial Knowledge Acquisition
- [x] Buat persisted ingestion queue untuk sumber katalog (satu landing page per job).
- [x] Implementasikan bounded HTTPS fetcher untuk host sumber terdaftar.
- [x] Implementasikan HTML/plain text/Markdown parser dan PDF parser opsional.
- [x] Implementasikan content hashing, deduplikasi per sumber/URL, dan chunking.
- [x] Simpan metadata, provenance, chunks, dan status job ke SQLite lokal.
- [x] Sediakan pencarian lokal awal melalui SQLite FTS5.
- [ ] Recursive crawling, robots-aware research, dan quality verification tetap menjadi pekerjaan lanjutan.
### Phase 4 — RAG Engine
- [x] Implementasikan adapter embedding lokal melalui Ollama `/api/embed` dengan batch dan validasi dimensi.
- [x] Integrasikan Qdrant local persistent mode sebagai indeks vektor yang dapat dibangun ulang.
- [x] Pertahankan SQLite sebagai metadata store dan FTS5 sebagai jalur keyword search.
- [x] Implementasikan backfill/indexing chunk dan semantic search API.
- [x] Implementasikan hybrid rank fusion antara FTS5 dan Qdrant menggunakan RRF.
- [x] Implementasikan metadata filtering (Phase 4.4; verifikasi lokal menunggu; [catatan eksperimen](docs/experiments/EXP-0004-phase-4-metadata-filtering.md)).
- [ ] Implementasikan reranking.
- [ ] Implementasikan retrieval sufficiency evaluator.
- [ ] Buat retrieval benchmark.

### Phase 5 — Auto Browser On-Demand
- [ ] Deteksi materi yang tidak tersedia.
- [ ] Buat query generation dan multi-source research.
- [ ] Implementasikan version, quality, dan license checks.
- [ ] Simpan/index pengetahuan baru dan retrieval ulang.
- [ ] Tambahkan cache dan batas riset.

### Phase 6 — Project Context Engine
- [ ] Workspace scanner.
- [ ] .gitignore dan sensitive-file exclusion.
- [ ] Language/framework detection.
- [ ] Dependency/version detection.
- [ ] Tree-sitter symbol indexing.
- [ ] Cross-file context retrieval.

### Phase 7 — Coding Agent Core
- [ ] Task analyzer dan model router.
- [ ] Planning engine dan tool calling.
- [ ] File read/write dengan izin.
- [ ] Patch/diff generation.
- [ ] Terminal execution dengan izin.
- [ ] Build/test orchestration.
- [ ] Debugging loop.
- [ ] Approval dan audit log.

### Phase 8 — VS Code Extension
- [ ] Chat panel dan workspace context.
- [ ] Explain/generate/debug/refactor.
- [ ] Plan dan progress display.
- [ ] Diff approval.
- [ ] Test/log viewer.
- [ ] Local preview integration.

### Phase 9 — Website Builder Agent
- [ ] Requirement analyzer dan design planner.
- [ ] Component/pattern retrieval.
- [ ] Multi-file website generation.
- [ ] Responsive dan browser interaction testing.
- [ ] Screenshot capture dan visual evaluation.
- [ ] Automated visual/function repair.
- [ ] Export project assets.

### Phase 10 — Quality, Maintenance & Improvement
- [ ] Knowledge update manager.
- [ ] Stale-document detection.
- [ ] Solution memory validation.
- [ ] RAG performance evaluation.
- [ ] Agent regression tests dan security review.
- [ ] Benchmark ulang terhadap baseline.
- [ ] Dokumentasikan keputusan dan perubahan arsitektur.

## 14. Definition of Done

Fitur tidak selesai hanya karena kodenya dibuat. Setiap fitur harus memiliki implementasi yang dapat dijalankan, error handling, logging, test relevan, dokumentasi, pemeriksaan keamanan, bukti pengujian, dan status roadmap terbaru.

Untuk agent: tool harus memiliki skema dan izin jelas; perubahan file dapat ditinjau; tindakan berisiko memerlukan persetujuan; agent dapat berhenti aman saat batas iterasi/waktu tercapai.

## 15. Aturan Kerja Pengembangan

1. Ikuti roadmap, tetapi jangan biarkan eksperimen non-kritis menghambat implementasi aplikasi.
2. Prioritaskan vertical slice yang dapat dijalankan dari awal hingga akhir.
3. Jangan mengimplementasikan banyak komponen besar sekaligus.
4. Gunakan pengujian terarah untuk jalur kritis dan regresi; jangan menuntut pengujian menyeluruh atau optimasi sempurna sebelum melanjutkan.
5. Jadikan batas operasional dapat dikonfigurasi dan gunakan nilai default yang praktis. Contoh: batas default 500 dapat dinaikkan menjadi 750 bila 500 terlalu membatasi pekerjaan.
6. Bedakan default yang dapat disesuaikan dari batas keselamatan maksimum. Batas output, context, retry, dan iterasi boleh dilonggarkan dengan alasan yang jelas; timeout, cancellation, permission checks, hard ceiling, dan perlindungan resource tetap wajib.
7. Time-box eksperimen. Setelah blocker cukup dipahami untuk memilih implementasi yang aman, catat hasil dan lanjutkan pembangunan.
9. Catat risiko yang belum selesai dan tunda optimasi yang tidak memblokir fitur.
10. Jangan mengganti teknologi inti tanpa alasan teknis.
11. Catat keputusan arsitektur penting dalam ADR.
12. Pisahkan konfigurasi, secret, data pengguna, dan source code.
13. Jangan memasukkan source code atau credential sensitif ke RAG.
14. Jangan menyimpan jawaban model sebagai pengetahuan tervalidasi tanpa pemeriksaan.
15. Prioritaskan dokumentasi sesuai versi dependency.
16. Perbarui README, roadmap, dan status implementasi setiap milestone.

## 16. Struktur Repository yang Disarankan

Struktur ini adalah target bertahap; direktori dibuat saat fase terkait dimulai.

```text
local-ai-coding-assistant/
├── README.md
├── LICENSE
├── .gitignore
├── .env.example
├── docs/
│   ├── architecture/
│   │   ├── system-overview.md
│   │   └── decisions/
│   ├── roadmap/
│   │   └── milestones.md
│   ├── benchmarks/
│   └── security/
├── apps/
│   └── vscode-extension/
├── backend/
│   ├── api/
│   ├── core/
│   ├── agents/
│   ├── model_manager/
│   ├── project_context/
│   ├── rag/
│   ├── research/
│   ├── evaluation/
│   └── tools/
├── knowledge/
│   ├── catalog/
│   ├── source_registry/
│   └── policies/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── agent/
│   └── benchmarks/
├── scripts/
└── data/                 # lokal, tidak di-commit
```

Jangan commit database Qdrant, cache, hasil crawling masif, model Ollama, credential, log privat, atau data workspace pengguna ke GitHub.

## 17. Status Proyek Terkini

Status berikut berdasarkan implementasi repository dan hasil pengujian lokal yang dilaporkan pengguna pada 2026-12-15. Rincian bukti dan kegagalan terdahulu ada di verification log.

| Komponen | Status |
|---|---|
| Visi dan sasaran | Dirumuskan |
| Target perangkat | Teridentifikasi |
| Kandidat model | Perlu benchmark |
| RAG Engine | Phase 4.3 terverifikasi; Phase 4.4 metadata filtering diimplementasikan, menunggu verifikasi lokal |
| Knowledge Catalog & Source Registry | Implementasi tersedia dan diuji lokal oleh pengguna |
| Initial Knowledge Acquisition | Vertical slice ingestion + FTS5 berhasil diuji lokal; lihat verification log |
| Auto Browser | Belum dimulai |
| Coding Agent | Belum dimulai |
| VS Code Extension | Belum dimulai |
| Website Builder Agent | Belum dimulai |
| Benchmark DeepSeek-R1 32B | Belum dijalankan |

## 18. Prinsip Akhir

Proyek ini bukan sekadar chatbot yang menghasilkan potongan kode. Tujuannya adalah membangun **sistem rekayasa perangkat lunak lokal yang bekerja terstruktur, menggunakan pengetahuan yang dapat ditelusuri, menguji hasil pekerjaannya, dan belajar dari solusi tervalidasi**.

Setiap pengembangan harus mendukung kualitas, akurasi, keamanan, efisiensi, atau pengalaman coding. Jika tidak, implementasinya perlu dievaluasi kembali.

---

**Dokumen ini adalah sumber arah utama proyek.** Perbarui status, roadmap, dan keputusan arsitektur setiap kali milestone selesai atau arah teknis berubah.
