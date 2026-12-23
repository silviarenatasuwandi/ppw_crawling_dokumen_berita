# Laporan Tahap 8 — Perhitungan Cosine Similarity

## 1. Tujuan Metode

Mengukur tingkat kemiripan semantik/leksikal antarvektor TF-IDF kalimat di dalam setiap artikel berita kesehatan menggunakan **Cosine Similarity** terhadap input [data/processed/sentence_vectors.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/sentence_vectors.json). Hasil matriks dan pasangan kemiripan menjadi dasar pembentukan graph kalimat pada tahap berikutnya.

## 2. Rumus Matematika

Untuk dua vektor TF-IDF kalimat $\mathbf{A}$ dan $\mathbf{B}$ pada vocabulary artikel yang sama:

$$\cos(\mathbf{A}, \mathbf{B}) = \frac{\mathbf{A} \cdot \mathbf{B}}{\|\mathbf{A}\| \times \|\mathbf{B}\|}$$

Keterangan:
- $\mathbf{A} \cdot \mathbf{B} = \sum_{k=1}^{V} A_k B_k$ (*dot product*).
- $\|\mathbf{A}\| = \sqrt{\sum_{k=1}^{V} A_k^2}$ dan $\|\mathbf{B}\| = \sqrt{\sum_{k=1}^{V} B_k^2}$ (norma L2).
- Apabila salah satu atau kedua vektor bernilai nol ($\|\mathbf{A}\| = 0$ atau $\|\mathbf{B}\| = 0$), nilai similarity dikembalikan sebagai `0.0` tanpa pembagian nol.
- Karena vektor TF-IDF bersifat nonnegatif dan telah ternormalisasi L2, seluruh skor berada pada rentang `[0.0, 1.0]`.

## 3. Strategi Perhitungan per Artikel

- Perhitungan dilakukan **terpisah per artikel** (`calculate_article_similarity()`): kalimat dari artikel berbeda tidak pernah dibandingkan.
- Hanya pasangan unik `(i, j)` dengan syarat `i < j` yang disimpan ke daftar `pairs`, sehingga:
  - Tidak ada pasangan *self-similarity* `(i, i)` dalam daftar `pairs`.
  - Tidak ada pasangan terbalik duplikat `(j, i)`.
  - Jumlah pasangan untuk artikel berjumlah $N$ kalimat tepat memenuhi $\dfrac{N(N - 1)}{2}$.
- Seluruh pasangan tetap dipertahankan pada tahap ini (termasuk yang bernilai `0.0` atau rendah); penyaringan *edge* dilakukan pada tahap Graph Filtering.

## 4. File yang Dibuat atau Diubah

- [src/similarity/cosine_similarity.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/src/similarity/cosine_similarity.py) (diubah): Implementasi `CosineSimilarityCalculator` (`calculate_similarity()`, `calculate_pair_similarity()`, `calculate_similarity_matrix()`, `verify_with_sklearn()`, `validate_similarity_matrix()`, `calculate_article_similarity()`, `calculate_batch_similarity()`, `save_similarity_to_json()`, `calculate_from_vector_file()`, dan `save_article_similarity_to_database()`).
- [tests/test_similarity.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/tests/test_similarity.py) (dibuat): 7 pengujian unit dan konsistensi 5 artikel aktual.
- [data/processed/similarity_scores.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/similarity_scores.json) (dibuat): Hasil perhitungan matriks dan `5.258` pasangan similarity aktual.
- [reports/LAPORAN_COSINE_SIMILARITY.md](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/LAPORAN_COSINE_SIMILARITY.md) (dibuat): Laporan hasil Tahap 8.

*(Berkas `sentence_vectors.json`, `article_sentences.json`, `processed_articles.json`, dan `extracted_articles.json` tidak diubah.)*

## 5. Jumlah Kalimat dan Pasangan per Artikel

- **Total artikel diproses**: `5` (`0` duplikat dilewati)
- **Total kalimat**: `227`
- **Total pasangan unik dihitung**: `5.258` ($406 + 1485 + 990 + 1431 + 946$)

| `article_id` | Judul Artikel | Kalimat ($N$) | Pasangan $\frac{N(N-1)}{2}$ | Pasangan `= 0` | Pasangan `> 0` |
| --- | --- | ---: | ---: | ---: | ---: |
| `8355494` | Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan | 29 | 406 | 267 | 139 |
| `8355219` | 7 Selebritas yang Terbuka soal Pengalaman Hidup dengan Gangguan Bipolar | 55 | 1.485 | 874 | 611 |
| `8355375` | 6 Manfaat Menonton Ulang Serial Favorit untuk Kesehatan Mental | 45 | 990 | 652 | 338 |
| `8355321` | Black Mold Adalah Jamur di Dinding Rumah, Kenali Gejala dan Bahayanya | 54 | 1.431 | 1.031 | 400 |
| `8355297` | Mantan Sudah Punya Pacar Baru? Ini 4 Cara agar Cepat Move On | 44 | 946 | 635 | 311 |

## 6. Statistik Similarity Aktual

- **Total pasangan bernilai nol**: `3.459` (`65.79%`)
- **Total pasangan bernilai non-zero**: `1.799` (`34.21%`)
- **Minimum global**: `0.0`
- **Maksimum global**: `0.6596825534388863`
- **Rata-rata global**: `0.0381138233704449`

| `article_id` | Min | Maksimum | Rata-rata |
| --- | ---: | ---: | ---: |
| `8355494` | `0.000000` | `0.487836` | `0.038102` |
| `8355219` | `0.000000` | `0.534872` | `0.038855` |
| `8355375` | `0.000000` | `0.570692` | `0.041383` |
| `8355321` | `0.000000` | `0.659683` | `0.034298` |
| `8355297` | `0.000000` | `0.535898` | `0.039307` |

## 7. Contoh Pasangan Kalimat Aktual (Skor Tertinggi per Artikel)

1. **Artikel `8355494` (`8355494_25` ↔ `8355494_26`, skor = `0.487836`)**
   - Kalimat 25: *"Upaya membangun lingkungan kerja tersebut turut mendapat pengakuan melalui penghargaan Best Place to Work selama lima tahun berturut-turut pada 2021–2025."*
   - Kalimat 26: *"Pada 2025, perusahaan juga memperoleh penghargaan Best Place to Work for Women."*
2. **Artikel `8355219` (`8355219_35` ↔ `8355219_40`, skor = `0.534872`)**
   - Kalimat 35: *"Melalui Instagram pada 2022, Roan mengungkapkan bahwa kondisi tersebut cukup memengaruhi kehidupannya, termasuk ketika harus menjalani aktivitas promosi musik."*
   - Kalimat 40: *"Roan mengatakan bahwa gangguan bipolar memengaruhi kehidupannya sehari-hari dan menjadi bagian penting dari perjalanan musiknya."*
3. **Artikel `8355375` (`8355375_14` ↔ `8355375_19`, skor = `0.570692`)**
   - Kalimat 14: *"Mereka bahkan sudah mengetahui adegan penting yang akan muncul."*
   - Kalimat 19: *"Penonton sudah mengetahui bagaimana cerita berakhir, kapan adegan lucu muncul, hingga bagaimana konflik diselesaikan."*
4. **Artikel `8355321` (`8355321_31` ↔ `8355321_32`, skor = `0.659683`)**
   - Kalimat 31: *"Cara Mencegah Black Mold Tumbuh di Rumah"*
   - Kalimat 32: *"Mencegah pertumbuhan black mold dapat dimulai dengan menjaga rumah tetap kering dan memiliki sirkulasi udara yang baik."*
5. **Artikel `8355297` (`8355297_18` ↔ `8355297_43`, skor = `0.535898`)**
   - Kalimat 18: *"Ini merupakan bagian dari proses memahami bahwa hubungan telah berakhir dan kehidupan tetap berjalan."*
   - Kalimat 43: *"Proses ini tentang memberi kesempatan kepada diri sendiri untuk pulih, menerima masa lalu, dan kembali menjalani kehidupan tanpa terus membandingkan perjalanan dengan mantan."*

## 8. Validasi Matriks

Seluruh 5 matriks similarity lolos `validate_similarity_matrix()` dengan hasil:
- `is_symmetric = True` ($M_{ij} = M_{ji}$)
- `diagonal_valid = True` ($M_{ii} = 1.0$ untuk seluruh 227 kalimat non-zero)
- `range_valid = True` (seluruh nilai berada pada `[0.0, 1.0]`)
- `all_finite = True` (tidak ada `NaN` maupun `Infinity`, JSON disimpan dengan `allow_nan=False`)

## 9. Hasil Cross-Check Scikit-learn

Perbandingan matriks `CosineSimilarityCalculator` terhadap `sklearn.metrics.pairwise.cosine_similarity`:
- `8355494`: selisih maksimum = `2.22e-16`
- `8355219`: selisih maksimum = `4.44e-16`
- `8355375`: selisih maksimum = `2.22e-16`
- `8355321`: selisih maksimum = `4.44e-16`
- `8355297`: selisih maksimum = `4.44e-16`

## 10. Lokasi Output JSON

Hasil Cosine Similarity tersimpan di:
[data/processed/similarity_scores.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/similarity_scores.json)

## 11. Hasil Pengujian Otomatis

Perintah: `C:\Users\ASUS\AppData\Local\Programs\Python\Python311\python.exe -m pytest -v -rs tests/test_similarity.py tests/test_tfidf.py tests/test_sentence_splitter.py tests/test_preprocessing.py tests/test_extraction.py tests/test_crawler.py tests/test_database.py`

- `tests/test_similarity.py`: **7 passed** (vektor identik/ortogonal/parsial, vektor nol & ketidakcocokan dimensi, penolakan NaN/Infinity, simetri & diagonal matriks + cross-check scikit-learn, pasangan unik tanpa self/lintas artikel, penyimpanan JSON + pemetaan tabel `similarity_scores`, serta konsistensi 5 artikel aktual).
- `tests/test_tfidf.py`: **10 passed**.
- `tests/test_sentence_splitter.py`: **7 passed**.
- `tests/test_preprocessing.py`: **7 passed**.
- `tests/test_extraction.py`: **7 passed**.
- `tests/test_crawler.py`: **7 passed**.
- `tests/test_database.py`: **9 passed, 1 skipped** (`test_live_mysql_connection_and_crud_smoke` dilewati karena `DB_CONFIG["password"]` belum diisi di `config.py`).
- **Total**: **54 passed, 1 skipped** dalam `4.78s`.

## 12. Kendala dan Keterbatasan

1. **Integrasi MySQL (`similarity_scores`)**: Fungsi pemetaan `CosineSimilarityCalculator.save_article_similarity_to_database()` telah terintegrasi dan diuji dengan mock terhadap `repository.insert_similarity_scores()`, namun penyimpanan langsung ke MySQL belum dieksekusi karena `DB_CONFIG["password"]` di `config.py` masih kosong.
2. **Sparsity kemiripan antar kalimat**: Sebanyak `65.79%` pasangan (`3.459` dari `5.258`) memiliki skor `0.0` karena dua kalimat tersebut tidak berbagi kata dasar yang sama; hal ini wajar pada pencocokan leksikal berbasis TF-IDF dan akan disaring pada tahap pembentukan & filtering graph.
