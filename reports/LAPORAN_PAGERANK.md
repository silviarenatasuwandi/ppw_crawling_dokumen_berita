# Laporan Tahap 10 — Implementasi PageRank / TextRank Scoring

## 1. Tujuan Tahap

Menghitung skor kepentingan (*importance score*) untuk seluruh `227` kalimat pada `5` artikel aktual berita kesehatan Liputan6 dari graf tidak berarah berbobot hasil Tahap 9 ([data/processed/graph_data.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/graph_data.json)) menggunakan algoritma **PageRank (TextRank)**, sekaligus menghasilkan peringkat deterministik tiap kalimat tanpa melakukan ekstraksi ringkasan final.

## 2. Dasar Teori PageRank / TextRank

Algoritma **TextRank** (Mihalcea & Tarau, 2004) mengadaptasi prinsip **PageRank** (Brin & Page, 1998) ke dalam graf representasi teks. Pada tugas peringkasan ekstraktif, setiap kalimat dimodelkan sebagai *node* dan tingkat kemiripan antar kalimat (Cosine Similarity di atas threshold `0.2`) dimodelkan sebagai *edge* berbobot tidak berarah. Sebuah kalimat memperoleh skor tinggi apabila terhubung dengan banyak kalimat lain (khususnya kalimat yang juga memiliki skor tinggi) serta memiliki bobot kemiripan yang besar.

## 3. Rumus PageRank Berbobot (Weighted TextRank)

Untuk graf tidak berarah berbobot $G = (V, E)$ dengan $|V| = N$ kalimat dan bobot edge $w_{ij} \ge 0.2$:

$$WS(V_i) = (1 - d) \cdot \frac{1}{N} + d \sum_{V_j \in \text{Adj}(V_i)} \frac{w_{ji}}{\sum_{V_k \in \text{Adj}(V_j)} w_{jk}} WS(V_j) + d \cdot \frac{1}{N} \sum_{V_m \in D} WS(V_m)$$

Keterangan:
- $WS(V_i)$: skor TextRank/PageRank kalimat $V_i$ (dengan $\sum_{i=1}^{N} WS(V_i) = 1$).
- $d$: *damping factor* (`0.85`).
- $w_{ji}$: bobot kemiripan Cosine Similarity pada edge antara $V_j$ dan $V_i$.
- $D$: himpunan *dangling/isolated nodes* (node berderajat `0`) yang massanya didistribusikan secara uniform ($1/N$) ke seluruh node artikel.

## 4. Penjelasan Parameter

Menggunakan konfigurasi terpusat pada [config.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/config.py):
- `DAMPING_FACTOR = 0.85`: Probabilitas mengikuti transisi berbobot antarkalimat (`0.85`), sedangkan `0.15` peluang lompatan acak (*teleportation*) uniform.
- `MAX_ITERATIONS = 100`: Batas maksimum iterasi *power iteration* sebelum konvergensi.
- `TOLERANCE = 1e-6`: Batas selisih L1 norma antariterasi sebagai syarat konvergensi.
- `weight = "weight"`: Nama atribut edge yang dipakai `networkx.pagerank()`.

## 5. Penjelasan Penggunaan Bobot Similarity

Pemanggilan `nx.pagerank(..., weight="weight")` menggunakan bobot Cosine Similarity aktual hasil Tahap 8–9 (`0.200548` hingga `0.659683`). Dengan demikian, tetangga dengan kemiripan lebih tinggi memperoleh proporsi transisi probabilitas $\dfrac{w_{ji}}{\sum_k w_{jk}}$ yang lebih besar dibandingkan tetangga dengan kemiripan rendah.

## 6. Penanganan Isolated Nodes

Data hasil Tahap 9 memiliki **`39` *isolated nodes*** (derajat `0`) dari total `227` node (`11`, `9`, `5`, `7`, `7` per artikel). Penanganan dilakukan secara eksplisit dan konsisten:
1. Seluruh *isolated nodes* **tetap dipertahankan** pada graf masing-masing artikel.
2. Kedua parameter `personalization=uniform_dist` dan `dangling=uniform_dist` (dengan `uniform_dist = {node_id: 1.0 / N}`) diberikan ke `nx.pagerank()`.
3. Karena setiap *isolated node* merupakan *dangling node*, bobot probabilitasnya didistribusikan secara uniform ke seluruh $N$ node artikel, dan setiap *isolated node* menerima minimal massa teleportasi/dangling dari distribusi uniform tersebut sehingga memperoleh skor positif (misalnya `0.00763359` pada artikel `8355494` atau `0.00312175` pada artikel `8355321`) dan jumlah total skor per artikel tepat mendekati `1.0`.

## 7. Proses Perhitungan per Artikel

1. Setiap artikel pada `graph_data.json` direkonstruksi menjadi `nx.Graph` terpisah (tidak pernah digabung lintas artikel).
2. `calculate_article_pagerank()` memeriksa validitas bobot edge lalu memanggil `nx.pagerank()` dengan parameter di atas; bila gagal konvergen, exception `nx.PowerIterationFailedConvergence` ditangkap dan dilempar ulang sebagai `PageRankConvergenceError`.
3. `rank_sentences()` menyusun peringkat `1..N` dengan urutan `(-pagerank_score, sentence_index)` agar tie-breaking bersifat deterministik tanpa menghilangkan `sentence_index` asli.
4. `validate_pagerank_scores()` memverifikasi kesesuaian jumlah node, keterbatasan numerik, ketiadaan skor negatif, total skor $\approx 1.0$, keunikan peringkat, urutan descending, serta pemberian skor positif pada seluruh *isolated nodes*.

## 8. Statistik Hasil Aktual (5 Artikel)

- **Jumlah artikel diproses**: `5`
- **Jumlah node diberi skor**: `227` (`227` skor valid)
- **Total edge**: `222`
- **Total *isolated nodes***: `39`
- **Skor minimum global**: `0.00312174817898023`
- **Skor maksimum global**: `0.1007322042855951`
- **Rata-rata skor global**: `0.02202643171806166`

| `article_id` | Node | Edge | Isolated | Skor Valid | Total Skor | Min Skor (Isolated) | Mean Skor | Max Skor |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `8355494` | 29 | 14 | 11 | 29 | `1.000000000000` | `0.00763359` | `0.03448276` | `0.10073220` |
| `8355219` | 55 | 55 | 9 | 55 | `1.000000000000` | `0.00316790` | `0.01818182` | `0.05207172` |
| `8355375` | 45 | 54 | 5 | 45 | `1.000000000000` | `0.00368098` | `0.02222222` | `0.04494495` |
| `8355321` | 54 | 66 | 7 | 54 | `1.000000000000` | `0.00312175` | `0.01851852` | `0.04832737` |
| `8355297` | 44 | 33 | 7 | 44 | `1.000000000000` | `0.00394218` | `0.02272727` | `0.04473109` |

## 9. Contoh 10 Kalimat dengan Skor Tertinggi per Artikel

### Artikel `8355494` — *Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan*
1. `Rank 1` (`idx=27`, `deg=4`, `score=0.100732`): Adhika mengatakan, pengembangan karyawan menjadi bagian penting dalam mendukung tujuan perusahaan.
2. `Rank 2` (`idx=13`, `deg=3`, `score=0.084867`): Lebih lanjut, dia, menambahkan,"Kami percaya, untuk dapat berkontribusi dalam menjawab kebutuhan pasien diabetes dan obesitas, kami perlu membangun organisasi yang memahami kebutuhan pasien serta memiliki kapabilitas yang relevan."
3. `Rank 3` (`idx=6`, `deg=2`, `score=0.068647`): Dari jumlah tersebut, 73,2 persen belum mengetahui bahwa mereka mengidap diabetes.
4. `Rank 4` (`idx=25`, `deg=2`, `score=0.060607`): Upaya membangun lingkungan kerja tersebut turut mendapat pengakuan melalui penghargaan Best Place to Work selama lima tahun berturut-turut pada 2021–2025.
5. `Rank 5` (`idx=19`, `deg=2`, `score=0.059531`): Sebanyak 70 persen pembelajaran berasal dari pengalaman kerja langsung, 20 persen dari interaksi dengan rekan kerja dan pemimpin, serta 10 persen melalui pelatihan formal.
6. `Rank 6` (`idx=1`, `deg=1`, `score=0.050891`): Sekitar satu dari empat orang dewasa mengalami obesitas.
7. `Rank 7` (`idx=4`, `deg=1`, `score=0.050891`): Survei Kesehatan Indonesia (SKI) 2023 mencatat prevalensi obesitas pada orang dewasa mencapai 23,4 persen.
8. `Rank 8` (`idx=10`, `deg=1`, `score=0.050891`): Salah satunya perusahaan kesehatan global Novo, yang telah berkiprah di Indonesia selama lebih dari 20 tahun dengan tujuan Driving Change for Lasting Health .
9. `Rank 9` (`idx=12`, `deg=1`, `score=0.050891`): " Driving Change for Lasting Health adalah purpose kami sebagai organisasi, yang menuntun cara kami bekerja setiap hari," Kata Adhika, Senin, 14 Desember 2026.
10. `Rank 10` (`idx=11`, `deg=2`, `score=0.048803`): Associate Director, People & Organisation Novo Indonesia, Adhika Widya Sena, mengatakan, tujuan tersebut menjadi landasan perusahaan dalam menjalankan aktivitas sehari-hari, termasuk membangun organisasi yang memahami kebutuhan pasien.

### Artikel `8355219` — *7 Selebritas yang Terbuka soal Pengalaman Hidup dengan Gangguan Bipolar*
1. `Rank 1` (`idx=40`, `deg=7`, `score=0.052072`): Roan mengatakan bahwa gangguan bipolar memengaruhi kehidupannya sehari-hari dan menjadi bagian penting dari perjalanan musiknya.
2. `Rank 2` (`idx=3`, `deg=6`, `score=0.040098`): Melalui wawancara, dokumenter, hingga media sosial, mereka menceritakan perjalanan mendapatkan diagnosis, menjalani pengobatan, serta menghadapi tantangan dalam kehidupan sehari-hari.
3. `Rank 3` (`idx=34`, `deg=5`, `score=0.037528`): Penyanyi dan penulis lagu Chappell Roan juga pernah membagikan pengalamannya mendapatkan diagnosis gangguan bipolar tipe 2.
4. `Rank 4` (`idx=7`, `deg=6`, `score=0.037515`): Aktris yang kini 34 tahun itu, mengatakan bahwa setelah bertahun-tahun mengalami berbagai hal, ia akhirnya memahami kondisi kesehatan mental yang dialaminya.
5. `Rank 5` (`idx=28`, `deg=5`, `score=0.036569`): Penyanyi legendaris asal Amerika Serikat Mariah Carey, mengungkapkan kepada publik pada 2018 bahwa dirinya telah didiagnosis mengalami gangguan bipolar tipe 2 hampir dua dekade sebelumnya.
6. `Rank 6` (`idx=32`, `deg=5`, `score=0.033458`): Carey berharap pengalamannya dapat membantu mengurangi stigma terhadap orang-orang yang hidup dengan gangguan kesehatan mental.
7. `Rank 7` (`idx=54`, `deg=5`, `score=0.032950`): Mendapatkan diagnosis, menjalani penanganan, serta memperoleh dukungan dari lingkungan menjadi bagian penting dalam menghadapi kondisi kesehatan mental ini.
8. `Rank 8` (`idx=36`, `deg=4`, `score=0.031118`): Ia menceritakan bahwa dirinya menjalani pengobatan dan terapi secara intensif.
9. `Rank 9` (`idx=42`, `deg=2`, `score=0.030812`): Aktris sekaligus penulis Carrie Fisher, yang dikenal melalui perannya sebagai Princess Leia dalam Star Wars, mengetahui bahwa dirinya mengalami gangguan bipolar ketika berusia 24 tahun.
10. `Rank 10` (`idx=20`, `deg=4`, `score=0.029486`): Pengalamannya menjadi pengingat bahwa proses memahami dan menangani gangguan kesehatan mental dapat membutuhkan waktu serta dukungan yang berkelanjutan.

### Artikel `8355375` — *6 Manfaat Menonton Ulang Serial Favorit untuk Kesehatan Mental*
1. `Rank 1` (`idx=5`, `deg=6`, `score=0.044945`): Sebaliknya, serial yang sudah pernah ditonton menawarkan pengalaman yang lebih mudah dipahami karena penonton telah mengenal karakter, konflik, dan jalan ceritanya.
2. `Rank 2` (`idx=23`, `deg=6`, `score=0.044135`): Menonton ulang serial favorit juga dapat menjadi salah satu cara untuk mengelola emosi.
3. `Rank 3` (`idx=26`, `deg=4`, `score=0.038907`): Pengalaman emosional yang familier ini bisa membantu menghadirkan suasana lebih positif ketika sedang menghadapi situasi sulit.
4. `Rank 4` (`idx=2`, `deg=4`, `score=0.037906`): Di balik cerita dan karakter yang sudah familier, aktivitas ini dapat memberikan sejumlah manfaat bagi kesehatan mental , mulai dari membantu meredakan stres hingga memperbaiki suasana hati.
5. `Rank 5` (`idx=34`, `deg=5`, `score=0.037805`): Mengikuti perjalanan karakter selama beberapa episode dapat membuat penonton merasa dekat dengan mereka.
6. `Rank 6` (`idx=11`, `deg=6`, `score=0.036930`): Menonton serial baru membutuhkan konsentrasi untuk memahami alur cerita, mengenali karakter, dan mengikuti konflik yang berkembang.
7. `Rank 7` (`idx=24`, `deg=5`, `score=0.036846`): Pengalaman mengikuti karakter dan perjalanan ceritanya membuat penonton memiliki keterikatan dengan situasi yang ditampilkan.
8. `Rank 8` (`idx=15`, `deg=2`, `score=0.036567`): Menurut Clarissa Silva, kondisi ini dapat memberikan jeda bagi otak setelah seharian menerima berbagai rangsangan.
9. `Rank 9` (`idx=13`, `deg=6`, `score=0.035523`): Penonton tidak perlu mengerahkan banyak energi untuk memahami jalan cerita.
10. `Rank 10` (`idx=1`, `deg=4`, `score=0.034063`): Kebiasaan menonton ulang serial favorit ternyata bukan sekadar cara menghabiskan waktu luang.

### Artikel `8355321` — *Black Mold Adalah Jamur di Dinding Rumah, Kenali Gejala dan Bahayanya*
1. `Rank 1` (`idx=27`, `deg=7`, `score=0.048327`): Namun, orang yang sensitif dapat mengalami gejala seperti batuk, bersin, hidung tersumbat, dan iritasi mata.
2. `Rank 2` (`idx=32`, `deg=7`, `score=0.045574`): Mencegah pertumbuhan black mold dapat dimulai dengan menjaga rumah tetap kering dan memiliki sirkulasi udara yang baik.
3. `Rank 3` (`idx=31`, `deg=7`, `score=0.043541`): Cara Mencegah Black Mold Tumbuh di Rumah
4. `Rank 4` (`idx=50`, `deg=6`, `score=0.043151`): Perbaiki terlebih dahulu sumber air atau kelembapan yang memicu pertumbuhannya.
5. `Rank 5` (`idx=13`, `deg=6`, `score=0.036726`): Paparan black mold dapat memicu reaksi alergi, khususnya pada orang yang memiliki sensitivitas terhadap spora jamur.
6. `Rank 6` (`idx=18`, `deg=5`, `score=0.035335`): Hidung berair.
7. `Rank 7` (`idx=37`, `deg=4`, `score=0.034681`): 2. Memperbaiki kebocoran air
8. `Rank 8` (`idx=14`, `deg=4`, `score=0.033730`): Keluhan yang muncul umumnya berkaitan dengan saluran pernapasan dan iritasi pada mata maupun tenggorokan.
9. `Rank 9` (`idx=2`, `deg=5`, `score=0.033674`): Selain membuat rumah terlihat kotor, black mold dapat memicu reaksi alergi hingga memperburuk gejala asma pada orang yang sensitif terhadap spora jamur.
10. `Rank 10` (`idx=22`, `deg=3`, `score=0.031918`): Kesulitan bernapas.

### Artikel `8355297` — *Mantan Sudah Punya Pacar Baru? Ini 4 Cara agar Cepat Move On*
1. `Rank 1` (`idx=11`, `deg=4`, `score=0.044731`): Langkah pertama untuk mulai move on adalah menerima emosi yang muncul.
2. `Rank 2` (`idx=14`, `deg=4`, `score=0.044246`): Apakah sedih karena merasa ditinggalkan, kecewa karena hubungan tidak berjalan sesuai harapan, atau justru marah ketika mengetahui mantan sudah bersama orang lain?
3. `Rank 3` (`idx=18`, `deg=3`, `score=0.040782`): Ini merupakan bagian dari proses memahami bahwa hubungan telah berakhir dan kehidupan tetap berjalan.
4. `Rank 4` (`idx=10`, `deg=3`, `score=0.039509`): 1. Terima Perasaan yang Muncul
5. `Rank 5` (`idx=4`, `deg=2`, `score=0.038347`): Namun, perlu diingat bahwa setiap orang memiliki waktu pemulihan yang berbeda.
6. `Rank 6` (`idx=37`, `deg=3`, `score=0.036923`): Mulailah dengan aktivitas sederhana yang dapat membantu menjaga kesehatan fisik dan mental.
7. `Rank 7` (`idx=6`, `deg=3`, `score=0.036773`): Merasa sedih ketika mantan sudah punya pacar baru bukan berarti seseorang gagal move on .
8. `Rank 8` (`idx=8`, `deg=3`, `score=0.036528`): Meski demikian, penting untuk mengelolanya agar tidak terus mengganggu kesehatan mental dan aktivitas sehari-hari.
9. `Rank 9` (`idx=33`, `deg=2`, `score=0.032943`): Selain itu, seseorang mungkin masih sering membicarakan keburukan mantan saat berkencan atau terus menganggap hubungan sebelumnya sebagai hubungan yang sempurna.
10. `Rank 10` (`idx=32`, `deg=2`, `score=0.031845`): Beberapa tanda seseorang mungkin belum siap berkencan kembali antara lain ingin mencari pasangan karena kesepian, masih sering memeriksa media sosial mantan, atau berharap hubungan baru bisa membuat mantan cemburu.

## 10. Hasil Validasi

Seluruh 5 artikel lolos `validate_pagerank_scores()` dengan seluruh flag bernilai `True`:
- `all_finite = True`, `all_non_negative = True`, `sum_close_to_one = True`, `ranks_unique = True`, `sorted_correctly = True`, `isolated_nodes_scored = True`.

## 11. Hasil Pengujian Unit dan Regresi

Perintah: `C:\Users\ASUS\AppData\Local\Programs\Python\Python311\python.exe -m pytest -v -rs tests/test_pagerank.py tests/test_graph.py tests/test_similarity.py tests/test_tfidf.py tests/test_sentence_splitter.py tests/test_preprocessing.py tests/test_extraction.py tests/test_crawler.py tests/test_database.py`

- `tests/test_pagerank.py`: **7 passed** (graph sederhana & berbobot, pengaruh bobot edge, *isolated nodes* & redistribusi dangling, pengurutan descending & tie-breaking `sentence_index`, graph kosong & satu node, penanganan gagal konvergensi, penyimpanan JSON & mock database `pagerank_scores`, serta konsistensi 5 artikel aktual).
- `tests/test_graph.py`: **5 passed**.
- `tests/test_similarity.py`: **7 passed**.
- `tests/test_tfidf.py`: **10 passed**.
- `tests/test_sentence_splitter.py`: **7 passed**.
- `tests/test_preprocessing.py`: **7 passed**.
- `tests/test_extraction.py`: **7 passed**.
- `tests/test_crawler.py`: **7 passed**.
- `tests/test_database.py`: **9 passed, 1 skipped** (`test_live_mysql_connection_and_crud_smoke` dilewati karena `DB_CONFIG["password"]` belum diisi di `config.py`).
- **Total**: **66 passed, 1 skipped** dalam `3.23s`.

## 12. File yang Dibuat atau Diubah

- [src/ranking/pagerank.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/src/ranking/pagerank.py) (diubah)
- [tests/test_pagerank.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/tests/test_pagerank.py) (dibuat)
- [data/processed/pagerank_scores.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/pagerank_scores.json) (dibuat)
- [reports/LAPORAN_PAGERANK.md](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/LAPORAN_PAGERANK.md) (dibuat)

## 13. Status Integrasi Database

Pemetaan penyimpanan ke tabel `pagerank_scores` (`run_id`, `node_id`, `sentence_id`, `pagerank_score`, `rank_position`) diimplementasikan via `TextRankScorer.save_article_pagerank_to_database()` dan diuji dengan mock terhadap `repository.insert_pagerank_scores()`. Eksekusi langsung ke MySQL live belum dilakukan karena password `DB_CONFIG` di `config.py` belum diisi; seluruh hasil aktual tersimpan aman di [data/processed/pagerank_scores.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/pagerank_scores.json).
