# LAPORAN HASIL TAHAP 3 — INTEGRASI PIPELINE TEXTRANK PADA DATASET DETIKSPORT

Proyek: `textrank-summarization`  
Tanggal: 18 Desember 2026  
Status: **Selesai (10/10 artikel diproses; referensi manusia dan ROUGE final belum tersedia)**

## 1. Tujuan dan Ruang Lingkup Tahap 3

Tahap 3 bertujuan mengintegrasikan dataset DetikSport hasil Tahap 2 yang sudah disetujui ke dalam pipeline TextRank proyek yang sudah ada, meliputi:

- Memuat dataset DetikSport maksimal 10 artikel sebagai sumber data aktif.
- Menjalankan preprocessing, segmentasi kalimat, TF-IDF, cosine similarity, graph construction/filtering, PageRank/TextRank, ringkasan ekstraktif, template referensi, dan evaluasi ROUGE melalui modul proyek yang sudah tersedia.
- Menyimpan dan memvalidasi seluruh artefak hasil pemrosesan.
- Tidak melakukan crawling ulang, tidak mengganti metode/parameter TextRank, tidak mengubah dataset sumber, dan tidak melanjutkan ke tahap berikutnya.
- Tampilan Flask yang sudah ada dipertahankan; hanya teks label sumber yang diperbarui dari Liputan6 menjadi DetikSport tanpa mengubah struktur, CSS, atau desain halaman.

## 2. Dataset Sumber dan Integritasnya

- Dataset aktif: `D:\document kuliah\semester 7\pencarian & penambangan web A\TextRank_DetikSport_10\dataset\berita.csv`
- Jumlah artikel: **10**
- Kolom: `id`, `judul`, `url`, `tanggal`, `kategori`, `isi_berita`
- Nilai kosong/NaN: **0**
- Seluruh URL artikel berasal dari `sport.detik.com`.
- SHA-256 sebelum dan sesudah proses: `5393E2FCFE843612693292CF747E82EC8B826EAD4EE4BDE0FEBB57D851146072`
- Integritas dataset: **tidak berubah** (`unchanged = true`).
- Kolom `author` tidak tersedia pada dataset sehingga tidak diisi/dikarang pada `extracted_articles.json`.

## 3. Migrasi Data dan Backup Artefak Lama

- Artefak lama (6 artikel Liputan6 Kesehatan) diarsipkan ke:
  `backup/liputan6_sebelum_detiksport_20261218_135249/data/`
- Backup diverifikasi masih memuat 6 artikel dan 6 ringkasan Liputan6.
- Data aktif sekarang berisi 10 artikel DetikSport; tidak ada sisa URL atau teks `liputan6` pada file data aktif (`data/`).
- Data artikel lama tidak dihapus permanen, hanya dipindahkan dari jalur aktif melalui backup.
- Laporan tahap sebelumnya dan gambar visualisasi lama di folder `reports/` tidak diubah.

## 4. Perubahan Kode, Konfigurasi, dan Dependensi

### Perubahan kode
1. `main.py` — sebelumnya stub kosong; kini menjadi entry point integrasi dataset DetikSport dengan opsi `--dataset`, `--base-dir`, dan `--reset`.
2. `services/pipeline_service.py:663` — memperbaiki bug jalur artikel baru: pemanggilan metode yang tidak ada `ReferenceSummaryManager.create_empty_template(...)` diganti dengan metode yang tersedia `create_template_payload(...)`. Bug ini tidak muncul pada data lama karena file referensi sudah ada.
3. `config.py` — sumber diubah ke DetikSport: `BASE_URL = "https://sport.detik.com/"`, `MAX_ARTICLES = 10`, `USER_AGENT` diperbarui, `FLASK_SECRET_KEY` disesuaikan nama sumber.
4. Label teks sumber pada tampilan yang ada diperbarui ke DetikSport: `templates/base.html`, `templates/articles/list.html`, `templates/articles/crawling.html`, `routes/articles.py`, `services/data_service.py`, `services/visualization_service.py`. Tidak ada perubahan CSS, JavaScript, tata letak, atau struktur halaman.

### Dependensi lingkungan
- `mysql-connector-python==26.10.0` dan `rouge-score==0.1.2` dipasang ke Python pengguna karena sebelumnya belum tersedia.
- Resource NLTK `punkt_tab` diunduh ke direktori NLTK pengguna sehingga tokenisasi tidak lagi memakai fallback regex.

## 5. Parameter Pipeline yang Digunakan

Parameter proyek **tidak diubah**:

| Parameter | Nilai |
|---|---:|
| `SIMILARITY_THRESHOLD` | 0.2 |
| `DAMPING_FACTOR` | 0.85 |
| `MAX_ITERATIONS` | 100 |
| `TOLERANCE` | 1e-6 |
| `SUMMARY_RATIO` | 0.20 (20%) |
| `MIN_SUMMARY_SENTENCES` | 3 |
| Maksimum artikel | 10 |

## 6. Alur Integrasi dan Modul yang Digunakan

`main.py` memvalidasi CSV dan memetakan kolom ke skema extracted (`id -> article_id`, `judul -> title`, `url -> url`, `kategori -> category`, `tanggal -> published_date`, `isi_berita -> content`), lalu memanggil `PipelineService.run_article_pipeline(extracted_article=...)` untuk setiap artikel satu per satu. ID artikel disimpan eksplisit sehingga tidak bergantung pada regex URL lama.

Urutan modul yang dijalankan per artikel:

1. `src/preprocessing/preprocessor.py` — pembersihan teks dan stemming.
2. `src/preprocessing/sentence_splitter.py` — segmentasi kalimat.
3. `src/vectorization/tfidf.py` — TF-IDF per artikel.
4. `src/similarity/cosine_similarity.py` — cosine similarity antarkalimat.
5. `src/graph/graph_builder.py` dan `src/graph/graph_filter.py` — graf dan filtering threshold `0.2`.
6. `src/ranking/pagerank.py` — skor PageRank/TextRank.
7. `src/summarization/sentence_extractor.py` — ringkasan ekstraktif.
8. `src/summarization/reference_manager.py` — template referensi.
9. `src/evaluation/rouge_evaluator.py` — evaluasi ROUGE.

Seluruh 10 artikel selesai melalui jalur pipeline yang sama; tidak ada kebocoran kalimat atau node lintas artikel (terverifikasi).

## 7. Hasil Preprocessing dan Segmentasi

Total kata sebelum preprocessing: **3.364**; setelah preprocessing: **2.064**.  
Total kalimat hasil segmentasi: **261** dari 10 artikel.  
Total ukuran kosakata TF-IDF per artikel adalah milik masing-masing artikel (bukan kosakata gabungan).

| ID | Judul | Kata sebelum | Kata sesudah | Kalimat | Kosakata | Kalimat bervektor kosong |
|---:|---|---:|---:|---:|---:|---:|
| 1 | Asa PBSI Genjot Ubed Demi Tembus ke Olimpiade 2028 | 328 | 170 | 31 | 109 | 1 |
| 2 | Pimpin Perbakin, Ini Komitmen Titiek Soeharto | 516 | 317 | 25 | 164 | 0 |
| 3 | Anders Antonsen Jadi Nomor 1 Dunia, Lepas dari Bayang-bayang Axelsen! | 569 | 322 | 40 | 178 | 0 |
| 4 | CEO Ducati Akui Sudah Dekat Rekrut Raul Fernandez | 222 | 120 | 16 | 86 | 0 |
| 5 | Ranking BWF Usai Turnamen Penutup, Alwi Jadi Tunggal Nomor 1 Indonesia | 306 | 201 | 25 | 128 | 0 |
| 6 | Dear Arsenal, Saka Jangan Diburu-buru | 246 | 133 | 20 | 77 | 0 |
| 7 | Jadwal dan Klasemen Liga Italia: Lazio Belum Kalah, Ada Roma Vs Juventus! | 267 | 207 | 30 | 108 | 0 |
| 8 | Pujian Mourinho untuk Endrick yang Mau Cabut | 197 | 109 | 17 | 79 | 1 |
| 9 | Jadwal dan Klasemen Liga Inggris: Arsenal Vs MU Big Match Pekan Ini | 294 | 222 | 32 | 117 | 0 |
| 10 | In this Economy, Piala Dunia di Netflix Bikin Masyarakat AS Ngamuk | 419 | 263 | 25 | 154 | 0 |
| **Total** | | **3.364** | **2.064** | **261** | — | **2** |

Dua kalimat menghasilkan vektor TF-IDF kosong karena seluruh katanya tersaring sebagai stopword: `1_22` (`"Ya."`) dan `8_13` (`"Buat saya, itu berarti penting."`). Keduanya tetap dipertahankan sesuai perilaku modul proyek; skor cosine semua pasangan yang melibatkan vektor kosong bernilai `0.0`.

## 8. Hasil Pembobotan TF-IDF

- TF-IDF dihitung per artikel; kosakata dan IDF masing-masing artikel berdiri sendiri.
- Seluruh vektor non-kosong memiliki ukuran dimensi sama dengan kosakata artikel dan norma L2 = `1.0`.
- Nilai IDF diverifikasi ulang terhadap rumus `ln((1 + N) / (1 + df)) + 1` dan nilai vektor diverifikasi ulang terhadap `tf * idf` yang dinormalisasi; tidak ada selisih di atas toleransi.
- Total fitur kosakata per artikel tercantum pada tabel poin 7.
- `sentence_vectors.json` menyimpan 261 vektor kalimat (259 vektor non-kosong dan 2 vektor nol).

## 9. Hasil Cosine Similarity, Graph Construction, dan Filtering

- Total pasangan unik `N(N-1)/2`: **3.522**
- Pasangan dengan similarity non-nol: **1.236**; pasangan similarity nol: **2.286**
- Edge yang lolos threshold `similarity >= 0.2`: **209**
- Edge yang dihapus oleh filtering: **3.313**
- Total node graf: **261**; total isolated node: **75**
- Densitas graf tertinggi pada artikel 6 (0.084211) dan terendah pada artikel 8 (0.029412).
- Graf bersifat undirected, tanpa self-loop, tanpa edge duplikat, tanpa edge lintas artikel, dan seluruh bobot edge ≥ `0.2`.

| ID | Pasangan | Pasangan non-nol | Edge lolos (≥0.2) | Edge dihapus | Isolated node | Max similarity | Rata-rata degree |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 465 | 83 | 18 | 447 | 8 | 1.000000 | 1.1613 |
| 2 | 300 | 196 | 19 | 281 | 9 | 0.974699 | 1.5200 |
| 3 | 780 | 216 | 39 | 741 | 9 | 0.585268 | 1.9500 |
| 4 | 120 | 40 | 8 | 112 | 7 | 0.284160 | 1.0000 |
| 5 | 300 | 83 | 16 | 284 | 5 | 0.531322 | 1.2800 |
| 6 | 190 | 112 | 16 | 174 | 8 | 0.493710 | 1.6000 |
| 7 | 435 | 137 | 31 | 404 | 2 | 0.711881 | 2.0667 |
| 8 | 136 | 62 | 4 | 132 | 10 | 0.336805 | 0.4706 |
| 9 | 496 | 163 | 39 | 457 | 5 | 0.645623 | 2.4375 |
| 10 | 300 | 144 | 19 | 281 | 12 | 0.394205 | 1.5200 |
| **Total** | **3.522** | **1.236** | **209** | **3.313** | **75** | — | — |

## 10. Hasil PageRank / TextRank

- Seluruh **261 node** berhasil diberi skor; setiap artikel memiliki `score_sum ≈ 1.0`.
- Seluruh skor finite dan non-negatif; urutan peringkat menurun benar dan tidak ada node yang terlewat (termasuk isolated node).
- Skor tertinggi keseluruhan: `0.190934` (artikel 4); skor terendah keseluruhan: `0.004637` (artikel 3).
- Hasil per artikel diverifikasi ulang terhadap `networkx.pagerank(alpha=0.85, max_iter=100, tol=1e-6, weight='weight')`; selisih maksimum di bawah `1e-9`.

## 11. Hasil Ringkasan Ekstraktif

Rumus jumlah kalimat ringkasan yang dipertahankan dari proyek:

`k = min(total_kalimat, max(ceil(0.20 * total_kalimat), 3))`

- Total kalimat asli: **261**
- Total kalimat ringkasan terpilih: **55**
- Persentase total ringkasan: **21,07%** (di atas 20% karena pembulatan ke atas dan batas minimum 3 kalimat)
- Seluruh ringkasan tidak kosong, seluruh kalimat berasal dari artikel yang sama, tanpa duplikat, dan urutan kalimat mengikuti urutan asli artikel.
- Ringkasan hanya menggabungkan `original_sentence`; tidak ada kalimat baru atau parafrase.

| ID | Kalimat asli (n) | Kalimat ringkasan (k) | Persentase | Nomor kalimat terpilih (indeks 0-based) |
|---:|---:|---:|---:|---|
| 1 | 31 | 7 | 22.58% | [2, 3, 8, 11, 13, 19, 20] |
| 2 | 25 | 5 | 20.00% | [0, 2, 16, 17, 24] |
| 3 | 40 | 8 | 20.00% | [1, 9, 11, 14, 22, 27, 32, 38] |
| 4 | 16 | 4 | 25.00% | [0, 1, 5, 9] |
| 5 | 25 | 5 | 20.00% | [0, 3, 5, 10, 24] |
| 6 | 20 | 4 | 20.00% | [0, 11, 13, 17] |
| 7 | 30 | 6 | 20.00% | [0, 2, 11, 19, 22, 23] |
| 8 | 17 | 4 | 23.53% | [5, 7, 10, 15] |
| 9 | 32 | 7 | 21.88% | [0, 10, 15, 19, 21, 22, 27] |
| 10 | 25 | 5 | 20.00% | [0, 2, 9, 22, 24] |
| **Total** | **261** | **55** | **21.07%** | — |

Contoh ringkasan artikel ID 4 (4 dari 16 kalimat, 25,00%):

> CEO Ducati Claudio Domenicali mengakui Raul Fernandez sudah dekat bergabung. Ducati dilaporkan sudah menjalin kesepakatan dengan Trackhouse. Domenicali mengungkapkan, proses perekrutan Raul Fernandez masih butuh waktu sebelum diselesaikan. Sekalipun, tidak semua detail sudah diselesaikan," sambung Domenicali.

## 12. Human Reference Summary dan Evaluasi ROUGE (Provisional)

- `reference_summaries_template.json` berisi **10 referensi** untuk 10 artikel DetikSport; semuanya berstatus **pending**, `reference_summary` kosong, `annotator` kosong; tidak ada referensi yang dikarang.
- Evaluasi ROUGE berjalan dengan status **provisional** (`is_final = false`):
  - Artikel yang dipasangkan untuk evaluasi: **0**
  - Artikel belum beranotasi: **10**
  - Macro average ROUGE-1/ROUGE-2/ROUGE-L: semua `0.0` karena referensi masih kosong
  - `rouge_evaluation_per_article.csv` hanya berisi header (0 baris data); `rouge_evaluation_summary.csv` berisi ringkasan status provisional.
- Skor ROUGE final belum dapat dihitung sampai manusia mengisi dan menyetujui 10 reference summary; Tahap 3 tidak memalsukan anotasi tersebut.

## 13. Validasi dan Pengujian

Validasi independen yang dijalankan setelah pipeline:

- Hash dataset sumber tidak berubah; 10 artikel di `extracted_articles.json` identik dengan CSV pada judul, URL, kategori, tanggal, dan isi; tidak ada `author` karangan; seluruh URL `sport.detik.com`.
- Tidak ada `liputan6` pada file data aktif `data/`.
- Jumlah artikel konsisten 10 pada extracted, processed, sentences, vectors, similarity, graph, pagerank, summaries, dan references.
- TF-IDF diverifikasi ulang (rumus IDF, normalisasi L2, dimensi, non-zero feature) — tanpa error.
- Cosine similarity diverifikasi ulang terhadap `sklearn.metrics.pairwise.cosine_similarity`; matriks simetris dan seluruh pasangan sesuai — tanpa error.
- Edge set diverifikasi ulang terhadap pasangan dengan skor ≥ `0.2`; tidak ada edge lintas artikel/self-loop/duplikat — tanpa error.
- PageRank diverifikasi ulang terhadap NetworkX — tanpa error.
- Setiap ringkasan diverifikasi ulang: jumlah kalimat sesuai rumus, indeks terurut, teks persis gabungan `original_sentence` — tanpa error.
- Backup berisi 6 artikel dan 6 ringkasan Liputan6 — terverifikasi.
- Seluruh **24 path** Flask yang diuji mengembalikan status 200: dashboard, daftar artikel, 10 detail artikel, preprocessing, TF-IDF, similarity, graph, PageRank, summarization, references, evaluation, visualizations, crawling, dan aset statis CSS/JS. ID artikel tidak valid (`999`, `abc`) mengembalikan 404.
- Hasil integrasi: **10/10 artikel selesai**, **0 gagal**, waktu proses total **41,44 detik**. Log koneksi MySQL lokal (`localhost:3307`) tercatat gagal saat inisialisasi dashboard, tetapi aplikasi tetap melayani halaman dari artefak JSON dan seluruh endpoint utama merespons 200.
- Jumlah error validasi akhir: **0**.

## 14. Kesimpulan, Status Akhir, dan Keterbatasan

**Tahap 3 selesai.** Dataset DetikSport 10 artikel telah diintegrasikan ke pipeline TextRank yang ada; seluruh artefak dari preprocessing hingga ringkasan telah dihasilkan, diverifikasi, dan dapat dibaca oleh aplikasi Flask yang dipertahankan. Artefak Liputan6 lama tersimpan aman di folder `backup/`.

Keterbatasan yang jujur yang perlu dicatat:

- Referensi manusia masih 10 artikel berstatus `pending`, sehingga evaluasi ROUGE masih **provisional** dan belum final.
- Modul crawler lama di proyek masih spesifik Liputan6 dan tidak dijalankan ulang pada Tahap 3; integrasi memakai dataset Tahap 2 yang sudah disetujui. Form/halaman crawling tidak diuji untuk mengambil artikel DetikSport baru.
- Dua kalimat stopword-only menghasilkan vektor TF-IDF nol; perilaku ini berasal dari modul yang ada dan dipertahankan.

### Daftar artefak utama

| Artefak | Keterangan |
|---|---|
| `data/extracted/extracted_articles.json` | 10 artikel DetikSport, skema extracted + `article_id` eksplisit |
| `data/processed/processed_articles.json` | Teks bersih, token, stem, dan pemetaan token |
| `data/processed/article_sentences.json` | 261 kalimat tersegmentasi |
| `data/processed/sentence_vectors.json` | Vektor TF-IDF 261 kalimat (2 vektor nol) |
| `data/processed/similarity_scores.json` | Matriks dan 3.522 pasangan cosine similarity |
| `data/processed/graph_data.json` | Graf per artikel, 209 edge lolos threshold |
| `data/processed/graph_statistics.json` | Statistik graf keseluruhan dan per artikel |
| `data/processed/pagerank_scores.json` | Skor PageRank/TextRank 261 node |
| `data/output/summaries.json` | 55 kalimat ringkasan untuk 10 artikel |
| `data/reference/reference_summaries_template.json` | 10 template referensi berstatus pending |
| `data/output/rouge_evaluation.json` | Evaluasi ROUGE provisional |
| `data/output/rouge_evaluation_per_article.csv` | Header saja (belum ada referensi) |
| `data/output/rouge_evaluation_summary.csv` | Ringkasan status ROUGE provisional |
| `data/output/crawl_activity_log.json` | Log 10 eksekusi pipeline artikel |
| `reports/tahap3_detiksport_integration.json` | Ringkasan eksekusi integrasi dan waktu proses |
| `reports/tahap3_detiksport_validation.json` | Hasil validasi independen (0 error) dan statistik per artikel |
| `reports/LAPORAN_TAHAP_3_INTEGRASI_PIPELINE_DETIKSPORT.md` | Laporan ini |

Catatan penutup: sesuai instruksi, pekerjaan **berhenti pada Tahap 3** dan tidak melanjutkan ke tahap berikutnya.
