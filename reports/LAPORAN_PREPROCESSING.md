# Laporan Tahap 5 — Preprocessing Teks Bahasa Indonesia

## 1. Tujuan Preprocessing

Membersihkan dan menormalisasi konten artikel berita kesehatan aktual hasil ekstraksi Tahap 4 ([data/extracted/extracted_articles.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/extracted/extracted_articles.json)) agar siap diproses pada tahap segmentasi kalimat, pembobotan TF-IDF, dan pemeringkatan TextRank, sambil menjaga keutuhan teks asli (`original_content`) dan tanda baca pemisah kalimat.

## 2. File yang Dibuat atau Diubah

- [src/preprocessing/cleaning.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/src/preprocessing/cleaning.py) (diubah): Implementasi pembersihan HTML/entitas, URL/email, karakter tidak relevan, normalisasi spasi/baris kosong, dan case folding.
- [src/preprocessing/stopwords.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/src/preprocessing/stopwords.py) (diubah): Pengelolaan daftar stopword bahasa Indonesia (Sastrawi + NLTK) dengan pengecualian istilah penting berita kesehatan (`HEALTH_PRESERVED_WORDS`).
- [src/preprocessing/tokenization.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/src/preprocessing/tokenization.py) (diubah): Implementasi tokenisasi kata (`tokenize_words`) dan stemming Sastrawi dengan pelacakan token asli (`stem_token`, `stem_tokens`, `stem_tokens_with_trace`).
- [src/preprocessing/preprocessor.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/src/preprocessing/preprocessor.py) (dibuat): Implementasi `TextPreprocessor` untuk pipeline end-to-end, pemrosesan batch anti-duplikasi, dan penyimpanan non-destruktif ke JSON.
- [config.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/config.py) (diubah): Penambahan `PROCESSED_DATA_DIR = "data/processed"`.
- [tests/test_preprocessing.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/tests/test_preprocessing.py) (diubah): Pengujian unit deterministik untuk seluruh komponen preprocessing.
- [data/processed/processed_articles.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/processed_articles.json) (dibuat): Hasil preprocessing 5 artikel aktual dari Tahap 4.
- [reports/LAPORAN_PREPROCESSING.md](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/LAPORAN_PREPROCESSING.md) (dibuat): Laporan hasil Tahap 5.

## 3. Library yang Digunakan

- **NLTK (`3.10.3`)**: `nltk.tokenize.word_tokenize` (menggunakan `punkt_tab`) dan `nltk.corpus.stopwords` (korpus `indonesian`).
- **Sastrawi**: `Sastrawi.StopWordRemover.StopWordRemoverFactory` dan `Sastrawi.Stemmer.StemmerFactory`.
- **Modul standar Python**: `html`, `re`, `json`, `pathlib`, `logging`, `functools`.

## 4. Urutan Preprocessing

Setiap artikel diproses oleh `TextPreprocessor` dalam urutan berikut tanpa mengubah `original_content`:

1. **Cleaning & Case Folding (`clean_text`)**: Dekode entitas HTML & hapus tag HTML tersisa -> hapus URL & email -> hapus karakter tidak relevan (tetap mempertahankan huruf, angka, spasi, baris paragraf, dan tanda baca kalimat seperti `.`, `,`, `!`, `?`, `:`, `;`, `-`) -> rapikan spasi & baris kosong -> ubah ke huruf kecil.
2. **Tokenization (`tokenize_words`)**: Memecah `cleaned_content` menjadi token kata, kata ber-strip, dan angka/desimal (`23,4`, `70:20:10`) tanpa token kosong atau tanda baca terpisah.
3. **Stopword Removal (`remove_stopwords`)**: Menyaring kata umum bahasa Indonesia sambil mempertahankan kata kunci negasi dan derajat klinis pada berita kesehatan.
4. **Stemming (`stem_tokens_with_trace`)**: Mengubah token tersaring menjadi kata dasar bahasa Indonesia menggunakan Sastrawi, sekaligus menyimpan `token_mapping` (`{"original": ..., "stemmed": ...}`).

## 5. Sumber Stopword

- **Sastrawi (`StopWordRemoverFactory().get_stop_words()`)**: `123` kata.
- **NLTK Indonesian (`stopwords.words("indonesian")`)**: `757` kata.
- **Pengecualian Domain Kesehatan (`HEALTH_PRESERVED_WORDS`, `13` kata)**: `tidak`, `bukan`, `belum`, `jangan`, `tanpa`, `tinggi`, `rendah`, `kurang`, `lebih`, `sangat`, `sering`, `jarang`, `selalu` — dipertahankan karena dalam berita kesehatan kata negasi dan pengukur derajat (misalnya *"gula darah tinggi"*, *"belum mengetahui"*, *"tidak boleh diabaikan"*) mengubah makna klinis kalimat.
- **Total stopword aktif**: `763` kata unik.

## 6. Metode Stemming

Menggunakan `Sastrawi.Stemmer.StemmerFactory().create_stemmer()` (berbasis algoritma Nazief & Adriani untuk bahasa Indonesia) yang dijalankan **setelah** tokenisasi dan stopword removal. Token numerik (seperti `23,4`, `2024`, `70:20:10`) dipertahankan apa adanya, pemetaan `original -> stemmed` disimpan di `token_mapping`, dan setiap error stemming per token ditangani dengan fallback ke token asli agar pemrosesan artikel tidak terhenti.

## 7. Contoh Teks Sebelum dan Sesudah Preprocessing (Artikel Aktual)

Sumber artikel: **Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan** (`article_id: 8355494`)

- **Original (`original_content`, cuplikan awal)**:
  > *"Liputan6.com, Jakarta - Obesitas dan diabetes masih menjadi persoalan kesehatan yang perlu mendapat perhatian serius di Indonesia. Sekitar satu dari empat orang dewasa mengalami obesitas. Di sisi lain, sebagian besar penyandang diabetes belum mengetahui kondisi kesehatannya."*
- **Cleaned (`cleaned_content`, cuplikan awal)**:
  > *"liputan6.com, jakarta - obesitas dan diabetes masih menjadi persoalan kesehatan yang perlu mendapat perhatian serius di indonesia. sekitar satu dari empat orang dewasa mengalami obesitas. di sisi lain, sebagian besar penyandang diabetes belum mengetahui kondisi kesehatannya."*
- **Tokens (`tokens[:12]`)**: `['liputan6', 'com', 'jakarta', 'obesitas', 'dan', 'diabetes', 'masih', 'menjadi', 'persoalan', 'kesehatan', 'yang', 'perlu']`
- **Filtered (`filtered_tokens[:12]`)**: `['liputan6', 'com', 'jakarta', 'obesitas', 'diabetes', 'kesehatan', 'perhatian', 'serius', 'indonesia', 'orang', 'dewasa', 'mengalami']`
- **Stemmed (`stemmed_tokens[:12]`)**: `['liputan6', 'com', 'jakarta', 'obesitas', 'diabetes', 'sehat', 'perhati', 'serius', 'indonesia', 'orang', 'dewasa', 'alami']`

## 8. Jumlah Artikel yang Diproses

- **Total artikel diproses**: `5` artikel (`0` konten kosong, `0` duplikat dilewati).

| No | `article_id` | Judul Artikel | Token Sebelum (`word_count_before`) | Token Sesudah (`word_count_after`) |
| --- | --- | --- | ---: | ---: |
| 1 | `8355494` | Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan | 487 | 308 |
| 2 | `8355219` | 7 Selebritas yang Terbuka soal Pengalaman Hidup dengan Gangguan Bipolar | 844 | 499 |
| 3 | `8355375` | 6 Manfaat Menonton Ulang Serial Favorit untuk Kesehatan Mental | 603 | 348 |
| 4 | `8355321` | Black Mold Adalah Jamur di Dinding Rumah, Kenali Gejala dan Bahayanya | 571 | 370 |
| 5 | `8355297` | Mantan Sudah Punya Pacar Baru? Ini 4 Cara agar Cepat Move On | 623 | 310 |

## 9. Jumlah Token Sebelum dan Sesudah Preprocessing

- **Total token sebelum stopword removal & stemming (`total_words_before`)**: `3.128` token.
- **Total token sesudah stopword removal & stemming (`total_words_after`)**: `1.835` token (reduksi `1.293` token / `41,34%`).

## 10. Lokasi Hasil JSON

Hasil preprocessing tersimpan di:
[data/processed/processed_articles.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/processed_articles.json)

## 11. Hasil Pengujian Otomatis

Perintah: `C:\Users\ASUS\AppData\Local\Programs\Python\Python311\python.exe -m pytest -v -rs tests/test_preprocessing.py tests/test_extraction.py tests/test_crawler.py tests/test_database.py`

- `tests/test_preprocessing.py`: **7 passed** (case folding, pembersihan URL/HTML, normalisasi spasi, tokenisasi konsisten & angka, stopword removal dengan pelestarian istilah kesehatan, stemming Sastrawi & ketahanan error, urutan pipeline, konten kosong, pemrosesan batch anti-duplikasi, dan penyimpanan JSON non-destruktif).
- `tests/test_extraction.py`: **7 passed**.
- `tests/test_crawler.py`: **7 passed**.
- `tests/test_database.py`: **9 passed, 1 skipped** (`test_live_mysql_connection_and_crud_smoke` dilewati karena password MySQL belum diisi di `config.py`).
- **Total**: **30 passed, 1 skipped** dalam `4.10s`.

## 12. Kendala

1. **Keterbatasan Skema Database untuk Penyimpanan Tahap 5**: Pada `database/database.sql`, tabel `articles` hanya menyimpan `content` mentah/ekstraksi (tidak memiliki kolom `cleaned_content`, `processed_text`, `word_count_before`, maupun `word_count_after`), sedangkan tabel `article_sentences` menyimpan hasil preprocessing **per kalimat** yang bergantung pada `run_id` (`processing_runs`) dan tahap segmentasi kalimat (belum dikerjakan di Tahap 5). Sesuai aturan, tidak dibuat tabel/kolom baru dan hasil preprocessing tingkat artikel disimpan ke `data/processed/processed_articles.json`.
2. **Koneksi MySQL Live**: `DB_CONFIG["password"]` di `config.py` masih kosong sehingga uji koneksi live ke `localhost:3307/textrank_db` dilewati (`1045 Access denied`).
3. **NLTK `punkt_tab` Bahasa Indonesia**: Paket `punkt_tab` NLTK tidak menyediakan subdirektori `indonesian/`, sehingga `word_tokenize(text)` dijalankan dengan konfigurasi default (yang bekerja bersih pada aksara Latin dan tanda baca bahasa Indonesia tanpa fallback warning).
