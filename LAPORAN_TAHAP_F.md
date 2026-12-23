# LAPORAN TAHAP F — DOKUMENTASI DAN FINALISASI PROYEK TEXTRANK DETIKSPORT

## 1. Dokumentasi yang Diperbarui
- `README.md` diperbarui sepenuhnya agar menggunakan identitas **TextRank Summarization — DetikSport (Sports News Analytics Dashboard)** dengan penjelasan tujuan penelitian, metode TextRank, parameter penelitian (`SIMILARITY_THRESHOLD = 0.2`, `DAMPING_FACTOR = 0.85`, `MAX_ITERATIONS = 100`, `TOLERANCE = 1e-6`, `SUMMARY_RATIO = 0.20`, `MIN_SUMMARY_SENTENCES = 3`), sumber data DetikSport (termasuk keterangan bahwa CSV awal belum tersedia sehingga JSON `extracted_articles.json` menjadi sumber aktif), struktur folder, alur program 10 tahap, konfigurasi NLTK + fallback Sastrawi/regex, instalasi virtual environment, cara menjalankan Flask (`python app.py` pada `http://127.0.0.1:5000`), daftar halaman aplikasi, evaluasi ROUGE (`PROVISIONAL` dengan 10 referensi `pending`), keterbatasan penelitian, dan cara menjalankan pengujian.

## 2. File yang Dibuat dan Diubah
- **Backup sebelum perubahan**:
  - `backup/tahap_f_old_liputan6_tests/` — arsip 3 berkas uji khusus Liputan6 Kesehatan (`test_crawler.py`, `test_extraction.py`, `test_end_to_end_pipeline.py`).
  - `backup/tahap_f_old_tests/` — salinan 9 berkas uji sebelum diperbarui ke 10 artikel DetikSport.
- **File baru yang dibuat**:
  - `.gitignore` — mengecualikan `.venv/`, `venv/`, `__pycache__/`, `*.py[cod]`, `.pytest_cache/`, `.env`, dan `*.log`.
  - `LAPORAN_TAHAP_F.md` — laporan akhir Tahap F dan ringkasan proyek.
- **File yang diubah**:
  - `README.md` — dokumentasi lengkap proyek DetikSport.
  - `tests/test_graph.py`, `tests/test_pagerank.py`, `tests/test_reference_manager.py`, `tests/test_rouge_evaluator.py`, `tests/test_similarity.py`, `tests/test_summarization.py`, `tests/test_tfidf.py`, `tests/test_visualization.py`, `tests/test_flask_app.py` — diperbarui dari asumsi 5 artikel Liputan6 menjadi 10 artikel DetikSport dan 28 gambar visualisasi aktual.

## 3. Pengelompokan & Perbaikan Pengujian Lama (32 Kasus Uji Gagal)
1. **Diarsipkan sebagai arsip historis (`backup/tahap_f_old_liputan6_tests/`)** — 3 berkas uji yang secara eksklusif menguji HTML/URL Liputan6 Kesehatan dan sudah digantikan oleh `tests/test_detiksport_crawler_tahap_a.py` dan `tests/test_e2e_tahap_e.py`:
   - `test_crawler.py`
   - `test_extraction.py`
   - `test_end_to_end_pipeline.py`
2. **Diperbarui ke 10 artikel DetikSport & 28 visualisasi aktual** — 9 berkas uji modul inti & Flask:
   - `test_tfidf.py` (`10` artikel, `261` kalimat, `2` empty vector dari kalimat super-pendek, `259` non-empty)
   - `test_similarity.py` (`10` artikel, `261` kalimat, `3.522` pasangan)
   - `test_graph.py` (`10` artikel, `261` node, `3.522` edge awal, `209` edge lolos threshold `0.2`, `75` isolated node)
   - `test_pagerank.py` (`10` artikel, `261` node diskor)
   - `test_summarization.py` (`10` artikel, `261` kalimat sumber, `55` kalimat ringkasan)
   - `test_reference_manager.py` (`10` referensi status `pending`)
   - `test_rouge_evaluator.py` (status `provisional`, `article_count == 0`, serta penolakan teks referensi kosong)
   - `test_visualization.py` (`28` gambar PNG DetikSport)
   - `test_flask_app.py` (rute artikel ID `1`–`10`, `/crawling` batas 10 artikel, `/references` & `/evaluation`)

## 4. Hasil Seluruh Pengujian Terbaru
Perintah: `python -m pytest tests/ -v --tb=short`
- **Total terkumpul**: **108** pengujian
- **Lulus**: **107**
- **Dilewati (Skipped)**: **1** (`tests/test_database.py::test_live_mysql_connection_and_crud_smoke` — membutuhkan server MySQL live)
- **Gagal**: **0**
- **Durasi**: `76.98s`

## 5. Konfigurasi Environment
- **Python teruji**: `Python 3.14.5` (kompatibel Python 3.11+).
- **NLTK**: Korpus `stopwords` dan `punkt_tab` belum terpasang di environment lokal; kode otomatis memakai fallback Sastrawi & regex. Instruksi opsional pengunduhan korpus NLTK telah didokumentasikan di `README.md`.

## 6. Status README, `.gitignore`, Virtual Environment, dan Dependensi
- `README.md`: **Selesai & mutakhir** (identitas DetikSport, tidak ada klaim fiktif).
- `.gitignore`: **Tersedia** dan mencakup seluruh pola yang disyaratkan.
- Virtual environment & dependensi: Panduan `.venv` dan `pip install -r requirements.txt` tersedia di `README.md`; seluruh **13/13** paket di `requirements.txt` terverifikasi aktif.

## 7. Pemeriksaan Integritas Data & Pembersihan
- Direktori cache (`__pycache__/` dan `.pytest_cache/`) telah dibersihkan.
- Seluruh backup Tahap A–F, dataset, dan artefak penelitian tetap utuh.
- **SHA-256 sebelum dan sesudah Tahap F** untuk seluruh 12 berkas JSON utama (`extracted_articles.json`, `data/processed/*.json`, `data/output/*.json`, `reference_summaries_template.json`) **100% identik**.

| File | SHA-256 Sebelum & Sesudah | Status |
| :--- | :--- | :--- |
| `data/extracted/extracted_articles.json` | `71A92EF5972F283F913C86248FB164746A5A532547D897A148B22146289F5B6A` | Identik |
| `data/processed/article_sentences.json` | `32031F9CCC56E43071742D91529FB3C7DF8B648165F48E4857C54D633F8E3C1F` | Identik |
| `data/processed/graph_data.json` | `548FC296FC90A13E20A6B10781AD910B5B548E9FD63CA04C95E3E18772FD30EE` | Identik |
| `data/processed/graph_statistics.json` | `4A99ECF4CB516D0B25E308A3F4FAB1F3EF7EE358254EEFC75C6F559A9B20C002` | Identik |
| `data/processed/pagerank_scores.json` | `03D881BAEA89B73E87D8672AE4A632D03A4935C0C94500FB55178587E5E0C6CE` | Identik |
| `data/processed/processed_articles.json` | `2038512F4FB98781C91134F67A8B906622FFF59B250B27171FE9DEF5F57A31C8` | Identik |
| `data/processed/sentence_vectors.json` | `F8BDD9BE445C9380960535EBAFC55B1F1EEE4C7A5A8878AF9E65D0F56876F8CB` | Identik |
| `data/processed/similarity_scores.json` | `9E5C9EAC9419287618E0E234E4DC774EAB04C27BA7F8F75F4D462343C7FA4E62` | Identik |
| `data/output/crawl_activity_log.json` | `375B61519F5236B24605BAC5E34FAE78B375E3B61AFCB6BD2B8DF119E0B8AE23` | Identik |
| `data/output/rouge_evaluation.json` | `906A5499BF87BB6892A0BFF945BEA63DB209E373B92700E3459D2F8672F985C2` | Identik |
| `data/output/summaries.json` | `3D78B23C33FBAC782637A7A1B9F22771D3D5275E9BBA5152630E5994C84BB490` | Identik |
| `data/reference/reference_summaries_template.json` | `8CC656FFB035AFE09746907905DE6FEED06BA65E7CBFA47AA2CEE3EA1DBB016A` | Identik |

## 8. Kendala yang Tersisa & Ringkasan Akhir Proyek
- **Bagian yang Sudah Selesai (Tahap A–F)**:
  - Migrasi penuh crawler & ekstraktor ke DetikSport serta integrasi tombol **Mulai Crawling** Flask (Tahap A).
  - Perbaikan path portabel pada `main.py` dan validasi 10 artikel JSON (Tahap B).
  - Regenerasi dan sinkronisasi **28 gambar visualisasi** DetikSport pada `reports/figures/` dan galeri Flask (Tahap C).
  - Evaluasi teknis TextRank (`261` kalimat, `209` edge, `75` isolated node, `55` kalimat ringkasan) serta pengamanan alur ROUGE `PROVISIONAL` vs `FINAL` (Tahap D).
  - Pengujian menyeluruh 13 rute GET & endpoint POST Flask, keamanan, dan integritas SHA-256 (Tahap E).
  - Pembaruan `README.md`, `.gitignore`, pembersihan cache, dan pembaruan suite `pytest` (**107 passed, 1 skipped, 0 failed**) (Tahap F).
- **Keterbatasan yang Masih Ada**:
  1. 10 entri *Human Reference Summary* masih berstatus `pending`, sehingga skor ROUGE-1, ROUGE-2, dan ROUGE-L final belum dapat dihitung (tetap `PROVISIONAL`).
  2. Berkas CSV sumber mentah (`berita.csv`) belum tersedia di workspace sehingga sumber aktif adalah `data/extracted/extracted_articles.json`.
  3. Korpus NLTK `stopwords` dan `punkt_tab` belum terunduh di mesin ini (otomatis memakai fallback Sastrawi & regex).

## 9. Status Akhir Proyek
**Tahap F — Selesai. Seluruh rangkaian penyempurnaan Tahap A–F telah selesai dan proyek TextRank Summarization DetikSport siap didemonstrasikan.**
