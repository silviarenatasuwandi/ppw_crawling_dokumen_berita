# Laporan Tahap 7 — Pembobotan Kata Menggunakan TF-IDF

## 1. Tujuan TF-IDF

Menghitung representasi vektor numerik untuk `227` kalimat dari `5` artikel aktual berita kesehatan Liputan6 pada [data/processed/article_sentences.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/article_sentences.json) menggunakan metode **Term Frequency–Inverse Document Frequency (TF-IDF)** sebagai dasar perhitungan Cosine Similarity pada tahap berikutnya.

## 2. File yang Dibuat atau Diubah

- [src/vectorization/tfidf.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/src/vectorization/tfidf.py) (diubah): Implementasi class `SentenceTfidfVectorizer` (dengan alias `TfidfVectorizer` agar tidak bertabrakan dengan `sklearn.feature_extraction.text.TfidfVectorizer`).
- [tests/test_tfidf.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/tests/test_tfidf.py) (dibuat): 10 pengujian unit dan konsistensi batch 5 artikel aktual.
- [data/processed/sentence_vectors.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/sentence_vectors.json) (dibuat): Hasil vektorisasi TF-IDF untuk 5 artikel dan 227 kalimat.
- [reports/LAPORAN_TFIDF.md](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/LAPORAN_TFIDF.md) (dibuat): Laporan lengkap Tahap 7.

*(Berkas `extracted_articles.json`, `processed_articles.json`, dan `article_sentences.json` tidak diubah atau ditimpa.)*

## 3. Library yang Digunakan

- **Scikit-learn (`1.6.1`)**: `sklearn.feature_extraction.text.TfidfVectorizer` digunakan pada metode verifikasi silang (`verify_with_sklearn`) untuk memastikan hasil normalisasi L2 identik hingga presisi mesin.
- **NumPy (`2.2.6`)**: Verifikasi selisih matriks vektor TF-IDF.
- **Modul standar Python**: `math`, `collections.Counter`, `json`, `pathlib`, `logging`.

## 4. Rumus TF, IDF, dan TF-IDF

Untuk setiap kata $t$ pada kalimat $d$ di dalam satu artikel dengan $N$ kalimat:

1. **Term Frequency (TF)**:
   $$\text{TF}(t, d) = \frac{\text{frekuensi kata } t \text{ dalam kalimat } d}{\text{jumlah token dalam kalimat } d}$$
   (jika kalimat tidak memiliki token, seluruh komponen `tf_values` bernilai `0.0`).
2. **Inverse Document Frequency (IDF)**:
   $$\text{IDF}(t) = \ln\left(\frac{N + 1}{\text{DF}(t) + 1}\right) + 1$$
   dengan $\text{DF}(t)$ adalah jumlah kalimat dalam artikel tersebut yang memuat kata $t$.
3. **TF-IDF sebelum normalisasi**:
   $$\text{TF-IDF}_{\text{raw}}(t, d) = \text{TF}(t, d) \times \text{IDF}(t)$$
4. **Normalisasi L2**:
   $$\mathbf{v}_d = \begin{cases} \dfrac{\mathbf{v}_{d,\text{raw}}}{\|\mathbf{v}_{d,\text{raw}}\|_2}, & \|\mathbf{v}_{d,\text{raw}}\|_2 > 0 \\ \mathbf{0}, & \|\mathbf{v}_{d,\text{raw}}\|_2 = 0 \end{cases}$$
   Karena $\text{TF}(t, d) = \text{count}(t, d) / |d|$ hanya berbeda faktor skalar konstan $1 / |d|$ terhadap $\text{count}(t, d)$, hasil normalisasi L2 memiliki nilai yang ekuivalen secara matematis dengan `sklearn.feature_extraction.text.TfidfVectorizer(smooth_idf=True, sublinear_tf=False, norm='l2')` (selisih maksimum terukur: `1.11e-16` di seluruh 5 artikel).

## 5. Strategi Pembobotan per Artikel

Pembobotan TF-IDF dijalankan **secara terpisah untuk setiap artikel** melalui `vectorize_article()`:

- Setiap kalimat diperlakukan sebagai satu dokumen di dalam artikel asalnya.
- Sumber token utama adalah `stemmed_tokens` (hasil preprocessing dan segmentasi Tahap 5–6).
- Vocabulary dan statistik $\text{DF}(t)$ / $\text{IDF}(t)$ dibangun **hanya dari kalimat-kalimat dalam artikel tersebut**, sehingga tidak pernah tercampur antarartikel.

## 6. Konfigurasi Vectorizer

- `norm = "l2"` (L2-norm = `1.0` untuk kalimat dengan fitur non-zero; `0.0` untuk vektor kosong)
- `token_source = "stemmed_tokens"`
- `vocabulary`: daftar kata unik terurut alfabetis per artikel
- Validasi numerik ketat: setiap nilai TF, IDF, TF-IDF, dan `vector_norm` diperiksa menggunakan `math.isfinite()` untuk menolak `NaN` dan `Infinity`.

## 7. Contoh Perhitungan dari Kalimat Aktual

Diambil dari artikel `8355494` (*Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan*, $N = 29$ kalimat), kalimat `8355494_0`:

- **Kalimat asli**: *"Liputan6.com, Jakarta - Obesitas dan diabetes masih menjadi persoalan kesehatan yang perlu mendapat perhatian serius di Indonesia."*
- **`stemmed_tokens` (`9` token)**: `['liputan6', 'com', 'jakarta', 'obesitas', 'diabetes', 'sehat', 'perhati', 'serius', 'indonesia']`
- Contoh komponen non-zero:
  - Kata `diabetes` (`indeks = 54`, $\text{TF} = 1/9 = 0.1111111111111111$, $\text{IDF} = 2.455287232606842$):
    - $\text{TF-IDF}_{\text{raw}} = 0.1111111111111111 \times 2.455287232606842 = 0.2728096925118713$
    - Setelah normalisasi L2: `tfidf = 0.25267514493228993`
  - Kata `obesitas` (`indeks = 122`, $\text{TF} = 0.1111111111111111$, $\text{IDF} = 2.6094379124341005$):
    - Setelah normalisasi L2: `tfidf = 0.2685388878172352`
  - Kata `liputan6` / `com` / `jakarta` ($\text{TF} = 0.1111111111111111$, $\text{IDF} = 3.70805020110221$):
    - Setelah normalisasi L2: `tfidf = 0.38159776564509834`
- **Norma vektor L2 (`vector_norm`)**: `0.9999999999999998` ($\approx 1.0$).

## 8. Jumlah Artikel dan Kalimat yang Diproses

- **Jumlah artikel diproses**: `5` (`0` duplikat dilewati)
- **Jumlah total kalimat**: `227` (`227` non-empty vectors, `0` empty vectors)
- **Total fitur non-zero**: `1.810` (rata-rata `7.97` fitur non-zero per kalimat)

## 9. Jumlah Vocabulary Setiap Artikel

| `article_id` | Judul Artikel | Kalimat | Ukuran Vocabulary | Vektor Kosong | Fitur Non-Zero (Min–Max) | Selisih Maks vs Scikit-learn |
| --- | --- | ---: | ---: | ---: | --- | ---: |
| `8355494` | Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan | 29 | 192 | 0 | `297` (`4–20`) | `1.11e-16` |
| `8355219` | 7 Selebritas yang Terbuka soal Pengalaman Hidup dengan Gangguan Bipolar | 55 | 247 | 0 | `494` (`3–16`) | `1.11e-16` |
| `8355375` | 6 Manfaat Menonton Ulang Serial Favorit untuk Kesehatan Mental | 45 | 176 | 0 | `346` (`2–15`) | `1.11e-16` |
| `8355321` | Black Mold Adalah Jamur di Dinding Rumah, Kenali Gejala dan Bahayanya | 54 | 185 | 0 | `367` (`1–16`) | `1.11e-16` |
| `8355297` | Mantan Sudah Punya Pacar Baru? Ini 4 Cara agar Cepat Move On | 44 | 158 | 0 | `306` (`3–14`) | `1.11e-16` |

## 10. Dimensi Vektor

Setiap kalimat dalam suatu artikel memiliki dimensi vektor yang identik dengan ukuran vocabulary artikel tersebut (`dimensi = len(vocabulary)`):

- `8355494`: `192` dimensi (`29` kalimat)
- `8355219`: `247` dimensi (`55` kalimat)
- `8355375`: `176` dimensi (`45` kalimat)
- `8355321`: `185` dimensi (`54` kalimat)
- `8355297`: `158` dimensi (`44` kalimat)

## 11. Contoh Hasil Vektor

Pada `sentence_id = "8355494_0"`, setiap entri memuat:
- `article_id`, `sentence_id`, `sentence_index`, `original_sentence`, `tokens`, `stemmed_tokens`
- `vocabulary` (`192` term), `tf_values` (`192` float), `idf_values` (`192` float), `tfidf_vector` (`192` float)
- `vector_norm`: `0.9999999999999998`
- `non_zero_features` (6 fitur pertama):
  - `{"index": 45, "term": "com", "tf": 0.1111111111111111, "idf": 3.70805020110221, "tfidf": 0.38159776564509834}`
  - `{"index": 54, "term": "diabetes", "tf": 0.1111111111111111, "idf": 2.455287232606842, "tfidf": 0.25267514493228993}`
  - `{"index": 77, "term": "indonesia", "tf": 0.1111111111111111, "idf": 2.455287232606842, "tfidf": 0.25267514493228993}`
  - `{"index": 85, "term": "jakarta", "tf": 0.1111111111111111, "idf": 3.70805020110221, "tfidf": 0.38159776564509834}`
  - `{"index": 113, "term": "liputan6", "tf": 0.1111111111111111, "idf": 3.70805020110221, "tfidf": 0.38159776564509834}`
  - `{"index": 122, "term": "obesitas", "tf": 0.1111111111111111, "idf": 2.6094379124341005, "tfidf": 0.2685388878172352}`

## 12. Validasi Norma Vektor

- Seluruh `227` kalimat memiliki `dimensi == len(vocabulary)` pada masing-masing artikel (`dim_ok=True`).
- Seluruh `227` kalimat memiliki fitur non-zero dan norma L2 tervalidasi berada pada `1.000000000000` (dalam toleransi `< 1e-12`, `norm_ok=True`).
- Seluruh nilai vektor finite tanpa `NaN` atau `Infinity` (`finite_ok=True`).
- Pengujian unit juga memverifikasi bahwa kalimat tanpa token menghasilkan `vector_norm = 0.0` (tidak dipaksa bernilai `1.0`).

## 13. Lokasi File JSON

Hasil TF-IDF tersimpan di:
[data/processed/sentence_vectors.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/sentence_vectors.json)

## 14. Hasil Pengujian

Perintah: `C:\Users\ASUS\AppData\Local\Programs\Python\Python311\python.exe -m pytest -v -rs tests/test_tfidf.py tests/test_sentence_splitter.py tests/test_preprocessing.py tests/test_extraction.py tests/test_crawler.py tests/test_database.py`

- `tests/test_tfidf.py`: **10 passed** (TF, IDF, TF-IDF + kesesuaian dengan scikit-learn, TF-IDF tak ternormalisasi, vektor kosong ber-norm 0, artikel 1 kalimat vs multi-kalimat, isolasi vocabulary & identitas antarartikel, penolakan NaN/Infinity, penyimpanan JSON + pemetaan tabel `sentence_vectors`, serta validasi batch 5 artikel aktual).
- `tests/test_sentence_splitter.py`: **7 passed**.
- `tests/test_preprocessing.py`: **7 passed**.
- `tests/test_extraction.py`: **7 passed**.
- `tests/test_crawler.py`: **7 passed**.
- `tests/test_database.py`: **9 passed, 1 skipped** (`test_live_mysql_connection_and_crud_smoke` dilewati karena `DB_CONFIG["password"]` belum diisi di `config.py`).
- **Total**: **47 passed, 1 skipped** dalam `6.11s`.

## 15. Kendala dan Keterbatasan

1. **Integrasi MySQL (`sentence_vectors`)**: Skema tabel `sentence_vectors` di `database/database.sql` (`run_id`, `sentence_id`, `vocabulary`, `tfidf_values`, `vector_norm`) telah didukung melalui `SentenceTfidfVectorizer.save_article_vectors_to_database()` dan `database/repository.py` (`insert_sentence_vectors`), namun belum dieksekusi ke MySQL live karena `DB_CONFIG["password"]` masih kosong di `config.py`.
2. **Ukuran berkas JSON penuh**: Karena setiap entri kalimat menyimpan vektor dense berdimensi penuh (`vocabulary`, `tf_values`, `idf_values`, `tfidf_vector`) sekaligus representasi sparse `non_zero_features` sesuai ketentuan format JSON, ukuran berkas `sentence_vectors.json` bertambah lebih besar dibandingkan representasi sparse murni, namun tetap efisien untuk skala artikel berita dan langsung siap dihitung pada tahap Cosine Similarity.
