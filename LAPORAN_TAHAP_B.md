# LAPORAN TAHAP B — SINKRONISASI DATASET DETIKSPORT

## 1. Lokasi CSV Asli yang Ditemukan / Status
- **Status**: **Tidak ditemukan di workspace proyek.**
- Pemeriksaan seluruh folder proyek (`data/`, `backup/`, root proyek, dan pencarian rekursif `*.csv`) hanya menemukan:
  - `data/output/rouge_evaluation_per_article.csv`
  - `data/output/rouge_evaluation_summary.csv`
  - Arsip CSV Liputan6 lama di `backup/liputan6_sebelum_detiksport_*/`
- Path lama yang sebelumnya dirujuk di `main.py` (`D:\document kuliah\semester 7\pencarian & penambangan web A\TextRank_DetikSport_10\dataset\berita.csv`) berada di luar workspace proyek sehingga tidak tersedia untuk disalin secara otomatis.
- Sesuai aturan Tahap B, **tidak dibuat dataset pengganti atau buatan**. File CSV asli perlu disediakan oleh pengguna ke lokasi standar proyek:
  `data/source/detiksport_10_artikel.csv`

## 2. Nama dan Struktur Kolom CSV yang Dibutuhkan
Berdasarkan `REQUIRED_DATASET_COLUMNS` pada `main.py`, file `data/source/detiksport_10_artikel.csv` harus berencoding UTF-8 dan memiliki kolom berikut:
1. `id` (ID artikel unik, `1`–`10`)
2. `judul` (Judul artikel DetikSport)
3. `url` (URL artikel `https://sport.detik.com/...`)
4. `tanggal` (Tanggal publikasi artikel)
5. `kategori` (Kategori/kanal DetikSport)
6. `isi_berita` (Teks isi berita lengkap)

## 3. Jumlah Artikel CSV dan JSON
- **CSV sumber (`data/source/detiksport_10_artikel.csv`)**: Belum tersedia (0 file di `data/source/`).
- **JSON utama (`data/extracted/extracted_articles.json`)**: **10 artikel** DetikSport valid (`article_id` `"1"` s.d. `"10"`).

## 4. Hasil Validasi Kesesuaian & Integritas Artikel
- Validasi pada `data/extracted/extracted_articles.json`:
  - Jumlah artikel: **10 artikel**.
  - ID unik: **10/10** (tidak ada duplikasi `article_id`).
  - URL unik: **10/10** (tidak ada duplikasi URL; seluruhnya domain `sport.detik.com` dengan pola `/d-<id>/<slug>`).
  - Judul dan konten: **10/10** terisi lengkap dan tidak kosong.
- Validasi kesesuaian CSV ↔ JSON: **Ditunda/belum dapat dijalankan** terhadap file sumber karena `data/source/detiksport_10_artikel.csv` belum tersedia di workspace (telah diuji menggunakan skema simulasi pada direktori temporer).

## 5. File yang Dibuat dan Diubah
- **Backup**:
  - `backup/tahap_b_dataset_sync/main.py`
- **File yang diubah**:
  - `main.py` — mengganti `DEFAULT_DATASET_PATH` dari path absolut Windows menjadi path relatif berbasis `PROJECT_ROOT`.
- **File baru yang dibuat**:
  - `tests/test_dataset_sync_tahap_b.py` — pengujian portabilitas path, integritas `extracted_articles.json`, serta validasi pembacaan & penolakan duplikat CSV pada direktori temporer.
  - `LAPORAN_TAHAP_B.md` — laporan hasil Tahap B.

## 6. Path Absolut yang Berhasil Diperbaiki
- **`main.py` (baris 38–43)**:
  - **Sebelum**: `r"D:\document kuliah\semester 7\pencarian & penambangan web A\TextRank_DetikSport_10\dataset\berita.csv"`
  - **Sesudah**: `PROJECT_ROOT / "data" / "source" / "detiksport_10_artikel.csv"` (dengan dukungan opsional variabel lingkungan `DETIKSPORT_DATASET`).
- Pencarian pada seluruh file `.py` lainnya (`app.py`, `config.py`, `routes/*.py`, `services/*.py`, `src/**/*.py`) memastikan tidak ada path absolut Windows lain yang tersisa.

## 7. Hasil Pengujian
Perintah: `python -m unittest tests/test_dataset_sync_tahap_b.py -v`
- **Total pengujian**: 4
- **Lulus**: 4 (`Ran 4 tests in 0.063s — OK`)
- **Gagal**: 0
  1. `test_default_dataset_path_is_portable_relative_to_project_root` — `ok`
  2. `test_extracted_articles_json_integrity` — `ok`
  3. `test_load_detiksport_csv_in_temp_dir` — `ok`
  4. `test_load_detiksport_csv_rejects_duplicate_and_over_limit` — `ok`

## 8. SHA-256 Sebelum dan Sesudah
Seluruh file dataset dan artefak hasil TextRank **tidak berubah (100% identik)**:

| File | SHA-256 Sebelum | SHA-256 Sesudah | Status |
| :--- | :--- | :--- | :--- |
| `data/extracted/extracted_articles.json` | `71A92EF5972F283F913C86248FB164746A5A532547D897A148B22146289F5B6A` | `71A92EF5972F283F913C86248FB164746A5A532547D897A148B22146289F5B6A` | Identik |
| `data/processed/article_sentences.json` | `32031F9CCC56E43071742D91529FB3C7DF8B648165F48E4857C54D633F8E3C1F` | `32031F9CCC56E43071742D91529FB3C7DF8B648165F48E4857C54D633F8E3C1F` | Identik |
| `data/processed/graph_data.json` | `548FC296FC90A13E20A6B10781AD910B5B548E9FD63CA04C95E3E18772FD30EE` | `548FC296FC90A13E20A6B10781AD910B5B548E9FD63CA04C95E3E18772FD30EE` | Identik |
| `data/processed/graph_statistics.json` | `4A99ECF4CB516D0B25E308A3F4FAB1F3EF7EE358254EEFC75C6F559A9B20C002` | `4A99ECF4CB516D0B25E308A3F4FAB1F3EF7EE358254EEFC75C6F559A9B20C002` | Identik |
| `data/processed/pagerank_scores.json` | `03D881BAEA89B73E87D8672AE4A632D03A4935C0C94500FB55178587E5E0C6CE` | `03D881BAEA89B73E87D8672AE4A632D03A4935C0C94500FB55178587E5E0C6CE` | Identik |
| `data/processed/processed_articles.json` | `2038512F4FB98781C91134F67A8B906622FFF59B250B27171FE9DEF5F57A31C8` | `2038512F4FB98781C91134F67A8B906622FFF59B250B27171FE9DEF5F57A31C8` | Identik |
| `data/processed/sentence_vectors.json` | `F8BDD9BE445C9380960535EBAFC55B1F1EEE4C7A5A8878AF9E65D0F56876F8CB` | `F8BDD9BE445C9380960535EBAFC55B1F1EEE4C7A5A8878AF9E65D0F56876F8CB` | Identik |
| `data/processed/similarity_scores.json` | `9E5C9EAC9419287618E0E234E4DC774EAB04C27BA7F8F75F4D462343C7FA4E62` | `9E5C9EAC9419287618E0E234E4DC774EAB04C27BA7F8F75F4D462343C7FA4E62` | Identik |
| `data/output/crawl_activity_log.json` | `375B61519F5236B24605BAC5E34FAE78B375E3B61AFCB6BD2B8DF119E0B8AE23` | `375B61519F5236B24605BAC5E34FAE78B375E3B61AFCB6BD2B8DF119E0B8AE23` | Identik |
| `data/output/rouge_evaluation.json` | `906A5499BF87BB6892A0BFF945BEA63DB209E373B92700E3459D2F8672F985C2` | `906A5499BF87BB6892A0BFF945BEA63DB209E373B92700E3459D2F8672F985C2` | Identik |
| `data/output/summaries.json` | `3D78B23C33FBAC782637A7A1B9F22771D3D5275E9BBA5152630E5994C84BB490` | `3D78B23C33FBAC782637A7A1B9F22771D3D5275E9BBA5152630E5994C84BB490` | Identik |

## 9. Kendala yang Ditemukan
- File CSV sumber asli (`D:\document kuliah\semester 7\pencarian & penambangan web A\TextRank_DetikSport_10\dataset\berita.csv`) tidak berada di dalam workspace proyek sehingga penyalinan fisik ke `data/source/detiksport_10_artikel.csv` tidak dapat dilakukan oleh sistem.

## 10. Status Akhir Tahap B
- **Portabilitas path & validasi JSON + pengujian**: **Selesai** (4/4 test lulus, seluruh SHA-256 identik).
- **Sinkronisasi fisik CSV sumber**: **Menunggu file sumber dari pengguna** — silakan salin `berita.csv` asli ke `data/source/detiksport_10_artikel.csv` apabila ingin menyertakan salinan CSV mentah di dalam repo, atau beri persetujuan untuk melanjutkan ke **Tahap C — Sinkronisasi Visualisasi**.
