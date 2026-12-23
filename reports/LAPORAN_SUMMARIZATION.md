# Laporan Tahap 11 — Sentence Extraction dan Penyusunan Ringkasan

## 1. Tujuan Tahap

Memilih kalimat terpenting dari hasil skor PageRank/TextRank ([data/processed/pagerank_scores.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/pagerank_scores.json)) dan menyusunnya menjadi ringkasan ekstraktif yang utuh, runtut sesuai urutan kemunculan asli dalam artikel sumber, serta tersimpan pada [data/output/summaries.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/output/summaries.json).

## 2. Konsep Extractive Summarization

*Extractive Summarization* menyusun ringkasan dengan **mengambil kalimat-kalimat asli** langsung dari dokumen sumber tanpa mengubah kata, makna, tanda baca, atau menghasilkan kalimat baru (*abstractive*). Keutuhan kalimat sumber dan ketertelusuran ke `sentence_id` dan `sentence_index` asli dijaga secara ketat.

## 3. Metode Pemilihan Kalimat Berdasarkan PageRank

Kalimat pada setiap artikel diberi skor kepentingan melalui algoritma PageRank (Tahap 10). Kalimat dengan skor PageRank tertinggi diprioritaskan karena memiliki keterhubungan kemiripan paling kuat terhadap kalimat-kalimat lain di dalam artikel yang sama.

## 4. Rumus Perhitungan Jumlah Kalimat Ringkasan

Untuk artikel dengan $N$ kalimat sumber:

$$k = \min\Big(N,\ \max\big(\lceil N \times \text{SUMMARY\_RATIO} \rceil,\ \text{MIN\_SUMMARY\_SENTENCES}\big)\Big)$$

- Menggunakan pembulatan ke atas (`math.ceil`).
- Jika hasil perhitungan $< 3$ dan $N \ge 3$, dipilih minimal `3` kalimat.
- Jika $N < 3$, seluruh $N$ kalimat digunakan.

## 5. Konfigurasi Rasio Ringkasan

Didefinisikan pada [config.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/config.py):
- `SUMMARY_RATIO = 0.20` (20%)
- `MIN_SUMMARY_SENTENCES = 3`
- `OUTPUT_DATA_DIR = "data/output"`

## 6. Proses Pemilihan Kalimat

1. Membaca `ranked_sentences` per `article_id` dari `pagerank_scores.json`.
2. Mengurutkan kalimat berdasarkan `(-pagerank_score, sentence_index)` secara deterministik.
3. Mengambil $k$ kalimat teratas tanpa duplikasi dan melewati kalimat kosong (`select_top_sentences()`).

## 7. Proses Pengembalian Urutan Asli

Setelah $k$ kalimat terpilih, daftar kalimat diurutkan ulang berdasarkan `sentence_index` secara *ascending* (`restore_original_order()`), lalu digabungkan menggunakan pemisah spasi tunggal (`build_summary_text()`) agar alur bacaan tetap mengikuti struktur logis artikel asli.

## 8. Statistik Ringkasan untuk 5 Artikel Aktual

- **Total artikel diringkas**: `5`
- **Total kalimat sumber**: `227`
- **Total kalimat ringkasan terpilih**: `46`
- **Rasio ringkasan gabungan**: `0.202643` (`20.26%`)
- **Seluruh artikel tervalidasi**: `True`

| `article_id` | Judul Artikel | Kalimat Sumber ($N$) | Kalimat Terpilih ($k$) | Rasio Aktual | Indeks Terpilih (`sentence_index`) |
| --- | --- | ---: | ---: | ---: | --- |
| `8355494` | Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan | 29 | 6 | `0.2069` | `[1, 6, 13, 19, 25, 27]` |
| `8355219` | 7 Selebritas yang Terbuka soal Pengalaman Hidup dengan Gangguan Bipolar | 55 | 11 | `0.2000` | `[3, 7, 20, 28, 32, 34, 36, 40, 42, 53, 54]` |
| `8355375` | 6 Manfaat Menonton Ulang Serial Favorit untuk Kesehatan Mental | 45 | 9 | `0.2000` | `[2, 5, 11, 13, 15, 23, 24, 26, 34]` |
| `8355321` | Black Mold Adalah Jamur di Dinding Rumah, Kenali Gejala dan Bahayanya | 54 | 11 | `0.2037` | `[2, 12, 13, 14, 18, 22, 27, 31, 32, 37, 50]` |
| `8355297` | Mantan Sudah Punya Pacar Baru? Ini 4 Cara agar Cepat Move On | 44 | 9 | `0.2045` | `[4, 6, 8, 10, 11, 14, 18, 33, 37]` |

## 9. Hasil Ringkasan Lengkap Setiap Artikel

### 1) Artikel `8355494` — *Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan*
- **Kalimat terpilih (`[idx | rank | score]`)**:
  - `[1 | Rank 6 | 0.050891]`: Sekitar satu dari empat orang dewasa mengalami obesitas.
  - `[6 | Rank 3 | 0.068647]`: Dari jumlah tersebut, 73,2 persen belum mengetahui bahwa mereka mengidap diabetes.
  - `[13 | Rank 2 | 0.084867]`: Lebih lanjut, dia, menambahkan,"Kami percaya, untuk dapat berkontribusi dalam menjawab kebutuhan pasien diabetes dan obesitas, kami perlu membangun organisasi yang memahami kebutuhan pasien serta memiliki kapabilitas yang relevan."
  - `[19 | Rank 5 | 0.059531]`: Sebanyak 70 persen pembelajaran berasal dari pengalaman kerja langsung, 20 persen dari interaksi dengan rekan kerja dan pemimpin, serta 10 persen melalui pelatihan formal.
  - `[25 | Rank 4 | 0.060607]`: Upaya membangun lingkungan kerja tersebut turut mendapat pengakuan melalui penghargaan Best Place to Work selama lima tahun berturut-turut pada 2021–2025.
  - `[27 | Rank 1 | 0.100732]`: Adhika mengatakan, pengembangan karyawan menjadi bagian penting dalam mendukung tujuan perusahaan.
- **Teks ringkasan akhir**:
  > Sekitar satu dari empat orang dewasa mengalami obesitas. Dari jumlah tersebut, 73,2 persen belum mengetahui bahwa mereka mengidap diabetes. Lebih lanjut, dia, menambahkan,"Kami percaya, untuk dapat berkontribusi dalam menjawab kebutuhan pasien diabetes dan obesitas, kami perlu membangun organisasi yang memahami kebutuhan pasien serta memiliki kapabilitas yang relevan." Sebanyak 70 persen pembelajaran berasal dari pengalaman kerja langsung, 20 persen dari interaksi dengan rekan kerja dan pemimpin, serta 10 persen melalui pelatihan formal. Upaya membangun lingkungan kerja tersebut turut mendapat pengakuan melalui penghargaan Best Place to Work selama lima tahun berturut-turut pada 2021–2025. Adhika mengatakan, pengembangan karyawan menjadi bagian penting dalam mendukung tujuan perusahaan.

### 2) Artikel `8355219` — *7 Selebritas yang Terbuka soal Pengalaman Hidup dengan Gangguan Bipolar*
- **Kalimat terpilih (`[idx | rank | score]`)**:
  - `[3 | Rank 2 | 0.040098]`, `[7 | Rank 4 | 0.037515]`, `[20 | Rank 10 | 0.029486]`, `[28 | Rank 5 | 0.036569]`, `[32 | Rank 6 | 0.033458]`, `[34 | Rank 3 | 0.037528]`, `[36 | Rank 8 | 0.031118]`, `[40 | Rank 1 | 0.052072]`, `[42 | Rank 9 | 0.030812]`, `[53 | Rank 11 | 0.028159]`, `[54 | Rank 7 | 0.032950]`
- **Teks ringkasan akhir**:
  > Melalui wawancara, dokumenter, hingga media sosial, mereka menceritakan perjalanan mendapatkan diagnosis, menjalani pengobatan, serta menghadapi tantangan dalam kehidupan sehari-hari. Aktris yang kini 34 tahun itu, mengatakan bahwa setelah bertahun-tahun mengalami berbagai hal, ia akhirnya memahami kondisi kesehatan mental yang dialaminya. Pengalamannya menjadi pengingat bahwa proses memahami dan menangani gangguan kesehatan mental dapat membutuhkan waktu serta dukungan yang berkelanjutan. Penyanyi legendaris asal Amerika Serikat Mariah Carey, mengungkapkan kepada publik pada 2018 bahwa dirinya telah didiagnosis mengalami gangguan bipolar tipe 2 hampir dua dekade sebelumnya. Carey berharap pengalamannya dapat membantu mengurangi stigma terhadap orang-orang yang hidup dengan gangguan kesehatan mental. Penyanyi dan penulis lagu Chappell Roan juga pernah membagikan pengalamannya mendapatkan diagnosis gangguan bipolar tipe 2. Ia menceritakan bahwa dirinya menjalani pengobatan dan terapi secara intensif. Roan mengatakan bahwa gangguan bipolar memengaruhi kehidupannya sehari-hari dan menjadi bagian penting dari perjalanan musiknya. Aktris sekaligus penulis Carrie Fisher, yang dikenal melalui perannya sebagai Princess Leia dalam Star Wars, mengetahui bahwa dirinya mengalami gangguan bipolar ketika berusia 24 tahun. Keterbukaan para selebritas tersebut menunjukkan bahwa gangguan bipolar dapat dialami oleh siapa saja, termasuk mereka yang memiliki karier dan kehidupan publik yang terlihat sukses. Mendapatkan diagnosis, menjalani penanganan, serta memperoleh dukungan dari lingkungan menjadi bagian penting dalam menghadapi kondisi kesehatan mental ini.

### 3) Artikel `8355375` — *6 Manfaat Menonton Ulang Serial Favorit untuk Kesehatan Mental*
- **Kalimat terpilih (`[idx | rank | score]`)**:
  - `[2 | Rank 4 | 0.037906]`, `[5 | Rank 1 | 0.044945]`, `[11 | Rank 6 | 0.036930]`, `[13 | Rank 9 | 0.035523]`, `[15 | Rank 8 | 0.036567]`, `[23 | Rank 2 | 0.044135]`, `[24 | Rank 7 | 0.036846]`, `[26 | Rank 3 | 0.038907]`, `[34 | Rank 5 | 0.037805]`
- **Teks ringkasan akhir**:
  > Di balik cerita dan karakter yang sudah familier, aktivitas ini dapat memberikan sejumlah manfaat bagi kesehatan mental , mulai dari membantu meredakan stres hingga memperbaiki suasana hati. Sebaliknya, serial yang sudah pernah ditonton menawarkan pengalaman yang lebih mudah dipahami karena penonton telah mengenal karakter, konflik, dan jalan ceritanya. Menonton serial baru membutuhkan konsentrasi untuk memahami alur cerita, mengenali karakter, dan mengikuti konflik yang berkembang. Penonton tidak perlu mengerahkan banyak energi untuk memahami jalan cerita. Menurut Clarissa Silva, kondisi ini dapat memberikan jeda bagi otak setelah seharian menerima berbagai rangsangan. Menonton ulang serial favorit juga dapat menjadi salah satu cara untuk mengelola emosi. Pengalaman mengikuti karakter dan perjalanan ceritanya membuat penonton memiliki keterikatan dengan situasi yang ditampilkan. Pengalaman emosional yang familier ini bisa membantu menghadirkan suasana lebih positif ketika sedang menghadapi situasi sulit. Mengikuti perjalanan karakter selama beberapa episode dapat membuat penonton merasa dekat dengan mereka.

### 4) Artikel `8355321` — *Black Mold Adalah Jamur di Dinding Rumah, Kenali Gejala dan Bahayanya*
- **Kalimat terpilih (`[idx | rank | score]`)**:
  - `[2 | Rank 9 | 0.033674]`, `[12 | Rank 11 | 0.031216]`, `[13 | Rank 5 | 0.036726]`, `[14 | Rank 8 | 0.033730]`, `[18 | Rank 6 | 0.035335]`, `[22 | Rank 10 | 0.031918]`, `[27 | Rank 1 | 0.048327]`, `[31 | Rank 3 | 0.043541]`, `[32 | Rank 2 | 0.045574]`, `[37 | Rank 7 | 0.034681]`, `[50 | Rank 4 | 0.043151]`
- **Teks ringkasan akhir**:
  > Selain membuat rumah terlihat kotor, black mold dapat memicu reaksi alergi hingga memperburuk gejala asma pada orang yang sensitif terhadap spora jamur. Gejala Paparan Black Mold yang Perlu Diwaspadai Paparan black mold dapat memicu reaksi alergi, khususnya pada orang yang memiliki sensitivitas terhadap spora jamur. Keluhan yang muncul umumnya berkaitan dengan saluran pernapasan dan iritasi pada mata maupun tenggorokan. Hidung berair. Kesulitan bernapas. Namun, orang yang sensitif dapat mengalami gejala seperti batuk, bersin, hidung tersumbat, dan iritasi mata. Cara Mencegah Black Mold Tumbuh di Rumah Mencegah pertumbuhan black mold dapat dimulai dengan menjaga rumah tetap kering dan memiliki sirkulasi udara yang baik. 2. Memperbaiki kebocoran air Perbaiki terlebih dahulu sumber air atau kelembapan yang memicu pertumbuhannya.

### 5) Artikel `8355297` — *Mantan Sudah Punya Pacar Baru? Ini 4 Cara agar Cepat Move On*
- **Kalimat terpilih (`[idx | rank | score]`)**:
  - `[4 | Rank 5 | 0.038347]`, `[6 | Rank 7 | 0.036773]`, `[8 | Rank 8 | 0.036528]`, `[10 | Rank 4 | 0.039509]`, `[11 | Rank 1 | 0.044731]`, `[14 | Rank 2 | 0.044246]`, `[18 | Rank 3 | 0.040782]`, `[33 | Rank 9 | 0.032943]`, `[37 | Rank 6 | 0.036923]`
- **Teks ringkasan akhir**:
  > Namun, perlu diingat bahwa setiap orang memiliki waktu pemulihan yang berbeda. Merasa sedih ketika mantan sudah punya pacar baru bukan berarti seseorang gagal move on . Meski demikian, penting untuk mengelolanya agar tidak terus mengganggu kesehatan mental dan aktivitas sehari-hari. 1. Terima Perasaan yang Muncul Langkah pertama untuk mulai move on adalah menerima emosi yang muncul. Apakah sedih karena merasa ditinggalkan, kecewa karena hubungan tidak berjalan sesuai harapan, atau justru marah ketika mengetahui mantan sudah bersama orang lain? Ini merupakan bagian dari proses memahami bahwa hubungan telah berakhir dan kehidupan tetap berjalan. Selain itu, seseorang mungkin masih sering membicarakan keburukan mantan saat berkencan atau terus menganggap hubungan sebelumnya sebagai hubungan yang sempurna. Mulailah dengan aktivitas sederhana yang dapat membantu menjaga kesehatan fisik dan mental.

## 10. Hasil Validasi

Seluruh 5 artikel lolos seluruh 9 indikator pemeriksaan di `validate_summary()`:
- `all_from_source = True`, `valid_sentence_ids = True`, `no_duplicates = True`, `no_empty_sentences = True`, `original_order_preserved = True`, `scores_match_source = True`, `count_matches_ratio = True`, `no_cross_article_leak = True`, `summary_text_exact_join = True`.

## 11. Temuan Kualitas Ringkasan (Pemeriksaan Manual)

1. **Alur & keterpaduan umum**: Semua ringkasan tidak mengandung kalimat terpotong maupun pencampuran lintas artikel, serta pengembalian urutan `sentence_index` membuat alur bacaan jauh lebih logis dibandingkan urutan skor PageRank.
2. **Pergeseran fokus ke segmen dengan kepadatan kata internal tinggi (Artikel `8355494`)**: Tiga kalimat terakhir (`idx=19, 25, 27`) membahas pengembangan karyawan dan penghargaan *Best Place to Work*, bukan isu medis obesitas/diabetes. Ini disebabkan TextRank murni mengukur keterhubungan leksikal antarkalimat di dalam artikel (klaster kalimat SDM berbagi banyak kata sama seperti *"perusahaan"*, *"karyawan"*, *"pengembangan"*), bukan relevansi langsung terhadap judul artikel.
3. **Referensi pronomina & heading pendek (Artikel `8355219`, `8355321`, `8355297`)**: Pada `8355219`, kalimat seperti *"Aktris yang kini 34 tahun itu..."* (`idx=7`) dan *"Ia menceritakan..."* (`idx=36`) kehilangan rujukan nama tokoh karena kalimat pembuka bagiannya tidak ikut terpilih. Pada `8355321`, heading/item pendek (`Gejala Paparan Black Mold yang Perlu Diwaspadai`, `Hidung berair.`, `2. Memperbaiki kebocoran air`) ikut terpilih karena berbagi kata kunci utama.

## 12. Hasil Pengujian Unit dan Regresi

Perintah: `C:\Users\ASUS\AppData\Local\Programs\Python\Python311\python.exe -m pytest -v -rs tests/test_summarization.py tests/test_pagerank.py tests/test_graph.py tests/test_similarity.py tests/test_tfidf.py tests/test_sentence_splitter.py tests/test_preprocessing.py tests/test_extraction.py tests/test_crawler.py tests/test_database.py`

- `tests/test_summarization.py`: **7 passed** (rasio & pembulatan ceil, minimum 3 kalimat, artikel `< 3` kalimat, pengurutan kembali `sentence_index` & penggabungan spasi, anti-duplikasi & anti-kosong, deteksi manipulasi validasi, penyimpanan JSON & mock database `summaries`, serta konsistensi 5 artikel aktual).
- **Total regresi seluruh modul**: **73 passed, 1 skipped** (`test_live_mysql_connection_and_crud_smoke` dilewati karena `DB_CONFIG["password"]` belum diisi) dalam `3.33s`.

## 13. File yang Dibuat atau Diubah

- [config.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/config.py) (diubah): Menetapkan `SUMMARY_RATIO = 0.20`, `MIN_SUMMARY_SENTENCES = 3`, dan `OUTPUT_DATA_DIR = "data/output"`.
- [src/summarization/sentence_extractor.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/src/summarization/sentence_extractor.py) (diubah): Implementasi `SentenceExtractor`.
- [tests/test_summarization.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/tests/test_summarization.py) (dibuat): 7 unit test.
- [data/output/summaries.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/output/summaries.json) (dibuat): Ringkasan ekstraktif 5 artikel aktual.
- [reports/LAPORAN_SUMMARIZATION.md](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/LAPORAN_SUMMARIZATION.md) (dibuat): Laporan lengkap Tahap 11.

## 14. Status Integrasi Database

Pemetaan ke tabel `summaries` (`run_id`, `article_id`, `summary_text`, `selected_sentence_ids`, `original_sentence_count`, `summary_sentence_count`, `compression_ratio`) telah diimplementasikan melalui `SentenceExtractor.save_article_summary_to_database()` dan diuji menggunakan mock terhadap `repository.insert_summary()`. Penyimpanan langsung ke MySQL live belum dilakukan karena password `DB_CONFIG` di `config.py` belum diisi; seluruh ringkasan aktual tersimpan di [data/output/summaries.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/output/summaries.json).
