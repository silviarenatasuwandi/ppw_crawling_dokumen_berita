# LAPORAN TAHAP C — SINKRONISASI VISUALISASI DETIKSPORT

## 1. File yang Diperiksa
- `services/visualization_service.py`
- `visualization/generate_visualizations.py`
- `visualization/pipeline_visualizer.py`
- `visualization/tfidf_visualizer.py`
- `visualization/rouge_visualizer.py`
- `routes/visualizations.py`
- `routes/dashboard.py`
- `templates/visualizations/index.html`
- `reports/figures/*.png`
- `data/extracted/extracted_articles.json`
- `data/processed/graph_statistics.json`, `similarity_scores.json`, `sentence_vectors.json`, `pagerank_scores.json`, `processed_articles.json`, `article_sentences.json`, `graph_data.json`
- `data/output/summaries.json`, `rouge_evaluation.json`

## 2. Backup, File yang Dibuat, dan File yang Diubah
- **Backup visualisasi & modul lama**: `backup/tahap_c_visualization/` (berisi 18 gambar PNG Liputan6 lama dari `reports/figures/`, serta salinan `services/visualization_service.py`, `visualization/pipeline_visualizer.py`, `visualization/tfidf_visualizer.py`, dan `visualization/rouge_visualizer.py`).
- **File yang diubah**:
  - `services/visualization_service.py` — mengganti katalog statis Liputan6 (`8355*`) menjadi katalog dinamis berbasis artefak JSON DetikSport aktual (`article_id` `"1"`–`"10"`, judul DetikSport, serta statistik node/edge/isolated aktual dari `graph_statistics.json`).
  - `visualization/pipeline_visualizer.py` — memperbarui label dan judul diagram dari Liputan6 Kesehatan menjadi DetikSport.
  - `visualization/tfidf_visualizer.py` — memperbarui judul grafik menjadi DetikSport.
  - `visualization/rouge_visualizer.py` — memperbarui judul grafik menjadi DetikSport dan menambahkan panel status resmi (`_plot_pending_rouge_figure`) saat `per_article_results`/`macro_average` masih kosong (`PROVISIONAL` / menunggu Human Reference Summary) tanpa mengarang skor ROUGE.
- **File baru yang dibuat**:
  - 28 berkas PNG hasil regenerasi pada `reports/figures/`.
  - `tests/test_visualizations_tahap_c.py` — pengujian validasi sumber data, statistik, bebas referensi Liputan6, ketersediaan seluruh gambar, serta endpoint Flask `/` dan `/visualizations`.
  - `LAPORAN_TAHAP_C.md` — laporan hasil Tahap C.

## 3. Daftar Visualisasi yang Diperbarui (28 Gambar PNG)
1. `01_pipeline_textrank.png` (Pipeline)
2. `02_tfidf_top_terms_per_article.png` (TF-IDF)
3. `03_tfidf_distribution_and_features.png` (TF-IDF)
4. `04_similarity_heatmap_1.png` s.d. `04_similarity_heatmap_10.png` (10 gambar — Cosine Similarity per artikel DetikSport ID `1`–`10`)
5. `05_graph_similarity_1.png` s.d. `05_graph_similarity_10.png` (10 gambar — Graph TextRank per artikel DetikSport ID `1`–`10`)
6. `06_pagerank_top10_per_article.png` (PageRank)
7. `07_summarization_comparison.png` (Summarization)
8. `08_summarization_text_comparison.png` (Summarization)
9. `09_rouge_per_article_metrics.png` (Evaluasi ROUGE — panel status PROVISIONAL)
10. `10_rouge_macro_average.png` (Evaluasi ROUGE — panel status PROVISIONAL)

## 4. Sumber Data Setiap Grafik
| Kategori / Berkas | Sumber JSON Aktual |
| :--- | :--- |
| `01_pipeline_textrank.png` | `extracted_articles.json`, `processed_articles.json`, `article_sentences.json`, `sentence_vectors.json`, `similarity_scores.json`, `graph_statistics.json`, `pagerank_scores.json`, `summaries.json`, `rouge_evaluation.json` |
| `02_tfidf_*.png`, `03_tfidf_*.png` | `data/processed/sentence_vectors.json` |
| `04_similarity_heatmap_1..10.png` | `data/processed/similarity_scores.json` |
| `05_graph_similarity_1..10.png` | `data/processed/graph_data.json`, `data/processed/pagerank_scores.json`, `data/processed/graph_statistics.json` |
| `06_pagerank_top10_per_article.png` | `data/processed/pagerank_scores.json` |
| `07_summarization_*.png`, `08_summarization_*.png` | `data/output/summaries.json`, `data/processed/processed_articles.json` |
| `09_rouge_*.png`, `10_rouge_*.png` | `data/output/rouge_evaluation.json` |

## 5. Hasil Validasi Statistik
- Jumlah artikel pada katalog dan grafik: **10 artikel DetikSport** (`1`–`10`).
- Statistik keseluruhan pada `graph_statistics.json` (`261` node, `3.522` pasangan similarity, `209` edge lolos threshold `0.2`, `75` isolated node) serta statistik per artikel pada `per_article_statistics` terverifikasi cocok 100% dengan deskripsi yang ditampilkan oleh `VisualizationService`.
- Tidak ditemukan lagi kata `liputan6`, `kesehatan`, maupun ID artikel lama `8355*` pada katalog visualisasi aktif maupun halaman Flask.

## 6. Hasil Pengujian
Perintah: `python -m unittest tests/test_visualizations_tahap_c.py -v`
- **Total pengujian**: 3
- **Lulus**: 3 (`Ran 3 tests in 0.615s — OK`)
- **Gagal**: 0
  1. `test_all_28_figures_exist_and_no_liputan6_references` — `ok` (28/28 PNG tersedia dan bebas referensi Liputan6)
  2. `test_statistics_match_graph_statistics_json` — `ok` (statistik node/edge/isolated seluruh 10 artikel cocok dengan `graph_statistics.json`)
  3. `test_flask_dashboard_gallery_and_figure_routes` — `ok` (`GET /`, `GET /visualizations`, dan `GET /figures/<filename>` untuk 28/28 gambar mengembalikan HTTP 200)

## 7. SHA-256 File JSON Sebelum dan Sesudah
Seluruh file JSON sumber dan hasil pipeline **tidak berubah (100% identik)**:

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

## 8. Kendala yang Ditemukan
- `data/output/rouge_evaluation.json` memiliki `per_article_results` dan `macro_average` kosong karena seluruh 10 Human Reference Summary masih berstatus `pending`. Masalah ini telah ditangani di `visualization/rouge_visualizer.py` dengan menampilkan panel status resmi `PROVISIONAL (NON-FINAL — 10 Referensi Masih Pending)` tanpa mengarang angka ROUGE.

## 9. Status Akhir Tahap C
**Tahap C — Selesai.** Siap diperiksa sebelum melanjutkan ke **Tahap D — Evaluasi**.
