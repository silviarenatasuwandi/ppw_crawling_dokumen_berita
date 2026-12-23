# LAPORAN TAHAP D — EVALUASI HASIL TEXTRANK DETIKSPORT

## 1. File yang Diperiksa
- `data/output/summaries.json`
- `data/processed/pagerank_scores.json`
- `data/processed/graph_statistics.json`
- `data/processed/article_sentences.json`
- `data/output/rouge_evaluation.json`
- `data/reference/reference_summaries_template.json`
- `src/evaluation/rouge_evaluator.py`
- `routes/references.py`
- `routes/evaluation.py`

## 2. Metode Evaluasi
Evaluasi dibagi menjadi tiga aspek:
1. **Evaluasi Teknis Algoritma TextRank**: Memverifikasi kepatuhan parameter (`SIMILARITY_THRESHOLD = 0.2`, `DAMPING_FACTOR = 0.85`, `SUMMARY_RATIO = 0.20`, `MIN_SUMMARY_SENTENCES = 3`), jumlah kalimat terpilih (`max(3, ceil(N * 0.20))`), kesesuaian teks kalimat ringkasan terhadap kalimat sumber, serta keterjagaan urutan indeks kalimat asli.
2. **Evaluasi Statistik Pemeringkatan PageRank**: Memeriksa kelengkapan skor untuk seluruh 261 node, validitas numerik (bebas `NaN` dan `Infinity`), serta normalisasi jumlah skor per artikel (`total_score = 1.0000`).
3. **Evaluasi Kualitas Ringkasan (ROUGE)**: Membandingkan ringkasan sistem dengan **Human Reference Summary** menggunakan metrik **ROUGE-1**, **ROUGE-2**, dan **ROUGE-L** (Precision, Recall, F1-score) melalui library `rouge-score`. Evaluasi **PROVISIONAL** bersifat non-final selama referensi belum seluruhnya disetujui (`approved`), sedangkan evaluasi **FINAL** hanya diizinkan setelah seluruh 10 referensi berstatus `approved`.

## 3. Hasil Evaluasi Teknis per Artikel
| ID | Judul Artikel | Kalimat Asli | Node | Edge (>= 0.2) | Isolated Node | Skor PageRank | Kalimat Terpilih | Kompresi | Urutan & Teks Asli |
| :-: | :--- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 1 | Asa PBSI Genjot Ubed Demi Tembus ke Olimpiade 2028 | 31 | 31 | 18 | 8 | 31 | 7 | 22,58% | Valid |
| 2 | Pimpin Perbakin, Ini Komitmen Titiek Soeharto | 25 | 25 | 19 | 9 | 25 | 5 | 20,00% | Valid |
| 3 | Anders Antonsen Jadi Nomor 1 Dunia, Lepas dari Bayang-bayang Axelsen! | 40 | 40 | 39 | 9 | 40 | 8 | 20,00% | Valid |
| 4 | CEO Ducati Akui Sudah Dekat Rekrut Raul Fernandez | 16 | 16 | 8 | 7 | 16 | 4 | 25,00% | Valid |
| 5 | Ranking BWF Usai Turnamen Penutup, Alwi Jadi Tunggal Nomor 1 Indonesia | 25 | 25 | 16 | 5 | 25 | 5 | 20,00% | Valid |
| 6 | Dear Arsenal, Saka Jangan Diburu-buru | 20 | 20 | 16 | 8 | 20 | 4 | 20,00% | Valid |
| 7 | Jadwal dan Klasemen Liga Italia: Lazio Belum Menang di 3 Laga Terakhir | 30 | 30 | 31 | 2 | 30 | 6 | 20,00% | Valid |
| 8 | Pujian Mourinho untuk Endrick yang Mau Cabut dari Real Madrid | 17 | 17 | 4 | 10 | 17 | 4 | 23,53% | Valid |
| 9 | Jadwal dan Klasemen Liga Inggris: Arsenal Vs Chelsea Akhir Pekan Ini | 32 | 32 | 39 | 5 | 32 | 7 | 21,88% | Valid |
| 10 | In this Economy, Piala Dunia di Netflix Bikin Untung | 25 | 25 | 19 | 12 | 25 | 5 | 20,00% | Valid |
| **Total** | **10 Artikel DetikSport** | **261** | **261** | **209** | **75** | **261** | **55** | **21,07%** | **10/10 Valid** |

## 4. Validitas Kalimat Ringkasan
- Seluruh **55 kalimat** ringkasan ekstraktif pada `data/output/summaries.json` berasal langsung dari kalimat sumber pada `data/processed/article_sentences.json` (100% cocok berdasarkan `sentence_index`, `sentence_id`, dan `original_sentence`).
- Tidak ditemukan kalimat buatan baru atau perubahan isi kalimat.
- Seluruh artikel mempertahankan urutan menaik `sentence_index` sesuai urutan kemunculan pada artikel asli.

## 5. Hasil Pemeriksaan PageRank
- Total kalimat yang diskor: **261 node** pada 10 artikel.
- Seluruh skor bernilai terhingga (`finite`), non-negatif (`>= 0`), bebas `NaN`/`Infinity`, dan jumlah total skor PageRank per artikel tepat `1.0000`.
- Konfigurasi pada `pagerank_scores.json` terverifikasi mempertahankan `damping_factor = 0.85` dan `similarity_threshold = 0.2`.

## 6. Status 10 Referensi Manusia & Panduan Pengisian
- Status pada `data/reference/reference_summaries_template.json`:
  - Total referensi: **10**
  - `pending`: **10**
  - `reviewed`: **0**
  - `approved`: **0**
- **Panduan Pengisian Referensi Manusia**:
  1. Buka halaman `/references` pada aplikasi Flask (atau sunting secara manual melalui antarmuka Human Reference Summary).
  2. Baca teks asli masing-masing artikel (`1`–`10`) secara menyeluruh.
  3. Tulis ringkasan acuan dengan bahasa sendiri (tanpa menyalin hasil TextRank dan tanpa menambah fakta di luar artikel).
  4. Simpan dengan status `reviewed` setelah diisi, lalu lakukan **Persetujuan Eksplisit** (`approved`) dengan mencentang konfirmasi persetujuan.

## 7. Hasil ROUGE & Alasan Status Provisional
- Status pada `data/output/rouge_evaluation.json`: **`PROVISIONAL`** (`is_final = false`, `article_count = 0`).
- Evaluasi ROUGE membandingkan ringkasan sistem dengan ringkasan referensi manusia. Karena seluruh 10 referensi manusia masih berstatus `pending`, belum ada skor ROUGE-1, ROUGE-2, maupun ROUGE-L yang dapat dihitung secara final.
- Validasi pada `PipelineService.run_rouge_evaluation(mode="final")` dan route `/evaluation` memastikan mode **FINAL** ditolak selama masih ada referensi yang belum berstatus `approved`.

## 8. Hasil Pengujian
Perintah: `python -m unittest tests/test_evaluation_tahap_d.py -v`
- **Total pengujian**: 5
- **Lulus**: 5 (`Ran 5 tests in 0.054s — OK`)
- **Gagal**: 0
  1. `test_summary_sentences_match_original_and_preserve_order` — `ok`
  2. `test_pagerank_scores_valid_and_parameters_preserved` — `ok`
  3. `test_summary_sentence_count_formula` — `ok`
  4. `test_human_references_pending_and_final_rouge_blocked` — `ok`
  5. `test_rouge_computation_when_references_provided_in_temp_dir` — `ok`

## 9. SHA-256 Dataset dan Hasil Pipeline Sebelum dan Sesudah
Seluruh file JSON dataset, pemrosesan, referensi, dan output **tidak berubah (100% identik)**:

| File | SHA-256 Sebelum & Sesudah | Status |
| :--- | :--- | :--- |
| `data/extracted/extracted_articles.json` | `71A92EF5972F283F913C86248FB164746A5A532547D897A148B22146289F5B6A` | Identik |
| `data/processed/article_sentences.json` | `32031F9CCC56E43071742D91529FB3C7DF8B648165F48E4857C54D633F8E3C1F` | Identik |
| `data/processed/graph_data.json` | `548FC296FC90A13E20A6B10781AD910B5B548E9FD63CA04C95E3E18772FD30EE` | Identik |
| `data/processed/graph_statistics.json` | `4A99ECF4CB516D0B25E308A3F4FAB1F3EF7EE358254EEFC75C6F559A9B20C002` | Identik |
| `data/processed/pagerank_scores.json` | `03D881BAEA89B73E87D8672AE4A632D03A4935C0C94500FB55178587E5E0C6CE` | Identik |
| `data/processed/processed_articles.json` | `2038512F4FB98781C91134F67A8B906622FFF59B250B27171FE9DEF5F57A31C8` | Identik |
| `data/processed/sentence_vectors.json` | `F8BDD9BE445C9380960535EBAFC55B1F1EEE4C7A5A8878AF9E65D0F56876F8CB` | Identik |
| `data/processed/similarity_scores.json` | `9E5C9EAC9419287618E0E234E4DC774EAB04C27BA7F8F75F4D462343C7FA4E62` | Identik |
| `data/output/crawl_activity_log.json` | `375B61519F5236B24605BAC5E34FAE78B375E3B61AFCB6BD2B8DF119E0B8AE23` | Identik |
| `data/output/rouge_evaluation.json` | `906A5499BF87BB6892A0BFF945BEA63DB209E373B92700E3459D2F8672F985C2` | Identik |
| `data/output/summaries.json` | `3D78B23C33FBAC782637A7A1B9F22771D3D5275E9BBA5152630E5994C84BB490` | Identik |
| `data/reference/reference_summaries_template.json` | `8CC656FFB035AFE09746907905DE6FEED06BA65E7CBFA47AA2CEE3EA1DBB016A` | Identik |

## 10. Kendala dan Status Akhir
- **Kendala**: Belum tersedianya ringkasan referensi manusia (`10/10 pending`), sehingga evaluasi ROUGE tetap dipertahankan sebagai `PROVISIONAL` dan belum dapat dihitung sebagai evaluasi final.
- **Status Akhir**: **Tahap D — Selesai.** Siap diperiksa sebelum melanjutkan ke **Tahap E — Pengujian Keseluruhan**.
