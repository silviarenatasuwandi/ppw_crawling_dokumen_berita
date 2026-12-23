# Laporan Tahap 9 — Graph Construction dan Edge Filtering

## 1. Tujuan Pembangunan Graph

Membangun struktur **undirected weighted graph** per artikel dari hasil pembobotan TF-IDF dan skor Cosine Similarity (Tahap 6–8), lalu melakukan **edge filtering** berdasarkan ambang batas `SIMILARITY_THRESHOLD = 0.2` sehingga hanya hubungan kemiripan kalimat yang signifikan yang dipertahankan sebelum perhitungan PageRank/TextRank pada tahap berikutnya.

## 2. File yang Dibuat atau Diubah

- [src/graph/graph_builder.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/src/graph/graph_builder.py) (diubah): Implementasi `SentenceGraphBuilder` (`create_nodes()`, `create_edges()`, `build_article_graph()`, `build_all_graphs()`, `validate_graph()`, `serialize_graph()`, `save_graph_to_json()`, `build_from_similarity_file()`, `save_graph_nodes_to_database()`) berbasis `NetworkX 3.6.1`.
- [src/graph/graph_filter.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/src/graph/graph_filter.py) (diubah): Implementasi `filter_edges_by_threshold()`, `filter_article_graph()`, `filter_all_graphs()`, `validate_filtered_graph()`, `get_graph_statistics()`, serta class `SentenceGraphFilter` (`process_and_save()`, `save_filtered_graph_to_database()`).
- [tests/test_graph.py](file:///d:/SEMESTER%207/PPW/textrank-summarization/tests/test_graph.py) (dibuat): 5 pengujian unit dan konsistensi 5 artikel aktual.
- [data/processed/graph_data.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/graph_data.json) (dibuat): Data node dan edge graph hasil filtering untuk seluruh 5 artikel aktual.
- [data/processed/graph_statistics.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/graph_statistics.json) (dibuat): Ringkasan statistik graf sebelum dan sesudah filtering.
- [reports/LAPORAN_GRAPH_CONSTRUCTION.md](file:///d:/SEMESTER%207/PPW/textrank-summarization/reports/LAPORAN_GRAPH_CONSTRUCTION.md) (dibuat): Laporan hasil Tahap 9.

*(Berkas `extracted_articles.json`, `processed_articles.json`, `article_sentences.json`, `sentence_vectors.json`, dan `similarity_scores.json` tidak diubah.)*

## 3. Representasi Node dan Edge

- **Node (`nx.Graph`)**: Setiap kalimat artikel menjadi 1 node (`node_id = sentence_id`) dengan atribut `article_id`, `sentence_id`, `sentence_index`, `original_sentence`, `tokens`, `stemmed_tokens`, dan `tfidf_vector_ref` (`sentence_id`, `vector_dimension`, `vector_norm`, `non_zero_count`).
- **Edge**: Setiap pasangan unik kalimat dalam artikel yang sama dihubungkan oleh edge dengan atribut `weight` dan `similarity_score` bernilai sama persis dengan skor Cosine Similarity.
- **Isolasi Artikel**: Setiap artikel memiliki graf sendiri; node maupun edge lintas artikel ditolak oleh `SentenceGraphBuilder` dan `validate_filtered_graph()`.

## 4. Alasan Penggunaan Undirected Graph

Hubungan Cosine Similarity bersifat simetris ($\cos(\mathbf{A}, \mathbf{B}) = \cos(\mathbf{B}, \mathbf{A})$), sehingga kemiripan antara kalimat $i$ dan kalimat $j$ tidak memiliki arah sebab-akibat. Oleh karena itu, model TextRank ekstraktif memodelkan graf kalimat sebagai **graf tidak berarah berbobot (`nx.Graph`)**.

## 5. Threshold dan Aturan Filtering

- **Konfigurasi**: `SIMILARITY_THRESHOLD = 0.2` (dari `config.py`).
- **Aturan**:
  $$\text{Pertahankan edge } (u, v) \iff \text{weight}(u, v) \ge 0.2$$
  Edge dengan `weight < 0.2` dihapus setelah graf awal dibangun, bobot edge yang lolos tidak diubah, dan seluruh node (termasuk *isolated nodes* berderajat `0`) tetap dipertahankan beserta seluruh atributnya.

## 6. Ringkasan Statistik Keseluruhan (5 Artikel Aktual)

- **Jumlah artikel diproses**: `5`
- **Total node**: `227` (seluruhnya dipertahankan setelah filtering)
- **Total edge sebelum filtering**: `5.258` (`1.799` di antaranya berbobot `> 0`, `3.459` berbobot `0.0`)
- **Total edge setelah filtering (`weight >= 0.2`)**: `222`
- **Total edge dihapus**: `5.036` (`95,78%` dari seluruh pasangan; atau `1.577` dari `1.799` edge non-zero)
- **Total *isolated nodes***: `39`
- **Rata-rata derajat node keseluruhan**: `1.955947`
- **Rata-rata densitas graf per artikel**: `0.041414`
- **Bobot edge keseluruhan setelah filtering**: `min = 0.200548`, `max = 0.659683`, `mean = 0.284331`

## 7. Statistik per Artikel

| `article_id` | Node | Edge Sebelum (`Non-Zero`) | Edge Sesudah | Edge Dihapus | Isolated Node | Avg Degree | Density | Min Weight | Mean Weight | Max Weight |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `8355494` | 29 | 406 (`139`) | 14 | 392 | 11 | 0.9655 | 0.0345 | 0.2038 | 0.2949 | 0.4878 |
| `8355219` | 55 | 1.485 (`611`) | 55 | 1.430 | 9 | 2.0000 | 0.0370 | 0.2010 | 0.2693 | 0.5349 |
| `8355375` | 45 | 990 (`338`) | 54 | 936 | 5 | 2.4000 | 0.0545 | 0.2014 | 0.2815 | 0.5707 |
| `8355321` | 54 | 1.431 (`400`) | 66 | 1.365 | 7 | 2.4444 | 0.0461 | 0.2005 | 0.2905 | 0.6597 |
| `8355297` | 44 | 946 (`311`) | 33 | 913 | 7 | 1.5000 | 0.0349 | 0.2072 | 0.2970 | 0.5359 |

## 8. Contoh Graph Aktual

- **Artikel `8355494` (*Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan*)**:
  - `29` node kalimat, `406` edge awal → tersaring menjadi `14` edge dengan `11` *isolated nodes* tetap terjaga.
  - Edge terkuat: `8355494_25` ↔ `8355494_26` (`weight = 0.487836`).
- **Artikel `8355321` (*Black Mold Adalah Jamur di Dinding Rumah, Kenali Gejala dan Bahayanya*)**:
  - `54` node kalimat, `1.431` edge awal → tersaring menjadi `66` edge dengan `7` *isolated nodes*.
  - Edge terkuat global: `8355321_31` ↔ `8355321_32` (`weight = 0.659683`).

## 9. Hasil Validasi Graph

Seluruh 5 graf lolos pemeriksaan `validate_graph()` dan `validate_filtered_graph()`:
- `is_undirected = True`
- `nodes_preserved = True` (`node_count` identik sebelum & sesudah filtering)
- `isolated_nodes_preserved = True` (`39` node terisolasi tetap ada)
- `no_self_loops = True`, `no_duplicate_edges = True`, `no_cross_article_edges = True`
- `all_edges_above_threshold = True` (seluruh `222` edge memenuhi `weight >= 0.2` tanpa modifikasi bobot)
- `all_finite = True` (bebas `NaN` dan `Infinity`)

## 10. File Output

- Data graph hasil filtering: [data/processed/graph_data.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/graph_data.json)
- Statistik graph: [data/processed/graph_statistics.json](file:///d:/SEMESTER%207/PPW/textrank-summarization/data/processed/graph_statistics.json)

## 11. Hasil Pengujian Otomatis

Perintah: `C:\Users\ASUS\AppData\Local\Programs\Python\Python311\python.exe -m pytest -v -rs tests/test_graph.py tests/test_similarity.py tests/test_tfidf.py tests/test_sentence_splitter.py tests/test_preprocessing.py tests/test_extraction.py tests/test_crawler.py tests/test_database.py`

- `tests/test_graph.py`: **5 passed** (pembuatan node/edge & atribut, boundary threshold tepat `0.2` vs `< 0.2` & pelestarian isolated node, penolakan self-loop & edge lintas artikel, penyimpanan JSON & integrasi mock `graph_nodes`/`graph_edges`, serta konsistensi 5 artikel aktual).
- `tests/test_similarity.py`: **7 passed**.
- `tests/test_tfidf.py`: **10 passed**.
- `tests/test_sentence_splitter.py`: **7 passed**.
- `tests/test_preprocessing.py`: **7 passed**.
- `tests/test_extraction.py`: **7 passed**.
- `tests/test_crawler.py`: **7 passed**.
- `tests/test_database.py`: **9 passed, 1 skipped** (`test_live_mysql_connection_and_crud_smoke` dilewati karena `DB_CONFIG["password"]` belum diisi di `config.py`).
- **Total**: **59 passed, 1 skipped** dalam `3.18s`.

## 12. Kendala dan Keterbatasan

1. **Integrasi MySQL (`graph_nodes`, `graph_edges`)**: Pemetaan penyimpanan ke tabel `graph_nodes` dan `graph_edges` telah diimplementasikan (`save_graph_nodes_to_database()`, `save_filtered_graph_to_database()`) dan diuji dengan mock terhadap `repository.py`, namun penyimpanan live ke MySQL belum dieksekusi karena `DB_CONFIG["password"]` di `config.py` masih kosong.
2. **Keberadaan *isolated nodes* akibat threshold `0.2`**: Terdapat `39` dari `227` node kalimat yang tidak memiliki edge setelah penyaringan `weight >= 0.2` (terutama judul daftar pendek atau kalimat unik); seluruh node tetap dipertahankan pada graf agar perhitungan PageRank dengan *damping factor* pada tahap berikutnya tetap memberikan skor dasar yang valid untuk setiap kalimat.
