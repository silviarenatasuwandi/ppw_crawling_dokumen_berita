# Laporan Tahap 14 — Visualisasi Hasil Penelitian TextRank Summarization

## 1. Tujuan Visualisasi

Menyajikan representasi visual berbasis data penelitian aktual (`5` artikel berita Liputan6 Kesehatan) untuk memperjelas setiap tahapan sistem **TextRank Summarization**, mulai dari alur pipeline, pembobotan TF-IDF, matriks kemiripan Cosine Similarity, struktur graf kalimat beserta *isolated nodes*, pemeringkatan PageRank, hasil ringkasan ekstraktif, hingga evaluasi ROUGE (mode `provisional`).

## 2. Data Sumber

Seluruh visualisasi membaca langsung artefak yang sudah tersedia tanpa memodifikasi atau menghitung ulang algoritma TextRank maupun nilai evaluasi:
- [data/extracted/extracted_articles.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/extracted/extracted_articles.json)
- [data/processed/processed_articles.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/processed_articles.json)
- [data/processed/article_sentences.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/article_sentences.json)
- [data/processed/sentence_vectors.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/sentence_vectors.json)
- [data/processed/similarity_scores.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/similarity_scores.json)
- [data/processed/graph_data.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/graph_data.json)
- [data/processed/graph_statistics.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/graph_statistics.json)
- [data/processed/pagerank_scores.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/pagerank_scores.json)
- [data/output/summaries.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/output/summaries.json)
- [data/output/rouge_evaluation.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/output/rouge_evaluation.json)

## 3. Metode dan Library Visualisasi

- **Matplotlib (`3.9.0`)** dengan backend `Agg` untuk menghasilkan berkas PNG beresolusi tinggi (`200–220 DPI`).
- **NetworkX (`3.6.1`)** untuk tata letak komponen graf (`spring_layout` berbobot untuk node terhubung dan penempatan terpisah yang rapi untuk *isolated nodes*).
- **NumPy (`2.2.6`)** untuk pengolahan matriks similarity dan statistik distribusi fitur.
- Seluruh modul ditempatkan di folder [visualization/](file:///d:/SEMESTER%207/PPW/textrank-summarization/visualization) dan dieksekusi terpadu melalui [visualization/generate_visualizations.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/visualization/generate_visualizations.py).

## 4. Penjelasan Setiap Gambar & Interpretasi Hasil

### A. Diagram Alur Pipeline
- **[01_pipeline_textrank.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/01_pipeline_textrank.png)** (`3300x1496 px`): Memetakan alur 10 tahap lengkap mulai dari *Crawling* (`5 URL`) → *Ekstraksi* (`5 artikel`) → *Preprocessing* (`3128 -> 1835 token`) → *Segmentasi Kalimat* (`227 kalimat`) → *TF-IDF* (`1810 fitur non-zero`) → *Cosine Similarity* (`5258 pasangan`) → *Graph & Filtering* (`227 node, 222 edge`) → *PageRank* (`227 node diskor`) → *Sentence Extraction* (`46 kalimat terpilih`) → *ROUGE Evaluation* (`PROVISIONAL`).

### B. Visualisasi TF-IDF
- **[02_tfidf_top_terms_per_article.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/02_tfidf_top_terms_per_article.png)** (`2800x2520 px`): Menampilkan 10 kata dengan akumulasi bobot TF-IDF L2 tertinggi per artikel. Pada `8355494` terlihat dominasi kata terkait karyawan/perusahaan di samping `diabetes` dan `obesitas`, yang menjelaskan mengapa beberapa kalimat tentang program SDM ikut mendapat skor graf tinggi.
- **[03_tfidf_distribution_and_features.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/03_tfidf_distribution_and_features.png)** (`2700x1040 px`): Histogram distribusi bobot `1.810` fitur non-zero pada 227 kalimat serta *boxplot* kepadatan fitur per kalimat antarartikel.

### C. Heatmap Cosine Similarity (5 Artikel)
- **[04_similarity_heatmap_8355494.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/04_similarity_heatmap_8355494.png)** (`1560x1372 px`)
- **[04_similarity_heatmap_8355219.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/04_similarity_heatmap_8355219.png)** (`1839x1619 px`)
- **[04_similarity_heatmap_8355375.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/04_similarity_heatmap_8355375.png)** (`1839x1619 px`)
- **[04_similarity_heatmap_8355321.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/04_similarity_heatmap_8355321.png)** (`1839x1619 px`)
- **[04_similarity_heatmap_8355297.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/04_similarity_heatmap_8355297.png)** (`1839x1619 px`)
- **Interpretasi**: Matriks bersifat simetris dengan diagonal `1.0` berwarna gelap dan mayoritas pasangan off-diagonal bernilai rendah/nol (`mean = 0.0343` hingga `0.0414`), menegaskan mengapa penyaringan threshold `0.2` membuang ~95,78% pasangan yang terlalu lemah.

### D. Visualisasi Graph Similarity (5 Artikel)
- **[05_graph_similarity_8355494.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/05_graph_similarity_8355494.png)** (`2300x1639 px`)
- **[05_graph_similarity_8355219.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/05_graph_similarity_8355219.png)** (`2300x1639 px`)
- **[05_graph_similarity_8355375.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/05_graph_similarity_8355375.png)** (`2300x1639 px`)
- **[05_graph_similarity_8355321.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/05_graph_similarity_8355321.png)** (`2300x1639 px`)
- **[05_graph_similarity_8355297.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/05_graph_similarity_8355297.png)** (`2300x1639 px`)
- **Interpretasi**: Node terhubung digambarkan sebagai lingkaran bergradasi ukuran & warna sesuai skor PageRank, edge memiliki ketebalan proporsional bobot similarity (`>= 0.2`), dan seluruh `39` *isolated nodes* tetap ditampilkan berbentuk belah ketupat (`D`) di bagian bawah. Pada artikel `8355494` terlihat jelas klaster terhubung terbesar berpusat di `S27` dan `S13`.

### E. Visualisasi PageRank Top-10
- **[06_pagerank_top10_per_article.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/06_pagerank_top10_per_article.png)** (`2700x3700 px`): Memperlihatkan peringkat `#1` hingga `#10` beserta indeks kalimat (`[S_idx]`), cuplikan kalimat asli, dan skor PageRank eksak untuk setiap artikel.

### F. Visualisasi Hasil Summarization
- **[07_summarization_comparison.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/07_summarization_comparison.png)** (`2800x1120 px`): Perbandingan jumlah kalimat sumber vs kalimat ringkasan terpilih (`227` → `46` kalimat, `20.26%`) serta perbandingan jumlah kata artikel asli vs ringkasan.
- **[08_summarization_text_comparison.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/08_summarization_text_comparison.png)** (`3000x3150 px`): Panel berdampingan antara cuplikan teks artikel asli dan ringkasan ekstraktif TextRank untuk kelima artikel.

### G. Visualisasi Evaluasi ROUGE (Status: `PROVISIONAL`)
- **[09_rouge_per_article_metrics.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/09_rouge_per_article_metrics.png)** (`3100x1080 px`): Perbandingan Precision, Recall, dan F1-score untuk ROUGE-1, ROUGE-2, dan ROUGE-L pada masing-masing dari 5 artikel.
- **[10_rouge_macro_average.png](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/figures/10_rouge_macro_average.png)** (`1900x1120 px`): Macro-average keseluruhan (`ROUGE-1 F1 = 0.4149`, `ROUGE-2 F1 = 0.1548`, `ROUGE-L F1 = 0.1950`) dengan label eksplisit **`STATUS: PROVISIONAL (NON-FINAL — 5 Referensi Masih Pending)`**.

## 5. Daftar File Baru & Diubah

- **Modul Visualisasi**:
  - [visualization/pipeline_visualizer.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/visualization/pipeline_visualizer.py) (dibuat)
  - [visualization/tfidf_visualizer.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/visualization/tfidf_visualizer.py) (dibuat)
  - [visualization/similarity_visualizer.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/visualization/similarity_visualizer.py) (dibuat)
  - [visualization/graph_visualization.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/visualization/graph_visualization.py) (diubah)
  - [visualization/pagerank_visualization.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/visualization/pagerank_visualization.py) (diubah)
  - [visualization/summary_visualizer.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/visualization/summary_visualizer.py) (dibuat)
  - [visualization/rouge_visualizer.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/visualization/rouge_visualizer.py) (dibuat)
  - [visualization/generate_visualizations.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/visualization/generate_visualizations.py) (dibuat)
- **Pengujian & Laporan**:
  - [tests/test_visualization.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/tests/test_visualization.py) (dibuat)
  - `reports/figures/*.png` (`18` gambar PNG)
  - [reports/LAPORAN_VISUALISASI.md](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/LAPORAN_VISUALISASI.md) (dibuat)

## 6. Status Evaluasi ROUGE

Sesuai `data/output/rouge_evaluation.json`, status evaluasi ROUGE yang ditampilkan pada seluruh grafik adalah **`PROVISIONAL`** (`is_final = False`) karena `5/5` Human Reference Summary masih berstatus `pending`.

## 7. Hasil Pengujian & Integritas Artefak

- **Pytest (`tests/test_visualization.py` + seluruh regresi proyek)**: **87 passed, 1 skipped** (`test_live_mysql_connection_and_crud_smoke` dilewati karena `DB_CONFIG["password"]` masih kosong) dalam `26.14s`.
- **Integritas Artefak (SHA-256)**: Seluruh `13` artefak data/output/referensi tahap sebelumnya diverifikasi memiliki hash SHA-256 identik sebelum dan sesudah Tahap 14 (`ALL_ARTIFACTS_UNCHANGED: True`).
