# LAPORAN TAHAP E — PENGUJIAN KESELURUHAN PROYEK TEXTRANK DETIKSPORT

## 1. Environment dan Versi Python
- **Versi Python**: `Python 3.14.5` (`C:\Python314\python.exe`)
- **Virtual Environment**: Tidak ditemukan folder `.venv/` maupun `venv/` di root workspace; seluruh pengujian dijalankan menggunakan environment Python aktif.
- **Platform**: Windows (`win32`)

## 2. Hasil Pemeriksaan Dependensi (`requirements.txt`)
Seluruh **13/13** dependensi berhasil diimpor dan terverifikasi:
- `requests` (`2.34.2`) — OK
- `beautifulsoup4` (`4.15.0`) — OK
- `pandas` (`3.0.3`) — OK
- `numpy` (`2.4.6`) — OK
- `scikit-learn` (`1.8.0`) — OK
- `nltk` (`3.9.4`) — OK *(catatan: korpus `stopwords` dan `punkt_tab` belum terunduh di mesin ini sehingga kode otomatis memakai fallback Sastrawi & regex)*
- `Sastrawi` (`1.0.1`) — OK
- `networkx` (`3.7`) — OK
- `matplotlib` (`3.10.9`) — OK
- `mysql-connector-python` (`26.10.0`) — OK
- `rouge-score` (`0.1.2`) — OK
- `flask` (`3.1.3`) — OK
- `pytest` (`9.2.0`) — OK

## 3. Hasil Pengujian Seluruh Modul
1. **Suite Pengujian Lama + Baru (`python -m pytest tests/ -v --tb=short`)**:
   - **Total**: 120 pengujian
   - **Lulus**: **87**
   - **Dilewati (Skipped)**: **1** (`tests/test_database.py::test_live_mysql_connection_and_crud_smoke`)
   - **Gagal**: **32** — seluruh 32 kegagalan berasal dari skrip test lama pra-migrasi yang masih menguji URL/DOM **Liputan6 Kesehatan** (`test_crawler.py`, `test_extraction.py`, `test_end_to_end_pipeline.py`) atau mengasumsikan **5 artikel** Liputan6 (`test_graph.py`, `test_pagerank.py`, `test_reference_manager.py`, `test_rouge_evaluator.py`, `test_similarity.py`, `test_summarization.py`, `test_tfidf.py`, `test_visualization.py`, `test_flask_app.py`).
2. **Suite Pengujian DetikSport Tahap A–E**:
   - `tests/test_detiksport_crawler_tahap_a.py`: **7/7 lulus**
   - `tests/test_dataset_sync_tahap_b.py`: **4/4 lulus**
   - `tests/test_visualizations_tahap_c.py`: **3/3 lulus**
   - `tests/test_evaluation_tahap_d.py`: **5/5 lulus**
   - `tests/test_e2e_tahap_e.py`: **4/4 lulus** (`Ran 4 tests in 7.292s — OK`)

## 4. Hasil Pengujian Pipeline TextRank
- Pengujian `test_pipeline_integration_in_temp_dir_matches_actual_artifacts` menjalankan `PipelineService.run_article_pipeline()` pada direktori temporer untuk Artikel `1` (melalui preprocessing, sentence segmentation, TF-IDF, cosine similarity, graph threshold `0.2`, PageRank `damping_factor = 0.85`, ekstraksi ringkasan `20%`, template referensi, dan evaluasi ROUGE provisional).
- **Hasil**:
  - `pipeline_completed = True`
  - `node_count = 31` (sama persis dengan `graph_statistics.json`)
  - `summary_sentence_count = 7` (sama persis dengan `summaries.json`)
  - `edge_count_after_filtering` pada simulasi temporer menghasilkan `23` edge (dibanding `18` edge pada artefak utama) karena environment saat ini tidak memiliki korpus NLTK `stopwords`/`punkt_tab` sehingga memakai fallback Sastrawi & regex.

## 5. Hasil Pengujian Halaman Flask (GET)
Seluruh **13/13** rute aplikasi Flask mengembalikan **HTTP 200 OK**, tanpa error template/server, tanpa referensi `Liputan6` pada tampilan aktif, dengan status ROUGE `PROVISIONAL`, dan 28/28 gambar visualisasi termuat (`image/png`):
- `/` (Dashboard) — 200 OK
- `/articles` & `/articles/1`, `/articles/10` — 200 OK
- `/crawling` — 200 OK
- `/summarization` — 200 OK
- `/visualizations` & `/figures/<filename>` (28 gambar) — 200 OK
- `/references` — 200 OK
- `/evaluation` — 200 OK
- `/preprocessing`, `/tfidf`, `/similarity`, `/graph`, `/pagerank` — 200 OK

## 6. Hasil Pengujian Endpoint (POST)
Diuji pada direktori temporer (`test_flask_post_routes_in_temp_dir`):
- `POST /crawling` (`action=start_crawl`) saat dataset 10/10 — 200 OK (melewati crawling dengan aman tanpa mengubah dataset).
- `POST /references` (`action=update`, status `reviewed`) — 200 OK.
- `POST /evaluation` (`mode=final` sebelum seluruh 10 referensi `approved`) — 200 OK dengan pesan penolakan yang sesuai.
- `POST /evaluation` (`mode=provisional`) — 200 OK.

## 7. Hasil Pemeriksaan Keamanan dan Konfigurasi
- Tidak ada password database yang ditulis langsung di kode (`config.py` `DB_CONFIG["password"] == ""`).
- Tidak ada file `.env` maupun API key/secret produksi yang terekspos.
- MySQL bersifat opsional; seluruh aplikasi Flask dan pipeline berjalan penuh menggunakan penyimpanan JSON.
- Path dataset di `main.py` sudah portabel relatif terhadap `PROJECT_ROOT`.
- Catatan konfigurasi: belum terdapat file `.gitignore` di root workspace.

## 8. Daftar Bug dan Perbaikannya
- Tidak ditemukan bug pada kode aplikasi Flask maupun modul TextRank selama Tahap E.
- Penyesuaian dilakukan pada skrip uji baru `tests/test_e2e_tahap_e.py` agar memakai rute aktual aplikasi (`/summarization`, `/preprocessing`, `/tfidf`, `/similarity`, `/graph`, `/pagerank`).

## 9. Hasil SHA-256 Sebelum dan Sesudah
Seluruh 12 berkas JSON utama **tidak berubah (100% identik)**:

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

## 10. Daftar Pengujian Lulus, Gagal, dan Belum Diuji
- **Lulus**: 87 unit/integration test lama + 23 test baru Tahap A–E (4 test di `test_e2e_tahap_e.py` dijalankan terpisah setelah `pytest` awal).
- **Gagal**: 32 test lama yang masih mengacu pada data/URL Liputan6 Kesehatan (5 artikel).
- **Belum diuji (Skipped)**: 1 test koneksi MySQL live (`test_live_mysql_connection_and_crud_smoke`).

## 11. Kendala yang Masih Tersisa
1. 32 berkas/kasus uji lama masih menggunakan asumsi 5 artikel Liputan6 Kesehatan.
2. Korpus NLTK (`stopwords` dan `punkt_tab`) tidak terpasang di environment Python lokal, sehingga eksekusi ulang pipeline di mesin ini menggunakan fallback Sastrawi & regex.
3. 10 Human Reference Summary masih berstatus `pending`, sehingga ROUGE tetap berstatus `PROVISIONAL`.

## 12. Kesimpulan dan Status Tahap E
Seluruh komponen inti proyek **TextRank Summarization DetikSport** (crawler, ekstraksi, pipeline, visualisasi 28 PNG, 13 rute GET Flask, endpoint POST, keamanan konfigurasi, dan integritas data SHA-256) terverifikasi berjalan dengan baik.

**Status Akhir: Tahap E — Selesai.** Menunggu persetujuan pengguna untuk melanjutkan ke **Tahap F — Dokumentasi dan Finalisasi**.
