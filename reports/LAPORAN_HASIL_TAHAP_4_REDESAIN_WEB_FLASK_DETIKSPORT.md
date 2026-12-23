# LAPORAN HASIL TAHAP 4 — REDESAIN WEB FLASK DETIKSPORT

Proyek: `textrank-summarization`  
Tanggal: 24 Desember 2026  
Status: **Selesai — tampilan Sports News Analytics Dashboard aktif untuk 10 artikel DetikSport; ROUGE masih `PROVISIONAL`**

## 1. Tujuan dan Ruang Lingkup Tahap 4

Tahap 4 bertujuan merancang ulang antarmuka web Flask proyek TextRank menjadi **Sports News Analytics Dashboard** yang modern, minimalis, profesional, dan responsif untuk menyajikan seluruh data penelitian DetikSport dari Tahap 3.

Ruang lingkup pekerjaan:
- Mempertahankan data dan hasil pipeline Tahap 2–3 tanpa menghitung ulang atau mengubah artefak penelitian.
- Tidak melakukan crawling ulang, menghapus data, atau menambah dependensi produksi.
- Mengganti tata letak dan komponen tampilan seluruh halaman menu utama beserta halaman pendukung yang berbagi layout.
- Mempertahankan dan memperbaiki fungsi tombol crawling agar aman terhadap dataset penelitian.
- Menyediakan verifikasi fungsional, integritas data, responsivitas, dan pengujian server live.
- Tidak melakukan deployment; aplikasi tetap dijalankan secara lokal.

## 2. Dataset dan Integritas Data Penelitian

- Dataset sumber: `D:\document kuliah\semester 7\pencarian & penambangan web A\TextRank_DetikSport_10\dataset\berita.csv`
- Jumlah artikel aktif: **10 artikel DetikSport**.
- SHA-256 dataset sumber sebelum dan sesudah Tahap 4: `5393E2FCFE843612693292CF747E82EC8B826EAD4EE4BDE0FEBB57D851146072`.
- Integritas dataset: **tidak berubah**.
- Seluruh **14 berkas artefak** di `data/` diverifikasi checksum SHA-256 sebelum dan sesudah pengujian; tidak ada yang berubah.

Parameter penelitian tidak diubah: `SIMILARITY_THRESHOLD=0.2`, `DAMPING_FACTOR=0.85`, `MAX_ITERATIONS=100`, `TOLERANCE=1e-6`, `SUMMARY_RATIO=0.20`, `MIN_SUMMARY_SENTENCES=3`, dan `MAX_ARTICLES=10`.

## 3. Data Aktual yang Ditampilkan

Seluruh halaman memakai data aktual hasil pipeline Tahap 3:

| Komponen | Nilai aktual |
|---|---:|
| Artikel berhasil diproses | 10 |
| Total kalimat sumber | 261 |
| Total kalimat ringkasan | 55 |
| Rasio ringkasan aktual | 21,07% |
| Pasangan unik Cosine Similarity | 3.522 |
| Pasangan dengan similarity non-nol | 1.236 |
| Edge lolos threshold ≥ 0,2 | 209 |
| Edge dihapus di bawah threshold | 3.313 |
| Node graf | 261 |
| Isolated node | 75 |
| Vektor TF-IDF nol | 2 (`1_22`, `8_13`) |

Status evaluasi tetap **`PROVISIONAL`** dan 10 *human reference summary* masih **`pending`**. Tampilan tidak mengarang nilai referensi manusia maupun metrik ROUGE final.

## 4. Arsitektur dan Perubahan Kode

### Backend Flask
- `app.py`: filter Jinja `format_tanggal`, `format_angka`, dan `paragraphs`; context global `app_name="TextRank DetikSport"`, tagline, URL sumber, batas artikel, dan tahun berjalan.
- `routes/dashboard.py`: menyusun ringkasan dashboard, artikel terbaru, sorotan ringkasan, serta data grafik SVG perbandingan kalimat dari data aktual.
- `routes/articles.py`: daftar artikel, detail artikel, dan halaman crawling; aksi `start_crawl` hanya memeriksa URL ketika dataset belum penuh dan **tidak memutasi dataset**.
- `routes/processing.py`: context lengkap untuk preprocessing, TF-IDF, similarity, graph, heatmap PNG, graph PNG, dan PageRank; aman saat artefak hilang.
- `routes/summarization.py`: memilih artikel dan menampilkan perbandingan teks sumber dengan ringkasan.
- `services/detiksport_discovery.py`: penemuan URL artikel `sport.detik.com` untuk halaman crawling.
- Route mutasi pipeline lama `/articles/<id>/process` dihapus.
- Halaman tidak memanggil pipeline atau MySQL saat dibuka.

### Template dan aset
- `templates/base.html`: layout utama, sidebar 9 menu, topbar, flash message, footer, dan aset CSS/JS.
- `templates/_macros.html`: macro ikon SVG inline dan pemilih artikel.
- Template yang ditulis ulang: `dashboard.html`, `articles/list.html`, `articles/detail.html`, `articles/crawling.html`, `processing/preprocessing.html`, `processing/tfidf.html`, `processing/similarity.html`, `processing/graph.html`, `processing/pagerank.html`, dan `summarization/index.html`.
- `templates/references/index.html`: memakai kelas `stats-grid--four` agar grid 4 kartu tetap konsisten.
- `static/css/style.css`: sistem desain lengkap dan aturan responsif.
- `static/js/app.js`: interaksi sidebar mobile, pemilih artikel, sinkronisasi threshold graph, salin ringkasan, konfirmasi form, dan tab generik.

Tidak ada perubahan pada dataset, artefak pipeline, backup, maupun laporan tahap sebelumnya.

## 5. Sistem Desain dan Komponen Visual

- Palet: navy gelap (`#07162b`–`#1b3a63`), putih, abu-abu muda, dan aksen oranye (`#f97316`/`#ea580c`).
- Tipografi sans-serif modern dengan judul tegas, label kecil berkategori, dan angka tabular pada statistik.
- Sidebar gelap dengan brand, dua kelompok menu, status sumber data, dan indikator menu aktif.
- Komponen utama: hero dashboard, kartu statistik dengan ikon, kartu grafik, kartu sorotan ringkasan, grid berita, tabel responsif, badge status, alert, tombol primer/sekunder, filter, empty state, dan figure PNG.
- Grafik dashboard memakai SVG aktual: area plot `viewBox="0 0 620 220"`, batang navy untuk kalimat sumber dan oranye untuk kalimat ringkasan.
- Penyesuaian akhir visual:
  - `.stats-grid` default menjadi **3 kolom** sehingga 6 kartu dashboard dan graph tersusun 3×2; `.stats-grid--four` tetap 4 kolom untuk halaman 4 kartu.
  - Garis grid grafik disejajarkan pada `y = 26`, `65.5`, `105`, `144.5`, dan baseline `184`, dengan label tick yang selaras.
  - Screenshot akhir `dashboard_desktop_final.png` mengonfirmasi grid 3×2 dan grafik yang rapi.

## 6. Navigasi dan Fitur Sembilan Halaman

Sidebar memuat tepat sembilan menu:

1. **Dashboard** (`/`) — ringkasan statistik, grafik artikel, artikel terbaru, status pipeline, dan pintasan ke hasil.
2. **Crawling Berita** (`/crawling`) — status dataset, tombol mulai crawling yang aman, riwayat aktivitas, dan daftar artikel.
3. **Data Artikel** (`/articles`) — katalog 10 artikel dengan metadata, status pipeline, dan tautan detail.
4. **Preprocessing** (`/preprocessing`) — statistik dan perbandingan teks sebelum/sesudah preprocessing serta segmentasi kalimat.
5. **TF-IDF** (`/tfidf`) — statistik vektor dan istilah berbobot tertinggi per artikel.
6. **Cosine Similarity** (`/similarity`) — pasangan skor tertinggi, cuplikan matriks, statistik, dan heatmap PNG.
7. **Graph TextRank** (`/graph`) — statistik graf, filter threshold interaktif, visualisasi graf PNG, edge, dan isolated node.
8. **PageRank** (`/pagerank`) — statistik dan tabel skor PageRank/TextRank per kalimat.
9. **Hasil Ringkasan** (`/summarization`) — pemilih artikel, perbandingan teks sumber dan ringkasan, serta tombol salin.

Halaman pendukung tetap tersedia dan mengikuti layout baru: detail artikel, galeri visualisasi, referensi manusia, dan evaluasi ROUGE.

## 7. Responsivitas dan Aksesibilitas

- Breakpoint utama: `≤1180px`, `≤1024px`, `≤860px`, `≤720px`, dan `≤520px`.
- Pada `≤1024px`, sidebar berubah menjadi drawer off-canvas dengan tombol buka/tutup, backdrop, dan atribut ARIA.
- Grid 2 kolom menjadi 1 kolom pada `≤860px`; katalog berita menjadi 2 kolom lalu 1 kolom; kartu statistik menjadi 2 kolom lalu 1 kolom.
- Grafik memiliki area scroll horizontal pada layar sempit agar label tetap terbaca.
- Kontrol interaktif memakai tombol/tautan semantik, `aria-label`, `aria-controls`, `aria-expanded`, fokus terlihat (`:focus-visible`), dan kontras teks yang jelas.
- Screenshot desktop dan mobile dashboard telah diperiksa; halaman artikel, grafik, preprocessing, dan ringkasan desktop juga diperiksa secara visual.

## 8. Keamanan Data, Penanganan Error, dan Artefak Hilang

- Membuka halaman GET tidak menjalankan ulang crawling, preprocessing, TF-IDF, similarity, graph, PageRank, maupun peringkasan.
- POST `/crawling` dengan aksi tidak dikenal tetap 200 dan menampilkan pesan kesalahan, bukan menjalankan proses.
- Saat dataset sudah berisi 10/10 artikel, POST `start_crawl` mengembalikan status `skipped` dengan pesan bahwa data penelitian tidak diubah.
- Menguji aplikasi pada direktori basis sementara tanpa artefak: seluruh 9 halaman menu tetap mengembalikan HTTP 200 dengan pesan/empty state, bukan exception.
- ID artikel tidak ditemukan (`/articles/99999999`) mengembalikan HTTP 404.
- Route gambar mengembalikan 404 untuk artikel tidak valid dan tidak mengubah data.
- Tidak ada koneksi MySQL atau penulisan data yang diperlukan untuk menjalankan tampilan.

## 9. Hasil Verifikasi dan Pengujian

### Kompilasi
`python -m py_compile app.py routes\articles.py routes\processing.py routes\summarization.py routes\dashboard.py services\detiksport_discovery.py` — **berhasil tanpa error**.

### Test client Flask
| Pemeriksaan | Hasil |
|---|---:|
| Halaman utama (9 menu + detail artikel + 3 halaman pendukung) | 13/13 HTTP 200 |
| Tautan/aset internal yang diperiksa | 77/77 HTTP 200 |
| Request artikel, ringkasan, grafik, similarity, heatmap (10 artikel × 9) | 90/90 HTTP 200 |
| Validasi signature PNG pada gambar yang dihasilkan | lulus |
| `/articles/99999999` | 404 |
| POST `/crawling` aksi tidak dikenal | 200 |
| POST `/crawling` dataset penuh | 200, status skipped, pesan tampil |
| Route menu dengan artefak kosong | 9/9 HTTP 200 |
| Checksum 14 artefak `data/` + dataset sumber | tidak berubah |
| SHA-256 dataset sumber | `5393E2FCFE843612693292CF747E82EC8B826EAD4EE4BDE0FEBB57D851146072` |

### Server live
- Server dijalankan pada `http://127.0.0.1:5000` dan diuji dengan **14 request live** (9 halaman menu, CSS, JS, heatmap PNG, graph PNG, POST `/crawling`) — **0 kegagalan**.
- Log server tidak memuat `Traceback`, `ERROR`, `Exception`, atau referensi `localhost:3307`; satu-satunya peringatan adalah pesan normal Flask bahwa *development server* tidak untuk produksi.
- Data tetap tidak berubah setelah pengujian live.

### QA visual
Lokasi screenshot: `C:\Users\Asus\AppData\Local\Temp\opencode\tahap4_shots`. Screenshot mencakup dashboard desktop/mobile, artikel, grafik, preprocessing, ringkasan, dan dashboard final desktop. Pemeriksaan visual tidak menemukan overflow, teks terpotong, atau komponen rusak pada viewport yang diuji.

## 10. Cara Menjalankan Aplikasi serta Catatan Keterbatasan

Dari PowerShell di root proyek:

```powershell
python app.py
```

Lalu buka `http://127.0.0.1:5000` di browser. Hentikan server dengan `Ctrl+C`.

Jika environment belum memiliki dependensi:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Catatan:
- Aplikasi web tidak membutuhkan MySQL; data dibaca dari JSON di `data/`.
- Suite lama `tests/test_flask_app.py` masih merujuk data/teks Liputan6 dan bukan acuan desain Tahap 4; verifikasi Tahap 4 menggunakan test client terarah dan pengujian server live di atas.
- ROUGE belum final selama 10 *human reference summary* masih `pending`; status dipertahankan `PROVISIONAL`.
- Tidak ada deployment yang dilakukan pada tahap ini.

## 11. Kesimpulan dan Status Tahap 4

Tahap 4 **selesai**. Seluruh halaman menu utama telah didesain ulang menjadi dashboard analitik yang konsisten, responsif, dan menggunakan data aktual DetikSport. Navigasi sembilan menu berfungsi, artefak hilang ditangani dengan aman, tombol crawling tidak mengubah dataset penuh, serta seluruh pemeriksaan fungsional, integritas checksum, server live, dan QA visual lulus tanpa kegagalan. Tahap berikutnya tidak dijalankan sampai ada instruksi baru.
