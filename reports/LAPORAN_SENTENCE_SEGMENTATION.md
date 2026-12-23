# Laporan Tahap 6 — Sentence Segmentation (Pemisahan Kalimat)

## 1. Tujuan

Memecah teks artikel berita kesehatan berbahasa Indonesia dari hasil Tahap 4/5 ([data/processed/processed_articles.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/processed_articles.json)) menjadi kalimat-kalimat individual yang terurut (`sentence_index` dimulai dari `0`), mempertahankan teks asli kalimat (`original_sentence`), serta menghubungkan setiap kalimat dengan representasi token hasil preprocessing (`tokens`, `filtered_tokens`, `stemmed_tokens`) sebagai dasar pembentukan node pada tahap TF-IDF dan TextRank.

## 2. Metode Pemisahan Kalimat

Segmentasi dilakukan pada `original_content` (bukan `processed_text` yang sudah kehilangan tanda baca) menggunakan pendekatan **Paragraph-aware Rule-based Regex dengan Masking Sementara** di [src/preprocessing/sentence_splitter.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/src/preprocessing/sentence_splitter.py):

- **Alasan pemilihan dibanding NLTK Punkt standar**: Paket `punkt_tab` NLTK tidak menyediakan model bahasa Indonesia, sehingga Punkt standar berbahasa Inggris tidak mengenali singkatan akademik/gelar/jurnalistik Indonesia (`S.Kom.`, `M.Kes.`, `dkk.`, `dll.`, `dsb.`, `dr.`, `Jl.`), maupun pola penomoran daftar artikel (`1. Selena Gomez`) dan domain berita (`Liputan6.com`).
- **Alur pemisahan**:
  1. Memecah teks berdasarkan batas paragraf (`\n+`) terlebih dahulu sehingga judul/subjudul daftar tanpa titik akhir tetap terpisah dari paragraf berikutnya.
  2. Melakukan *masking* sementara terhadap titik yang bukan penanda akhir kalimat.
  3. Memecah paragraf hanya pada tanda akhir kalimat (`.`, `!`, `?`, atau elipsis) yang boleh diikuti penutup kutip/kurung apabila diikuti spasi dan awal kalimat baru (huruf kapital, angka, atau pembuka kutip/kurung).
  4. Memulihkan seluruh token *placeholder* agar `original_sentence` identik 100% dengan teks sumber.
  5. Memvalidasi kalimat (membuang string kosong/tanpa alfanumerik dan duplikat berulang, namun tetap mempertahankan kalimat pendek bermakna).
  6. Menjalankan pembersihan (`clean_sentence`), tokenisasi (`tokenize_words`), penghapusan stopword (`remove_stopwords`), dan stemming Sastrawi (`stem_tokens`) per kalimat.

## 3. Penanganan Singkatan, Angka, Tanggal, Kutipan, dan Tanda Baca

- **Singkatan & gelar**: Melindungi `Dr.`, `dr.`, `drg.`, `Prof.`, `Ir.`, `H.`, `Hj.`, `S.Kom.`, `S.Ked.`, `M.Kes.`, `Ph.D.`, `Sp.PD.`, `dkk.`, `dll.`, `dsb.`, `No.`, `Jl.`, `Tgl.`, `a.n.`, `s.d.`, `RS.`, `PT.`, `Tbk.`, serta inisial berurutan seperti `A. B.`.
- **Angka desimal, ribuan & tanggal**: Titik di antara angka (`23.4`, `1.500`, `17.12.2026`) dilindungi dengan `_NUMBER_DOT_RE` (`(?<=\d)\.(?=\d)`).
- **Domain & penomoran daftar**: Pola domain (`Liputan6.com`, `.co.id`, `.go.id`) dan penomoran awal baris (`1. `, `2. `) dilindungi agar tidak terpecah.
- **Kutipan, tanda tanya, tanda seru, dan kurung**: Kutipan langsung dengan tanda baca di dalam petik dan diikuti atribusi huruf kecil (seperti `"...," Kata Adhika` atau `"..." kata dr. Sari`) tidak dipotong sebelum atribusi.

## 4. File yang Dibuat atau Diubah

- [src/preprocessing/sentence_splitter.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/src/preprocessing/sentence_splitter.py) (diubah): Implementasi `SentenceSplitter` (`split_sentences()`, `clean_sentence()`, `validate_sentences()`, `validate_sentences_with_stats()`, `segment_article()`, `segment_batch()`, `save_sentences_to_json()`, `segment_processed_file()`, `save_article_to_database()`) beserta fungsi tingkat modul.
- [tests/test_sentence_splitter.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/tests/test_sentence_splitter.py) (dibuat): 7 pengujian unit untuk seluruh skenario segmentasi kalimat dan pemetaan database.
- [data/processed/article_sentences.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/article_sentences.json) (dibuat): Hasil segmentasi kalimat aktual dari 5 artikel.
- [reports/LAPORAN_SENTENCE_SEGMENTATION.md](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/LAPORAN_SENTENCE_SEGMENTATION.md) (dibuat): Laporan hasil Tahap 6.

*(Catatan: [processed_articles.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/processed_articles.json) tidak diubah atau ditimpa.)*

## 5. Contoh Hasil Segmentasi dari Artikel Aktual

- **Artikel `8355494` — *Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan***:
  - `[0]` (`17` kata): *"Liputan6.com, Jakarta - Obesitas dan diabetes masih menjadi persoalan kesehatan yang perlu mendapat perhatian serius di Indonesia."*
  - `[4]` (`14` kata): *"Survei Kesehatan Indonesia (SKI) 2023 mencatat prevalensi obesitas pada orang dewasa mencapai 23,4 persen."*
  - `[12]` (`24` kata): *"\" Driving Change for Lasting Health adalah purpose kami sebagai organisasi, yang menuntun cara kami bekerja setiap hari,\" Kata Adhika, Senin, 14 Desember 2026."*
- **Artikel `8355219` — *7 Selebritas yang Terbuka soal Pengalaman Hidup dengan Gangguan Bipolar***:
  - `[4]` (`3` kata): *"1. Selena Gomez"*
  - `[5]` (`13` kata): *"Penyanyi sekaligus aktris cilik itu mengungkapkan bahwa dirinya didiagnosis gangguan bipolar pada 2020."*
- **Artikel `8355375` — *6 Manfaat Menonton Ulang Serial Favorit untuk Kesehatan Mental***:
  - `[0]` (`16` kata): *"Liputan6.com, Jakarta - Pernah merasa lebih nyaman menonton serial yang sama berkali-kali daripada mencoba tayangan baru?"*

## 6. Statistik Seluruh Artikel Aktual

| Metrik | Nilai Aktual |
| --- | ---: |
| Jumlah artikel diproses (`articles_processed`) | `5` |
| Artikel duplikat dilewati (`duplicate_articles_skipped`) | `0` |
| Total kalimat (`total_sentences`) | `227` |
| Rata-rata kalimat per artikel (`average_sentences_per_article`) | `45.4` |
| Total kata/token (`total_words`) | `3.128` |
| Rata-rata kata per kalimat (`average_words_per_sentence`) | `13.78` |
| Kata minimum per kalimat (`min_words_per_sentence`) | `1` |
| Kata maksimum per kalimat (`max_words_per_sentence`) | `30` |
| Kalimat kosong dilewati (`empty_sentences_skipped`) | `0` |
| Kalimat duplikat dilewati (`duplicate_sentences_skipped`) | `0` |
| Kalimat gagal diproses (`failed_sentences_count`) | `0` |

### Rincian per Artikel

| `article_id` | Judul Artikel | Kalimat | Total Kata | Rata-rata Kata/Kalimat | Min | Max |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `8355494` | Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan | 29 | 487 | 16.79 | 8 | 29 |
| `8355219` | 7 Selebritas yang Terbuka soal Pengalaman Hidup dengan Gangguan Bipolar | 55 | 844 | 15.35 | 3 | 29 |
| `8355375` | 6 Manfaat Menonton Ulang Serial Favorit untuk Kesehatan Mental | 45 | 603 | 13.40 | 4 | 30 |
| `8355321` | Black Mold Adalah Jamur di Dinding Rumah, Kenali Gejala dan Bahayanya | 54 | 571 | 10.57 | 1 | 26 |
| `8355297` | Mantan Sudah Punya Pacar Baru? Ini 4 Cara agar Cepat Move On | 44 | 623 | 14.16 | 5 | 29 |

## 7. Struktur Output JSON

Hasil tersimpan di [data/processed/article_sentences.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/article_sentences.json) dengan struktur:

```json
{
  "generated_at": "...",
  "statistics": { "...": "..." },
  "articles": [
    {
      "article_id": "8355494",
      "url": "...",
      "title": "...",
      "sentence_count": 29,
      "sentences": [
        {
          "article_id": "8355494",
          "sentence_id": "8355494_0",
          "sentence_index": 0,
          "original_sentence": "...",
          "cleaned_sentence": "...",
          "tokens": ["..."],
          "filtered_tokens": ["..."],
          "stemmed_tokens": ["..."],
          "word_count": 17
        }
      ]
    }
  ]
}
```

## 8. Hasil Pengujian Otomatis

Perintah: `C:\Users\ASUS\AppData\Local\Programs\Python\Python311\python.exe -m pytest -v -rs tests/test_sentence_splitter.py tests/test_preprocessing.py tests/test_extraction.py tests/test_crawler.py tests/test_database.py`

- `tests/test_sentence_splitter.py`: **7 passed** (pemisahan kalimat & paragraf, singkatan/gelar/angka desimal/tanggal, tanda tanya/seru/petik/kurung, pelestarian kalimat pendek & penghapusan kalimat kosong/duplikat, urutan & keterlacakan token, isolasi antarartikel & penyimpanan JSON, serta pemetaan `save_article_to_database` ke skema `article_sentences`).
- `tests/test_preprocessing.py`: **7 passed**.
- `tests/test_extraction.py`: **7 passed**.
- `tests/test_crawler.py`: **7 passed**.
- `tests/test_database.py`: **9 passed, 1 skipped** (`test_live_mysql_connection_and_crud_smoke` dilewati karena `DB_CONFIG["password"]` belum diisi di `config.py`).
- **Total**: **37 passed, 1 skipped** dalam `4.30s`.

## 9. Keterbatasan Metode & Status Integrasi Database

1. **Keterbatasan aturan singkatan**: Singkatan di luar daftar `_ABBREVIATIONS` yang diakhiri titik dan langsung diikuti kata kapital dapat dianggap akhir kalimat; daftar `_ABBREVIATIONS` bersifat modular sehingga mudah ditambah bila ditemukan singkatan baru pada korpus lanjutan.
2. **Kalimat yang dimulai huruf kecil setelah titik**: Pemisahan mensyaratkan karakter awal kalimat baru berupa huruf kapital, angka, atau pembuka kutip/kurung agar kutipan dan singkatan tidak terpotong keliru.
3. **Integrasi MySQL**: Fungsi pemetaan `SentenceSplitter.save_article_to_database()` telah disiapkan dan terverifikasi terhadap `database/repository.py` (`insert_article_sentences`), namun belum dijalankan ke MySQL live karena password `DB_CONFIG` di `config.py` belum dikonfigurasi. Seluruh hasil aktual tersimpan aman di `data/processed/article_sentences.json` dan siap digunakan untuk tahap TF-IDF.
