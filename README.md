# TextRank Summarization — DetikSport (Sports News Analytics Dashboard)

Aplikasi dan pipeline penelitian **Extractive Text Summarization** untuk berita olahraga berbahasa Indonesia dari [DetikSport](https://sport.detik.com/) menggunakan metode **TextRank**, dilengkapi visualisasi grafik penelitian, manajemen **Human Reference Summary**, evaluasi **ROUGE**, dan antarmuka web berbasis **Flask**.

---

## 1. Tujuan Penelitian
1. Mengumpulkan dan mengekstrak **10 artikel** berita olahraga dari DetikSport secara otomatis dengan mematuhi `robots.txt` dan mencegah duplikasi.
2. Menerapkan algoritma **TextRank** (TF-IDF + Cosine Similarity + Graph Filtering + PageRank) untuk menghasilkan ringkasan ekstraktif yang mempertahankan kalimat dan urutan asli artikel.
3. Menyediakan dashboard analitik berbasis web (Flask) untuk menelusuri seluruh tahap pemrosesan teks, graf kalimat, skor PageRank, visualisasi, serta evaluasi **ROUGE-1**, **ROUGE-2**, dan **ROUGE-L**.

---

## 2. Metode TextRank & Parameter Penelitian
Ringkasan ekstraktif dibangun dengan memodelkan kalimat-kalimat dalam satu artikel sebagai graf tak berarah berbobot (*undirected weighted graph*):
- **Node**: setiap kalimat hasil segmentasi artikel.
- **Edge & Bobot**: nilai *Cosine Similarity* antarvektor TF-IDF dua kalimat berbeda ($i < j$).
- **Penyaringan Edge**: hanya edge dengan bobot $\ge 0{,}2$ yang dipertahankan (`isolated nodes` tetap disimpan pada graf).
- **Pemeringkatan**: algoritma *Weighted PageRank* menghitung skor kepentingan setiap kalimat.
- **Pemilihan Ringkasan**: memilih $\max(3, \lceil N \times 0{,}20 \rceil)$ kalimat dengan skor PageRank tertinggi, lalu mengembalikannya ke **urutan kemunculan asli** dalam artikel.

Parameter penelitian yang dipertahankan pada `config.py`:
- `SIMILARITY_THRESHOLD = 0.2`
- `DAMPING_FACTOR = 0.85`
- `MAX_ITERATIONS = 100`
- `TOLERANCE = 1e-6`
- `SUMMARY_RATIO = 0.20`
- `MIN_SUMMARY_SENTENCES = 3`

---

## 3. Sumber Data DetikSport & Hasil Pipeline
- **Portal Sumber**: `https://sport.detik.com/` (maksimal `10` artikel).
- **Catatan Dataset CSV**: Berkas CSV sumber awal (`berita.csv`) dari komputer sebelumnya belum tersedia di dalam workspace proyek; oleh karena itu sumber data utama yang aktif digunakan oleh aplikasi dan penelitian saat ini adalah berkas JSON tervalidasi di `data/extracted/extracted_articles.json` (berisi **10 artikel DetikSport**). Jika berkas CSV sumber tersedia, letakkan pada `data/source/detiksport_10_artikel.csv` dengan kolom `id, judul, url, tanggal, kategori, isi_berita`.
- **Statistik Hasil Pipeline yang Sudah Tersedia**:
  - **10** artikel DetikSport berhasil diproses.
  - **261** kalimat sumber.
  - **3.522** pasangan *Cosine Similarity*.
  - **209** edge lolos threshold `0,2` (**75** *isolated node*).
  - **261** skor PageRank valid.
  - **55** kalimat ringkasan ekstraktif.

---

## 4. Struktur Folder Proyek
```text
textrank-summarization/
├── app.py                   # Entry point aplikasi web Flask
├── config.py                # Konfigurasi parameter TextRank, DetikSport, DB (opsional), dan Flask
├── main.py                  # Entry point CLI integrasi pipeline dari CSV
├── requirements.txt         # Daftar dependensi Python
├── .gitignore               # Aturan pengecualian Git (.venv, __pycache__, .pytest_cache, .env, *.log)
├── README.md
├── routes/                  # Blueprint Flask (dashboard, articles, processing, summarization, references, evaluation, visualizations)
├── services/                # Layanan data, pipeline end-to-end, dan katalog visualisasi
├── src/
│   ├── crawler/             # URLCollector & DetikSportCrawler (robots.txt, delay, deduplikasi)
│   ├── extraction/          # ArticleExtractor (judul, penulis, tanggal, kategori, konten bersih)
│   ├── preprocessing/       # Case folding, stopword, stemming Sastrawi, sentence splitter
│   ├── vectorization/       # Pembobotan TF-IDF L2-normalized per artikel
│   ├── similarity/          # Matriks Cosine Similarity
│   ├── graph/               # Pembentukan graf NetworkX & filtering threshold 0.2
│   ├── ranking/             # Perhitungan skor PageRank / TextRank
│   ├── summarization/       # Ekstraksi kalimat ringkasan & manajemen Human Reference
│   └── evaluation/          # Evaluator ROUGE-1, ROUGE-2, ROUGE-L
├── visualization/           # Generator 28 grafik PNG penelitian ke reports/figures/
├── templates/               # Template HTML Jinja2 (Sports News Analytics Dashboard)
├── static/                  # Asset CSS dan JavaScript
├── database/                # Skema SQL, koneksi, dan repository MySQL (opsional; fallback JSON aktif)
├── data/
│   ├── raw/                 # HTML mentah hasil crawling
│   ├── extracted/           # extracted_articles.json (10 artikel DetikSport)
│   ├── processed/           # Artefak preprocessing, TF-IDF, similarity, graph, PageRank
│   ├── reference/           # reference_summaries_template.json (10 referensi manusia)
│   └── output/              # summaries.json, rouge_evaluation.json, dan log crawling
├── reports/
│   └── figures/             # 28 gambar PNG hasil visualisasi DetikSport
├── tests/                   # Suite pengujian unit & integrasi (pytest)
└── backup/                  # Arsip backup tiap tahap (A–F)
```

---

## 5. Alur Program (Mudah Dipahami)
1. **Crawling (`src/crawler/`)**: `URLCollector` mengumpulkan tautan artikel `sport.detik.com/d-<id>/...` sesuai `robots.txt` dan jeda `1,5` detik; `DetikSportCrawler` mengunduh halaman dan menyimpan HTML mentah.
2. **Ekstraksi Artikel (`src/extraction/`)**: `ArticleExtractor` mengambil judul, kategori, penulis, tanggal, dan paragraf utama sambil membuang elemen iklan/*Baca Juga*/*Lihat Juga*.
3. **Preprocessing (`src/preprocessing/`)**: Teks dibersihkan (*case folding*, tanda baca), dipecah menjadi kalimat, disaring *stopword*, dan di-*stemming* menggunakan Sastrawi.
4. **TF-IDF (`src/vectorization/`)**: Setiap kalimat diubah menjadi vektor bobot TF-IDF ternormalisasi L2 per artikel.
5. **Cosine Similarity (`src/similarity/`)**: Menghitung kemiripan antarsemua pasangan kalimat unik ($i < j$) dalam satu artikel.
6. **Graph Construction (`src/graph/`)**: Membangun graf kalimat dan menyaring edge dengan bobot $\ge 0{,}2$.
7. **PageRank (`src/ranking/`)**: Menghitung skor PageRank berbobot (`damping_factor = 0.85`) untuk menentukan kalimat paling sentral.
8. **Ekstraksi Ringkasan (`src/summarization/`)**: Mengambil top-$k$ kalimat berdasarkan rasio `20%` (minimal `3` kalimat) dan mengurutkannya kembali sesuai posisi asli.
9. **Visualisasi (`visualization/`)**: Menghasilkan **28 gambar PNG** (alur pipeline, TF-IDF, 10 heatmap similarity, 10 graf kalimat, PageRank, perbandingan ringkasan, dan status ROUGE).
10. **Evaluasi (`src/evaluation/`)**: Menghitung ROUGE-1, ROUGE-2, dan ROUGE-L terhadap *Human Reference Summary*.

---

## 6. Teknologi, Persyaratan Python, dan Konsistensi Environment
- **Bahasa & Framework**: Python 3.11+ (teruji pada **Python `3.14.5`**), Flask `3.1.3`, NetworkX `3.7`, scikit-learn `1.8.0`, Sastrawi `1.0.1`, NLTK `3.9.4`, Matplotlib `3.10.9`, `rouge-score 0.1.2`, pytest `9.2.0`.
- **Konfigurasi NLTK & Fallback**:
  - Modul preprocessing dan segmentasi kalimat mendukung korpus NLTK `stopwords` dan `punkt_tab`.
  - Jika kedua korpus NLTK tersebut belum diunduh, sistem otomatis menggunakan **fallback Sastrawi** (untuk *stopword*) dan **fallback regex** (untuk pemecahan kalimat).
  - Untuk mengunduh korpus NLTK secara opsional:
    ```powershell
    python -c "import nltk; nltk.download('stopwords'); nltk.download('punkt_tab')"
    ```
  - **Catatan Reproduksibilitas**: Apabila menjalankan ulang pipeline pada environment tanpa korpus NLTK (menggunakan fallback), hasil tokenisasi/jumlah edge dapat sedikit berbeda dari artefak utama yang sudah tersedia. Artefak penelitian utama tetap dipertahankan.

---

## 7. Cara Instalasi (Virtual Environment)
Jalankan perintah berikut di PowerShell dari root folder proyek:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(Opsional)* MySQL bersifat opsional; aplikasi Flask dan seluruh penyimpanan data berjalan otomatis menggunakan berkas JSON di `data/`.

---

## 8. Cara Menjalankan Aplikasi Flask
Setelah virtual environment aktif:

```powershell
python app.py
```

Aplikasi akan berjalan secara lokal pada:
- **URL**: `http://127.0.0.1:5000` (sesuai `FLASK_HOST = "127.0.0.1"` dan `FLASK_PORT = 5000` pada `config.py`).

Untuk menjalankan integrasi pipeline CLI dari CSV (jika `data/source/detiksport_10_artikel.csv` tersedia):
```powershell
python main.py
```

---

## 9. Daftar Halaman Aplikasi Web Flask
- **`/` (Dashboard)**: Ringkasan statistik dataset (10 artikel, 261 kalimat, 55 kalimat ringkasan), grafik perbandingan kalimat, dan daftar artikel terbaru.
- **`/crawling`**: Kontrol manual tombol **Mulai Crawling** DetikSport (mematuhi batas maksimal 10 artikel, mencegah duplikasi, tanpa menimpa dataset lama) beserta log aktivitas.
- **`/articles` & `/articles/<id>`**: Daftar dan detail 10 artikel DetikSport beserta teks asli dan ringkasannya.
- **`/preprocessing`, `/tfidf`, `/similarity`, `/graph`, `/pagerank`**: Penelusuran hasil tiap tahap pemrosesan TextRank per artikel (termasuk filter threshold interaktif pada `/graph`).
- **`/summarization`**: Perbandingan teks artikel sumber dengan ringkasan ekstraktif TextRank per artikel.
- **`/visualizations`**: Galeri **28 gambar PNG** hasil penelitian DetikSport dengan filter kategori.
- **`/references`**: Antarmuka pengisian manual, peninjauan (`reviewed`), dan persetujuan eksplisit (`approved`) untuk *Human Reference Summary*.
- **`/evaluation`**: Halaman evaluasi ROUGE-1, ROUGE-2, ROUGE-L dengan pembedaan tegas antara mode **PROVISIONAL** dan **FINAL**.

---

## 10. Evaluasi ROUGE, Status Referensi, dan Keterbatasan Penelitian
- **Evaluasi ROUGE**: Mengukur kesamaan n-gram dan *longest common subsequence* antara ringkasan sistem dengan *Human Reference Summary* (Precision, Recall, F1-score).
- **Status Referensi Saat Ini**: Seluruh **10** entri pada `data/reference/reference_summaries_template.json` masih berstatus **`pending`** (belum diisi oleh anotator manusia). Oleh karena itu, status pada `data/output/rouge_evaluation.json` dipertahankan sebagai **`PROVISIONAL`** (`is_final = false`), dan evaluasi mode **FINAL** diblokir otomatis sampai seluruh 10 referensi disetujui (`approved`).
- **Keterbatasan Penelitian**:
  1. Evaluasi kualitas ringkasan (ROUGE final) belum dapat disimpulkan selama 10 referensi manusia masih berstatus `pending`.
  2. Berkas CSV mentah asal (`berita.csv`) belum tersedia di workspace sehingga sumber aktif berasal dari JSON tervalidasi (`data/extracted/extracted_articles.json`).
  3. Pengujian koneksi MySQL live tidak dijalankan secara default (mode penyimpanan aktif menggunakan JSON).

---

## 11. Cara Menjalankan Pengujian
Untuk menjalankan seluruh pengujian unit dan integrasi:

```powershell
python -m pytest tests/ -v
```
