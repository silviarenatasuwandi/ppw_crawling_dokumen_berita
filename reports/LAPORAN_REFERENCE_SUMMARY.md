# Laporan Tahap 12 — Persiapan dan Pengisian Human Reference Summary

## 1. Tujuan Reference Summary

Menyediakan template terstruktur, pedoman penulisan, mekanisme validasi, dan penyimpanan **Human Reference Summary** (*gold standard* berbasis penilaian manusia) untuk 5 artikel aktual Liputan6 Kesehatan, agar evaluasi otomatis **ROUGE-1, ROUGE-2, dan ROUGE-L** pada tahap berikutnya dapat dijalankan secara objektif tanpa menyalin hasil ringkasan sistem TextRank.

## 2. Sumber Artikel

Seluruh entri dipetakan langsung ke 5 artikel asli hasil ekstraksi Tahap 4 pada [data/extracted/extracted_articles.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/extracted/extracted_articles.json) dan terpisah sepenuhnya dari [data/output/summaries.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/output/summaries.json):

| `article_id` | Judul Artikel | Jumlah Kalimat Reference | `annotator` | `annotation_status` |
| --- | --- | ---: | --- | --- |
| `8355494` | Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan | 5 | `""` | `pending` |
| `8355219` | 7 Selebritas yang Terbuka soal Pengalaman Hidup dengan Gangguan Bipolar | 5 | `""` | `pending` |
| `8355375` | 6 Manfaat Menonton Ulang Serial Favorit untuk Kesehatan Mental | 5 | `""` | `pending` |
| `8355321` | Black Mold Adalah Jamur di Dinding Rumah, Kenali Gejala dan Bahayanya | 5 | `""` | `pending` |
| `8355297` | Mantan Sudah Punya Pacar Baru? Ini 4 Cara agar Cepat Move On | 5 | `""` | `pending` |

## 3. File yang Dibuat atau Diubah

- [config.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/config.py): Penambahan `REFERENCE_DATA_DIR = "data/reference"`.
- [src/summarization/reference_manager.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/src/summarization/reference_manager.py): Implementasi `ReferenceSummaryManager` (termasuk opsi `require_non_empty` pada `validate_references()`).
- [data/reference/reference_summaries_template.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/reference/reference_summaries_template.json): Telah diisi 5 *draft Human Reference Summary* yang disediakan pengguna melalui `ReferenceSummaryManager.update_annotation()`, dengan `reference_sentence_count = 5` per artikel, `annotator = ""`, dan `annotation_status = "pending"`.
- [reports/TEMPLATE_REFERENCE_SUMMARY.md](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/TEMPLATE_REFERENCE_SUMMARY.md): Dokumen anotasi Markdown dengan isi lengkap kelima artikel asli.
- [tests/test_reference_manager.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/tests/test_reference_manager.py): Pengujian unit dan validasi pengisian 5 *reference summary* aktual.
- [reports/LAPORAN_REFERENCE_SUMMARY.md](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/LAPORAN_REFERENCE_SUMMARY.md): Laporan hasil Tahap 12.

## 4. Struktur Template JSON

Setiap elemen pada `references` di [data/reference/reference_summaries_template.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/reference/reference_summaries_template.json) memuat:
- `article_id`, `title`, `source_url`
- `reference_summary` (berisi teks 5 kalimat hasil anotasi manusia)
- `reference_sentence_count` (`5` pada seluruh artikel, sesuai `count_sentences()`)
- `annotator` (`""`, tidak dikarang)
- `annotation_status` (`"pending"`, tidak diubah otomatis ke `"approved"`)
- `notes` (`"Draft Human Reference Summary telah diisi; menunggu peninjauan dan persetujuan manusia."`)

## 5. Pedoman Anotasi Manusia

1. Baca artikel asli secara keseluruhan di [reports/TEMPLATE_REFERENCE_SUMMARY.md](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/TEMPLATE_REFERENCE_SUMMARY.md).
2. Identifikasi topik utama, fakta paling penting, informasi pendukung relevan, serta kesimpulan/pesan utama artikel.
3. Susun kembali ringkasan menggunakan bahasa sendiri tanpa menyalin hasil TextRank.
4. Jangan menambahkan informasi atau fakta di luar isi artikel asli.
5. Hindari detail kecil yang tidak relevan dengan topik utama dan pastikan ringkasan dapat dipahami secara mandiri.
6. Panjang ringkasan diusahakan sebanding dengan ringkasan sistem (~20% jumlah kalimat) tanpa mengorbankan keutuhan makna.
7. Periksa ulang fakta dan konteks sebelum mengubah status anotasi ke `reviewed` atau `approved` via `ReferenceSummaryManager.update_annotation()`.

## 6. Hasil Validasi Pengisian Reference Summary

Validasi melalui `ReferenceSummaryManager.validate_references(..., source_articles=sources, expected_count=5, require_non_empty=True)`:
- `total_articles = 5`
- `filled_count = 5` (tidak ada `reference_summary` yang kosong)
- `status_counts = {"pending": 5, "reviewed": 0, "approved": 0}`
- `approved_count = 0`
- `ready_for_rouge = False` (status tetap `pending` dan belum disetujui ke `approved`)
- `all_ids_valid = True`, `no_duplicates = True`
- Seluruh `reference_sentence_count` tepat `5` dan berbeda dari ringkasan sistem di [data/output/summaries.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/output/summaries.json).

## 7. Hasil Pengujian Unit dan Regresi

Perintah: `C:\Users\ASUS\AppData\Local\Programs\Python\Python311\python.exe -m pytest -v -rs tests/test_reference_manager.py tests/test_summarization.py tests/test_pagerank.py tests/test_graph.py tests/test_similarity.py tests/test_tfidf.py tests/test_sentence_splitter.py tests/test_preprocessing.py tests/test_extraction.py tests/test_crawler.py tests/test_database.py`

- `tests/test_reference_manager.py`: **4 passed** (pembuatan template & default kosong, validasi 5 draft reference summary aktual terisi `5` kalimat berstatus `pending` dan terpisah dari `summaries.json`, penolakan ID/status/isi kosong/jumlah kalimat tidak valid, serta pembaruan satu anotasi tanpa menghapus artikel lain).
- **Total regresi seluruh modul**: **77 passed, 1 skipped** (`test_live_mysql_connection_and_crud_smoke` dilewati karena `DB_CONFIG["password"]` belum diisi) dalam `3.33s`.

## 8. Status Kelengkapan Anotasi Saat Ini

- **Pengisian teks**: `5/5` artikel telah terisi masing-masing `5` kalimat.
- **Status persetujuan**: `pending` (`0/5` `approved`) — menunggu peninjauan dan persetujuan manusia (`annotation_status = "approved"`) sebelum tahap evaluasi ROUGE dijalankan.
