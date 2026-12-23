"""Layanan katalog dan penyajian gambar visualisasi penelitian DetikSport."""

import json
from pathlib import Path
from typing import Any

from config import EXTRACTED_DATA_DIR, FIGURES_DIR, OUTPUT_DATA_DIR, PROCESSED_DATA_DIR


class VisualizationService:
    """Mengelola daftar gambar PNG dari reports/figures/ beserta judul dan penjelasannya."""

    def __init__(self, base_dir: str | Path = ".") -> None:
        self.base_dir = Path(base_dir)
        self.figures_dir = self.base_dir / FIGURES_DIR
        self.extracted_dir = self.base_dir / EXTRACTED_DATA_DIR
        self.processed_dir = self.base_dir / PROCESSED_DATA_DIR
        self.output_dir = self.base_dir / OUTPUT_DATA_DIR

    @staticmethod
    def _load_json_optional(path: Path, default: Any) -> Any:
        if not path.is_file():
            return default
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return default

    def _build_article_metadata_map(self) -> tuple[list[str], dict[str, dict[str, Any]]]:
        """Mengambil daftar ID artikel dan statistik graf aktual dari artefak JSON."""
        extracted = self._load_json_optional(self.extracted_dir / "extracted_articles.json", [])
        graph_stats = self._load_json_optional(self.processed_dir / "graph_statistics.json", {})
        similarity = self._load_json_optional(self.processed_dir / "similarity_scores.json", {})

        meta: dict[str, dict[str, Any]] = {}
        ordered_ids: list[str] = []

        if isinstance(extracted, list):
            for item in extracted:
                if not isinstance(item, dict):
                    continue
                aid = str(item.get("article_id") or "").strip()
                if not aid:
                    continue
                ordered_ids.append(aid)
                meta[aid] = {"title": str(item.get("title") or f"Artikel {aid}")}

        for art in graph_stats.get("per_article_statistics", []) if isinstance(graph_stats, dict) else []:
            if not isinstance(art, dict):
                continue
            aid = str(art.get("article_id") or "").strip()
            if not aid:
                continue
            if aid not in meta:
                ordered_ids.append(aid)
                meta[aid] = {"title": str(art.get("title") or f"Artikel {aid}")}
            meta[aid].update(
                {
                    "node_count": int(art.get("node_count", 0)),
                    "edges_after_filtering": int(art.get("edge_count_after_filtering", 0)),
                    "isolated_node_count": int(art.get("isolated_node_count", 0)),
                }
            )

        for art in similarity.get("articles", []) if isinstance(similarity, dict) else []:
            if not isinstance(art, dict):
                continue
            aid = str(art.get("article_id") or "").strip()
            if not aid:
                continue
            if aid not in meta:
                ordered_ids.append(aid)
                meta[aid] = {"title": str(art.get("title") or f"Artikel {aid}")}
            meta[aid].setdefault("sentence_count", int(art.get("sentence_count", 0)))

        return ordered_ids, meta

    def _figure_catalog_definitions(self) -> list[dict[str, str]]:
        ordered_ids, article_meta = self._build_article_metadata_map()
        article_count = len(ordered_ids) or 10

        catalog: list[dict[str, str]] = [
            {
                "filename": "01_pipeline_textrank.png",
                "category": "Pipeline",
                "title": "Diagram Alur Pipeline TextRank Summarization",
                "description": (
                    f"Menampilkan alur 10 tahap sistem mulai dari Crawling berita DetikSport ({article_count} artikel) "
                    "hingga Evaluasi ROUGE beserta statistik aktual."
                ),
            },
            {
                "filename": "02_tfidf_top_terms_per_article.png",
                "category": "TF-IDF",
                "title": "Top 10 Kata Berbobot TF-IDF Tertinggi per Artikel",
                "description": f"Memperlihatkan 10 kata dengan akumulasi bobot TF-IDF L2 tertinggi untuk setiap artikel DetikSport ({article_count} artikel).",
            },
            {
                "filename": "03_tfidf_distribution_and_features.png",
                "category": "TF-IDF",
                "title": "Distribusi Bobot & Kepadatan Fitur TF-IDF",
                "description": "Histogram bobot fitur non-zero dan perbandingan jumlah fitur per kalimat antarartikel DetikSport.",
            },
        ]

        for aid in ordered_ids:
            info = article_meta.get(aid, {})
            title = info.get("title") or f"Artikel {aid}"
            sent_count = info.get("node_count") or info.get("sentence_count") or 0
            catalog.append(
                {
                    "filename": f"04_similarity_heatmap_{aid}.png",
                    "category": "Cosine Similarity",
                    "title": f"Heatmap Cosine Similarity — Artikel {aid}",
                    "description": f"Matriks kemiripan antar {sent_count} kalimat pada artikel \"{title}\".",
                }
            )

        for aid in ordered_ids:
            info = article_meta.get(aid, {})
            nodes = info.get("node_count", 0)
            edges = info.get("edges_after_filtering", 0)
            isolated = info.get("isolated_node_count", 0)
            catalog.append(
                {
                    "filename": f"05_graph_similarity_{aid}.png",
                    "category": "Graph TextRank",
                    "title": f"Graph Kalimat TextRank — Artikel {aid}",
                    "description": f"Graf {nodes} node dan {edges} edge (>= 0.2) beserta {isolated} isolated nodes.",
                }
            )

        catalog.extend(
            [
                {
                    "filename": "06_pagerank_top10_per_article.png",
                    "category": "PageRank",
                    "title": "Top 10 Kalimat Skor PageRank Tertinggi per Artikel",
                    "description": f"Peringkat kalimat dengan skor PageRank tertinggi untuk {article_count} artikel DetikSport.",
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
                    "description": "Panel perbandingan cuplikan teks artikel DetikSport asli dengan ringkasan ekstraktif TextRank.",
                },
                {
                    "filename": "09_rouge_per_article_metrics.png",
                    "category": "Evaluasi ROUGE",
                    "title": "Skor ROUGE-1, ROUGE-2, dan ROUGE-L per Artikel",
                    "description": f"Perbandingan Precision, Recall, dan F1-score pada {article_count} artikel DetikSport (status tercatat pada rouge_evaluation.json).",
                },
                {
                    "filename": "10_rouge_macro_average.png",
                    "category": "Evaluasi ROUGE",
                    "title": "Macro-Average Evaluasi ROUGE",
                    "description": f"Rata-rata makro ROUGE-1, ROUGE-2, dan ROUGE-L seluruh {article_count} artikel DetikSport beserta label status evaluasi.",
                },
            ]
        )
        return catalog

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
