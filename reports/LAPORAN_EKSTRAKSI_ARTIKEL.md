# Laporan Tahap 4 — Ekstraksi Konten Artikel Berita Liputan6 Kesehatan

## 1. Tujuan Tahap

Mengimplementasikan modul ekstraksi konten artikel secara mendalam (*deep article extraction*) pada portal **Liputan6 Kesehatan** (`https://kesehatan.liputan6.com/`) untuk memperoleh judul, metadata, serta paragraf isi utama artikel secara lengkap dan bersih dari elemen nonartikel (navigasi, iklan, rekomendasi *"Baca Juga"*, dan caption foto), sehingga siap diproses pada tahap preprocessing teks dan TextRank.

## 2. File yang Dibuat atau Diubah

- [src/extraction/article_extractor.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/src/extraction/article_extractor.py) (diubah): Implementasi class `ArticleExtractor` dan exception `ArticleExtractionError`.
- [database/repository.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/database/repository.py) (diubah): Penambahan `update_article_extraction()` dan `upsert_extracted_article()` untuk memperbarui konten/metadata artikel tanpa duplikasi URL.
- [config.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/config.py) (diubah): Penambahan konstanta `EXTRACTED_DATA_DIR = "data/extracted"`.
- [tests/test_extraction.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/tests/test_extraction.py) (diubah): Implementasi pengujian unit dan integrasi mock untuk ekstraksi artikel.
- [tests/test_database.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/tests/test_database.py) (diubah): Penambahan unit test `test_upsert_extracted_article_updates_existing_or_inserts_new`.
- [data/extracted/extracted_articles.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/extracted/extracted_articles.json) (dibuat): Hasil ekstraksi aktual 5 artikel Liputan6 Kesehatan dalam format JSON.
- [reports/LAPORAN_EKSTRAKSI_ARTIKEL.md](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/LAPORAN_EKSTRAKSI_ARTIKEL.md) (dibuat): Laporan hasil Tahap 4.

## 3. Metode Ekstraksi

Ekstraksi dilakukan oleh `ArticleExtractor` berdasarkan pengamatan struktur DOM aktual halaman artikel `kesehatan.liputan6.com`:

- **Validasi halaman artikel (`is_valid_article_html`)**: Memeriksa format URL artikel kesehatan (`URLCollector.is_valid_article_url`), sinyal artikel (`og:type == "article"`, JSON-LD `NewsArticle`/`Article`, atau kontainer `.article-content-body__item-content`), dan subkanal `adx:sections` agar halaman nonartikel atau nonkesehatan ditolak.
- **Ekstraksi konten utama (`extract_article_content`)**: Mengambil seluruh blok kontainer `.article-content-body__item-content` (dengan fallback `[itemprop='articleBody']` dan `<article>`), lalu mengklon kontainer sebelum membuang elemen pengganggu agar struktur HTML asli tidak termutasi. Paragraf/subjudul diambil dari tag `<p>`, `<h2>`, `<h3>`, dan `<li>` sesuai urutan kemunculan asli.

## 4. Sumber Metadata

Seluruh metadata diambil langsung dari halaman HTML tanpa mengarang nilai yang tidak tersedia (`None` / `NULL` jika tidak ditemukan):

- **Judul (`extract_title`)**: `h1.read-page--header--title` / `h1.entry-title` / `h1`, fallback JSON-LD `headline`, lalu `meta[property='og:title']` / `meta[name='title']`.
- **Penulis (`extract_author`)**: `.read-page-box__author__name` / `.read-page--header--author__name` / `[rel='author']`, fallback JSON-LD `author`, lalu `meta[name='author']`.
- **Tanggal Publikasi (`extract_published_date`)**: `meta[property='article:published_time']`, fallback JSON-LD `datePublished`, lalu `time[datetime]` (diparsing sebagai ISO-8601).
- **Kategori (`extract_category`)**: `meta[name='adx:sections']` / `meta[property='article:section']`, fallback JSON-LD `articleSection`, lalu segmen subkanal pada path URL.
- **URL Kanonik (`extract_metadata`)**: `meta[property='og:url']` apabila valid sebagai URL artikel Liputan6 Kesehatan, atau URL hasil normalisasi `URLCollector.normalize_url()`.

## 5. Strategi Pembersihan Konten

1. **Penghapusan elemen DOM pengganggu sebelum pembacaan teks**: Menghapus `script`, `style`, `noscript`, `iframe`, `svg`, `nav`, `header`, `footer`, `aside`, `figure`, `figcaption`, `.baca-juga` / `[class*='baca-juga']`, `.advertisement-placeholder` / `[class*='advertisement']`, `.article-content-body__item-media`, `.read-page--top-media`, `.read-page--photo-gallery--item`, `.read-page--paging`, serta elemen `[class*='related']`, `[class*='comment']`, `[class*='promo']`, `[class*='share']`, dan `[class*='social']`.
2. **Normalisasi spasi & penyaringan baris promo (`clean_article_content`)**: Mengubah karakter `\xa0` (NBSP) dan spasi berlebih menjadi spasi tunggal, menyaring baris promo/iklan yang lolos dalam `<p>` (seperti `Advertisement`, `Perbesar`, `BACA JUGA: ...`, `Simak Video...`, `Foto: ...`), tanpa mengubah tanda baca, huruf kapital, atau melakukan preprocessing TextRank.
3. **Deduplikasi paragraf**: Menghapus paragraf duplikat dengan mempertahankan urutan kemunculan asli dan memisahkan tiap paragraf secara konsisten menggunakan `\n\n`.

## 6. Contoh Hasil Ekstraksi Aktual

Dari 5 artikel aktual yang diekstrak dari `https://kesehatan.liputan6.com/` pada 17 Desember 2026:

1. **Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan**
   - URL: `https://kesehatan.liputan6.com/info-sehat/read/8355494/tantangan-obesitas-dan-diabetes-membutuhkan-perubahan-berkelanjutan`
   - Kategori: `kesehatan/info-sehat` | Penulis: `Aditya Eka Prawira` | Terbit: `2026-12-17 11:00:00`
   - Jumlah paragraf: `16` (`16` unik) | Panjang karakter: `3.861` | HTML/iklan tersisa: tidak ada
   - Cuplikan paragraf awal: *"Liputan6.com, Jakarta - Obesitas dan diabetes masih menjadi persoalan kesehatan yang perlu mendapat perhatian serius di Indonesia. Sekitar satu dari empat orang dewasa mengalami obesitas..."*
2. **7 Selebritas yang Terbuka soal Pengalaman Hidup dengan Gangguan Bipolar**
   - URL: `https://kesehatan.liputan6.com/psikologi/read/8355219/7-selebritas-yang-terbuka-soal-pengalaman-hidup-dengan-gangguan-bipolar`
   - Kategori: `kesehatan/psikologi` | Penulis: `Alia Nurajijah` | Terbit: `2026-12-17 10:00:38`
   - Jumlah paragraf: `36` (`36` unik) | Panjang karakter: `6.668` | HTML/iklan tersisa: tidak ada
3. **6 Manfaat Menonton Ulang Serial Favorit untuk Kesehatan Mental**
   - URL: `https://kesehatan.liputan6.com/psikologi/read/8355375/6-manfaat-menonton-ulang-serial-favorit-untuk-kesehatan-mental`
   - Kategori: `kesehatan/psikologi` | Penulis: `Alia Nurajijah` | Terbit: `2026-12-17 09:00:00`
   - Jumlah paragraf: `25` (`25` unik) | Panjang karakter: `4.704` | HTML/iklan tersisa: tidak ada
4. **Black Mold Adalah Jamur di Dinding Rumah, Kenali Gejala dan Bahayanya**
   - URL: `https://kesehatan.liputan6.com/info-sehat/read/8355321/black-mold-adalah-jamur-di-dinding-rumah-kenali-gejala-dan-bahayanya`
   - Kategori: `kesehatan/info-sehat` | Penulis: `Alia Nurajijah` | Terbit: `2026-12-17 07:00:00`
   - Jumlah paragraf: `33` (`33` unik) | Panjang karakter: `4.323` | HTML/iklan tersisa: tidak ada
5. **Mantan Sudah Punya Pacar Baru? Ini 4 Cara agar Cepat Move On**
   - URL: `https://kesehatan.liputan6.com/relationship/read/8355297/mantan-sudah-punya-pacar-baru-ini-4-cara-agar-cepat-move-on`
   - Kategori: `kesehatan/relationship` | Penulis: `Alia Nurajijah` | Terbit: `2026-12-17 06:00:00`
   - Jumlah paragraf: `26` (`26` unik) | Panjang karakter: `4.863` | HTML/iklan tersisa: tidak ada

## 7. Ringkasan Kuantitatif Ekstraksi Batch Aktual

- **Total URL diproses (`URLCollector` aktual)**: `5`
- **Jumlah artikel berhasil diekstraksi**: `5`
- **Jumlah artikel gagal diekstraksi**: `0`
- **Jumlah artikel disimpan ke JSON (`data/extracted/extracted_articles.json`)**: `5`
- **Jumlah artikel berhasil disimpan ke MySQL**: `0` (koneksi ke `localhost:3307/textrank_db` gagal dengan error `1045 (28000): Access denied for user 'root'@'localhost' (using password: NO)` karena `DB_CONFIG["password"]` di `config.py` belum diisi).

## 8. Hasil Pengujian Otomatis

Perintah: `C:\Users\ASUS\AppData\Local\Programs\Python\Python311\python.exe -m pytest -v -rs tests/test_extraction.py tests/test_crawler.py tests/test_database.py`

- `tests/test_extraction.py`: **7 passed** (ekstraksi judul/penulis/tanggal/kategori/konten, pembersihan navigasi/iklan/caption/duplikat, penanganan metadata kosong, HTML tidak valid & nonartikel, HTTP error & timeout, penyimpanan repository & pencegahan duplikasi, serta fallback JSON saat MySQL tidak tersedia).
- `tests/test_crawler.py`: **7 passed**.
- `tests/test_database.py`: **9 passed, 1 skipped** (`test_live_mysql_connection_and_crud_smoke` dilewati karena password MySQL belum diisi di `config.py`).
- **Total**: **23 passed, 1 skipped** dalam `0.46s`.
