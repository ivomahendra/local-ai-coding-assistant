# Programming Knowledge Catalog

## Tujuan

Katalog ini menjadi kontrak awal antara backend, proses akuisisi pengetahuan, dan RAG. Phase 2 hanya mengelola metadata kategori dan daftar sumber; tahap ini belum mengunduh, menyimpan, mem-parsing, atau mengindeks isi halaman.

## Komponen

- `backend/app/knowledge/schemas.py`: Pydantic schemas untuk kategori, sumber, dan metadata dokumen.
- `catalog.json`: taxonomy, deskripsi, prioritas akuisisi, dan status kategori.
- `sources.json`: daftar awal sumber dokumentasi dan referensi.
- `registry.py`: loader tervalidasi, cache proses, dan pemeriksaan ID/kategori duplikat atau tidak dikenal.
- `service.py`: operasi query read-only.

## API

| Method | Endpoint | Fungsi |
|---|---|---|
| GET | `/knowledge/categories` | Daftar kategori dan prioritas |
| GET | `/knowledge/sources` | Daftar sumber; filter opsional `category` dan `enabled_only` |
| GET | `/knowledge/sources/{source_id}` | Detail satu sumber |
| GET | `/knowledge/document-schema` | JSON Schema metadata dokumen |

Kategori yang tidak dikenal pada filter sumber menghasilkan HTTP 404. Sumber yang tidak dikenal juga menghasilkan HTTP 404.

## Kontrak metadata dokumen

Metadata mencakup identitas dokumen, judul, URL kanonis, sumber, domain, tipe sumber, kategori, teknologi/framework/versi, bahasa, tanggal publikasi/pengambilan/pembaruan, lisensi, tingkat kepercayaan, status verifikasi, hash konten, dan relasi dokumen induk.

Status verifikasi dimulai dari `pending`; dokumen tidak boleh dianggap tepercaya hanya karena terdaftar. Hash konten bersifat opsional sebelum konten berhasil diambil.

## Kebijakan sumber

1. Sumber primer (standar dan dokumentasi resmi) diprioritaskan.
2. Referensi sekunder boleh digunakan dengan validasi tambahan.
3. URL pada registry adalah titik awal, bukan bukti bahwa seluruh halaman di domain tersebut boleh disalin atau didistribusikan.
4. Lisensi seluruh sumber harus diperiksa pada tingkat konten sebelum penyimpanan atau redistribusi. Nilai lisensi yang belum dipastikan harus tetap `review_required`.
5. Catat versi dan tanggal pengambilan pada ingestion; jangan mengasumsikan dokumentasi selalu sesuai versi dependency workspace.
6. Konten web diperlakukan sebagai data tidak tepercaya dan tidak boleh mengubah instruksi sistem atau memicu eksekusi otomatis.
7. Source code workspace dan file sensitif pengguna tidak termasuk dalam katalog sumber publik.

## Batas Phase 2

Belum termasuk crawler, fetcher, parser HTML/Markdown/PDF, chunking, embedding, Qdrant, SQLite/FTS5, scheduler, quality scoring otomatis, atau pembaruan berkala. Komponen tersebut masuk Phase 3 dan Phase 4.
