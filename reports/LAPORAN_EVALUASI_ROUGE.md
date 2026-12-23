# Laporan Tahap 13 — Evaluasi ROUGE pada Sistem TextRank Summarization

## 1. Pendahuluan Evaluasi

Evaluasi otomatis merupakan langkah penting untuk mengukur sejauh mana ringkasan ekstraktif yang dihasilkan oleh algoritma **TextRank** selaras dengan ringkasan acuan buatan manusia (**Human Reference Summary**). Karena seluruh 5 artikel pada berkas referensi saat ini masih berstatus `pending`, evaluasi pada tahap ini dijalankan dalam **mode sementara (`provisional`)** tanpa mengubah status anotasi maupun mengklaim hasil ini sebagai evaluasi final penelitian.

## 2. Tujuan Evaluasi

Mengimplementasikan dan menjalankan evaluasi objektif menggunakan metrik **ROUGE-1**, **ROUGE-2**, dan **ROUGE-L** (masing-masing untuk *precision*, *recall*, dan *F1-score*) terhadap 5 artikel berita kesehatan Liputan6.

## 3. Dataset yang Digunakan

- **Jumlah artikel**: `5` artikel aktual dari `https://kesehatan.liputan6.com/`
- **Total kalimat sumber**: `227` kalimat (`29`, `55`, `45`, `54`, dan `44` kalimat per artikel)
- **Total kalimat ringkasan TextRank**: `46` kalimat (`6`, `11`, `9`, `11`, dan `9` kalimat)
- **Total kalimat Human Reference Summary**: `25` kalimat (`5` kalimat per artikel)

## 4. Sumber Ringkasan Otomatis

- Berkas: [data/output/summaries.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/output/summaries.json)
- Dihasilkan pada Tahap 11 menggunakan `SentenceExtractor` dengan `SUMMARY_RATIO = 0.20`, `MIN_SUMMARY_SENTENCES = 3`, seleksi berdasarkan skor PageRank tertinggi, dan pengurutan output menurut `sentence_index` *ascending*.

## 5. Sumber Human Reference Summary

- Berkas: [data/reference/reference_summaries_template.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/reference/reference_summaries_template.json)
- Berisi 5 ringkasan acuan yang disusun berdasarkan isi artikel asli (masing-masing `5` kalimat), terpisah dari hasil TextRank, dengan `annotation_status = "pending"` pada seluruh artikel (`status_counts = {"pending": 5, "reviewed": 0, "approved": 0}`).

## 6. Metode Evaluasi ROUGE

- **Library & Versi**: `rouge-score` versi `0.1.2` (`rouge_score.rouge_scorer.RougeScorer`), implementasi standar Google Research yang mereplikasi formulasi Lin (2004).
- **Metrik**:
  - **ROUGE-1**: Kesamaan unigram (1-gram kata).
  - **ROUGE-2**: Kesamaan bigram (pasangan 2 kata berurutan).
  - **ROUGE-L**: Kesamaan *Longest Common Subsequence* (LCS).
- **Level Agregasi**: Evaluasi dihitung pada **level keseluruhan ringkasan per artikel (*summary-level*)** — yakni membandingkan teks `summary_text` penuh terhadap teks `reference_summary` penuh untuk setiap artikel — lalu dirata-ratakan secara **macro-average** across seluruh `5` artikel.

## 7. Konfigurasi Tokenisasi

- `use_stemmer = False` (tidak menerapkan Porter stemmer bahasa Inggris maupun stemming Sastrawi).
- Tidak dilakukan penghapusan *stopword* pada tahap evaluasi agar struktur dan makna frasa referensi maupun prediksi tetap utuh.
- Tokenisasi menggunakan `rouge_score.tokenize.tokenize(text, None)`: *case folding* ke huruf kecil dan pemecahan berbasis pola non-alfanumerik (`[^a-z0-9]+`). Konfigurasi ini diterapkan identik untuk prediksi maupun referensi.

## 8. Rumus Precision, Recall, dan F1-Score

Untuk himpunan n-gram (atau panjang LCS pada ROUGE-L) antara ringkasan sistem ($S$) dan ringkasan referensi ($R$):

$$\text{Precision} = \frac{\text{Overlap}(S, R)}{|S|}, \qquad \text{Recall} = \frac{\text{Overlap}(S, R)}{|R|}, \qquad \text{F1-score} = \frac{2 \times \text{Precision} \times \text{Recall}}{\text{Precision} + \text{Recall}}$$

Apabila penyebut bernilai `0` (teks kosong atau tidak ada kecocokan), metrik dikembalikan sebagai `0.0`.

## 9. Hasil Evaluasi Setiap Artikel (Mode `provisional`)

| `article_id` | Judul Artikel | R-1 P | R-1 R | R-1 F1 | R-2 P | R-2 R | R-2 F1 | R-L P | R-L R | R-L F1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `8355494` | Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan | 0.4717 | 0.4202 | 0.4444 | 0.1333 | 0.1186 | 0.1256 | 0.2453 | 0.2185 | 0.2311 |
| `8355219` | 7 Selebritas yang Terbuka soal Pengalaman Hidup dengan Gangguan Bipolar | 0.3143 | 0.5893 | 0.4099 | 0.1196 | 0.2252 | 0.1562 | 0.1571 | 0.2946 | 0.2050 |
| `8355375` | 6 Manfaat Menonton Ulang Serial Favorit untuk Kesehatan Mental | 0.3750 | 0.5094 | 0.4320 | 0.1678 | 0.2286 | 0.1935 | 0.1736 | 0.2358 | 0.2000 |
| `8355321` | Black Mold Adalah Jamur di Dinding Rumah, Kenali Gejala dan Bahayanya | 0.4310 | 0.4132 | 0.4219 | 0.2087 | 0.2000 | 0.2043 | 0.2069 | 0.1983 | 0.2025 |
| `8355297` | Mantan Sudah Punya Pacar Baru? Ini 4 Cara agar Cepat Move On | 0.3468 | 0.3874 | 0.3660 | 0.0894 | 0.1000 | 0.0944 | 0.1290 | 0.1441 | 0.1362 |

## 10. Hasil Rata-Rata Keseluruhan (Macro-Average, `N = 5`)

| Metrik | Macro Precision | Macro Recall | Macro F1-Score | Status Evaluasi |
| --- | ---: | ---: | ---: | --- |
| **ROUGE-1** | `0.3878` (`0.387759`) | `0.4639` (`0.463900`) | `0.4149` (`0.414856`) | `provisional` |
| **ROUGE-2** | `0.1438` (`0.143782`) | `0.1745` (`0.174488`) | `0.1548` (`0.154807`) | `provisional` |
| **ROUGE-L** | `0.1824` (`0.182393`) | `0.2183` (`0.218294`) | `0.1950` (`0.194956`) | `provisional` |

## 11. Analisis Hasil

1. **Perbandingan Recall vs Precision**: Pada mayoritas artikel (`8355219`, `8355375`, `8355297`), nilai *recall* lebih tinggi daripada *precision* (macro R-1 Recall `0.4639` vs Precision `0.3878`), karena ringkasan ekstraktif TextRank (`6–11` kalimat) cenderung lebih panjang daripada ringkasan referensi manusia yang dipadatkan (`5` kalimat). Sebaliknya pada `8355494` dan `8355321`, *precision* sedikit melampaui *recall*.
2. **Artikel dengan R-1 tertinggi vs terendah**: `8355494` mencatat ROUGE-1 F1 tertinggi (`0.4444`) dan ROUGE-L F1 tertinggi (`0.2311`) karena kecocokan istilah spesifik (`23,4 persen`, `73,2 persen`, `70:20:10`, `Best Place to Work`), namun ROUGE-2 F1-nya relatif rendah (`0.1256`) karena struktur kalimat referensi diparafrasekan ulang dari beberapa paragraf sekaligus. Artikel `8355321` mencatat ROUGE-2 F1 tertinggi (`0.2043`) karena beberapa frasa gejala dan pencegahan (misalnya *"memicu reaksi alergi"*, *"sirkulasi udara"*) muncul hampir persis antara teks sumber dan referensi. Artikel `8355297` memiliki skor terendah di semua metrik (`R-1 F1 = 0.3660`, `R-2 F1 = 0.0944`, `R-L F1 = 0.1362`) karena referensi merangkum keempat poin langkah secara sintetik sedangkan TextRank mengambil banyak kalimat dari poin pertama (`idx=10, 11, 14, 18`).

## 12. Interpretasi ROUGE-1, ROUGE-2, dan ROUGE-L

- **ROUGE-1 (`F1 = 0.4149`)** menunjukkan sekitar ~39–46% kata/konsep utama pada referensi manusia tercakup secara leksikal oleh ringkasan ekstraktif TextRank.
- **ROUGE-2 (`F1 = 0.1548`)** bernilai jauh lebih rendah daripada ROUGE-1. Hal ini wajar karena Human Reference Summary ditulis secara parafrasa (*abstractive* oleh manusia), sedangkan TextRank memilih kalimat asli apa adanya (*extractive*), sehingga urutan dua kata berurutan sering berbeda meskipun maknanya serupa.
- **ROUGE-L (`F1 = 0.1950`)** mencerminkan kesamaan urutan kata terpanjang (*LCS*) di tingkat ringkasan keseluruhan; perbedaan urutan penyampaian dan penggabungan poin oleh manusia menurunkan skor LCS dibanding kecocokan unigram.

## 13. Keterbatasan Evaluasi

1. **Perbandingan Extractive vs Abstractive**: Metrik ROUGE berbasis pencocokan leksikal eksak (*exact string overlap*), sehingga tidak menangkap kesamaan sinonim maupun parafrasa semantik antara kalimat ekstraktif TextRank dan kalimat abstraktif referensi manusia.
2. **Ukuran Korpus Kecil**: Evaluasi hanya melibatkan `5` artikel berita kesehatan, sehingga hasilnya bersifat indikatif untuk studi kasus awal dan belum dapat digeneralisasikan secara statistik ke seluruh portal berita.
3. **Tokenisasi Tanpa Stemming Bahasa Indonesia**: Dengan `use_stemmer=False`, kata berimbuhan berbeda (misalnya `memengaruhi` vs `pengaruh`) dihitung tidak cocok; keputusan ini diambil sesuai aturan untuk menjaga presisi kata tanpa distorsi stemming, namun berpotensi menurunkan skor tumpang tindih leksikal.

## 14. Status Persetujuan Human Reference Summary

- **Status referensi saat ini**: `5/5` berstatus **`pending`** (`0` `reviewed`, `0` `approved`).
- **Status evaluasi**: **`provisional`** (`is_final = False`). Evaluasi final penelitian baru dapat dinyatakan sah apabila seluruh Human Reference Summary telah ditinjau dan disetujui (`annotation_status = "approved"`).

## 15. Ringkasan Output, Pengujian, dan Integritas Artefak

- **File Output Evaluasi**:
  - [data/output/rouge_evaluation.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/output/rouge_evaluation.json)
  - [data/output/rouge_evaluation_per_article.csv](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/output/rouge_evaluation_per_article.csv)
  - [data/output/rouge_evaluation_summary.csv](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/output/rouge_evaluation_summary.csv)
- **Pengujian (`pytest`)**: `83 passed, 1 skipped` (`tests/test_rouge_evaluator.py`: `6 passed`; `test_live_mysql_connection_and_crud_smoke` dilewati karena `DB_CONFIG["password"]` masih kosong).
- **Integritas Artefak Tahap 4–12**: Seluruh 10 file artefak JSON dari tahap sebelumnya diverifikasi menggunakan checksum **SHA-256** sebelum dan sesudah Tahap 13 dan seluruhnya cocok (`ALL_ARTIFACTS_UNCHANGED = True`).
