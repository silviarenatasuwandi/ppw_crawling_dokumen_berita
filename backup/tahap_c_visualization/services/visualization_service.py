"""Layanan katalog dan penyajian gambar visualisasi penelitian."""

from pathlib import Path
from typing import Any

from config import FIGURES_DIR


class VisualizationService:
    """Mengelola daftar gambar PNG dari reports/figures/ beserta judul dan penjelasannya."""

    def __init__(self, base_dir: str | Path = ".") -> None:
        self.base_dir = Path(base_dir)
        self.figures_dir = self.base_dir / FIGURES_DIR

    @staticmethod
    def _figure_catalog_definitions() -> list[dict[str, str]]:
        return [
            {
                "filename": "01_pipeline_textrank.png",
                "category": "Pipeline",
                "title": "Diagram Alur Pipeline TextRank Summarization",
                "description": "Menampilkan alur 10 tahap sistem mulai dari Crawling berita DetikSport hingga Evaluasi ROUGE beserta statistik aktual.",
            },
            {
                "filename": "02_tfidf_top_terms_per_article.png",
                "category": "TF-IDF",
                "title": "Top 10 Kata Berbobot TF-IDF Tertinggi per Artikel",
                "description": "Memperlihatkan 10 kata dengan akumulasi bobot TF-IDF L2 tertinggi untuk setiap artikel.",
            },
            {
                "filename": "03_tfidf_distribution_and_features.png",
                "category": "TF-IDF",
                "title": "Distribusi Bobot & Kepadatan Fitur TF-IDF",
                "description": "Histogram bobot fitur non-zero dan perbandingan jumlah fitur per kalimat antarartikel.",
            },
            {
                "filename": "04_similarity_heatmap_8355494.png",
                "category": "Cosine Similarity",
                "title": "Heatmap Cosine Similarity — Artikel 8355494",
                "description": "Matriks kemiripan antar 29 kalimat pada artikel Tantangan Obesitas dan Diabetes.",
            },
            {
                "filename": "04_similarity_heatmap_8355219.png",
                "category": "Cosine Similarity",
                "title": "Heatmap Cosine Similarity — Artikel 8355219",
                "description": "Matriks kemiripan antar 55 kalimat pada artikel 7 Selebritas Gangguan Bipolar.",
            },
            {
                "filename": "04_similarity_heatmap_8355375.png",
                "category": "Cosine Similarity",
                "title": "Heatmap Cosine Similarity — Artikel 8355375",
                "description": "Matriks kemiripan antar 45 kalimat pada artikel 6 Manfaat Menonton Ulang Serial Favorit.",
            },
            {
                "filename": "04_similarity_heatmap_8355321.png",
                "category": "Cosine Similarity",
                "title": "Heatmap Cosine Similarity — Artikel 8355321",
                "description": "Matriks kemiripan antar 54 kalimat pada artikel Black Mold Jamur di Dinding Rumah.",
            },
            {
                "filename": "04_similarity_heatmap_8355297.png",
                "category": "Cosine Similarity",
                "title": "Heatmap Cosine Similarity — Artikel 8355297",
                "description": "Matriks kemiripan antar 44 kalimat pada artikel 4 Cara agar Cepat Move On.",
            },
            {
                "filename": "05_graph_similarity_8355494.png",
                "category": "Graph TextRank",
                "title": "Graph Kalimat TextRank — Artikel 8355494",
                "description": "Graf 29 node dan 14 edge (>= 0.2) beserta 11 isolated nodes.",
            },
            {
                "filename": "05_graph_similarity_8355219.png",
                "category": "Graph TextRank",
                "title": "Graph Kalimat TextRank — Artikel 8355219",
                "description": "Graf 55 node dan 55 edge (>= 0.2) beserta 9 isolated nodes.",
            },
            {
                "filename": "05_graph_similarity_8355375.png",
                "category": "Graph TextRank",
                "title": "Graph Kalimat TextRank — Artikel 8355375",
                "description": "Graf 45 node dan 54 edge (>= 0.2) beserta 5 isolated nodes.",
            },
            {
                "filename": "05_graph_similarity_8355321.png",
                "category": "Graph TextRank",
                "title": "Graph Kalimat TextRank — Artikel 8355321",
                "description": "Graf 54 node dan 66 edge (>= 0.2) beserta 7 isolated nodes.",
            },
            {
                "filename": "05_graph_similarity_8355297.png",
                "category": "Graph TextRank",
                "title": "Graph Kalimat TextRank — Artikel 8355297",
                "description": "Graf 44 node dan 33 edge (>= 0.2) beserta 7 isolated nodes.",
            },
            {
                "filename": "06_pagerank_top10_per_article.png",
                "category": "PageRank",
                "title": "Top 10 Kalimat Skor PageRank Tertinggi per Artikel",
                "description": "Peringkat 10 kalimat dengan skor PageRank tertinggi untuk kelima artikel.",
            },
            {
                "filename": "07_summarization_comparison.png",
                "category": "Summarization",
                "title": "Perbandingan Jumlah Kalimat dan Kata Ringkasan",
                "description": "Perbandingan jumlah kalimat & kata sumber terhadap hasil ringkasan ekstraktif (rasio 20% ceil).",
            },
            {
                "filename": "08_summarization_text_comparison.png",
                "category": "Summarization",
                "title": "Perbandingan Teks Sumber vs Ringkasan Ekstraktif",
                "description": "Panel perbandingan cuplikan teks artikel asli dengan ringkasan ekstraktif TextRank.",
            },
            {
                "filename": "09_rouge_per_article_metrics.png",
                "category": "Evaluasi ROUGE",
                "title": "Skor ROUGE-1, ROUGE-2, dan ROUGE-L per Artikel",
                "description": "Perbandingan Precision, Recall, dan F1-score pada kelima artikel (status tercatat pada rouge_evaluation.json).",
            },
            {
                "filename": "10_rouge_macro_average.png",
                "category": "Evaluasi ROUGE",
                "title": "Macro-Average Evaluasi ROUGE",
                "description": "Rata-rata makro ROUGE-1, ROUGE-2, dan ROUGE-L seluruh artikel beserta label status evaluasi.",
            },
        ]

    def get_figures(self, category: str | None = None) -> list[dict[str, Any]]:
        """Mengembalikan daftar metadata gambar yang tersedia di reports/figures/."""
        catalog = self._figure_catalog_definitions()
        items: list[dict[str, Any]] = []
        for entry in catalog:
            if category and entry["category"].lower() != category.lower():
                continue
            path = self.figures_dir / entry["filename"]
            items.append(
                {
                    **entry,
                    "exists": path.exists(),
                    "size_kb": round(path.stat().st_size / 1024.0, 1) if path.exists() else 0.0,
                }
            )
        return items

    def get_figure_path(self, filename: str) -> Path:
        """Mengembalikan path aman untuk file gambar PNG di reports/figures/."""
        safe_name = Path(filename).name
        if safe_name != filename or not safe_name.lower().endswith(".png"):
            raise ValueError("Nama berkas visualisasi tidak valid.")
        target = self.figures_dir / safe_name
        if not target.exists():
            raise FileNotFoundError(f"Berkas gambar tidak ditemukan: {safe_name}")
        return target
