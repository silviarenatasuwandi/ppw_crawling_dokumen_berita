"""Modul visualisasi distribusi dan peringkat Top-10 skor PageRank per artikel."""

import json
import logging
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

logger = logging.getLogger(__name__)


def load_pagerank_scores(pagerank_path: str | Path = "data/processed/pagerank_scores.json") -> dict[str, Any]:
    path = Path(pagerank_path)
    if not path.exists():
        raise FileNotFoundError(f"Berkas pagerank_scores.json tidak ditemukan: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def plot_pagerank_top10(
    pagerank_path: str | Path = "data/processed/pagerank_scores.json",
    output_dir: str | Path = "reports/figures",
    top_n: int = 10,
) -> Path:
    """Membuat grafik batang horizontal Top-10 kalimat dengan skor PageRank tertinggi per artikel."""
    data = load_pagerank_scores(pagerank_path)
    articles = data.get("articles", [])
    if not articles:
        raise ValueError("Daftar artikel pada pagerank_scores.json kosong.")

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    target_path = out_dir / "06_pagerank_top10_per_article.png"

    n_articles = len(articles)
    fig, axes = plt.subplots(n_articles, 1, figsize=(13.5, 3.7 * n_articles), dpi=200)
    axes_list = np.atleast_1d(axes).tolist()

    for ax, art in zip(axes_list, articles):
        top_items = list(art.get("ranked_sentences", []))[:top_n]
        labels = []
        scores = []
        for item in reversed(top_items):
            snippet = str(item.get("original_sentence") or "").strip()
            if len(snippet) > 65:
                snippet = snippet[:62] + "..."
            labels.append(f"#{item['rank']} [S{item['sentence_index']}] {snippet}")
            scores.append(float(item["pagerank_score"]))

        colors = ["#DC2626" if idx == len(scores) - 1 else "#EA580C" if idx >= len(scores) - 3 else "#F59E0B" for idx in range(len(scores))]
        bars = ax.barh(labels, scores, color=colors, alpha=0.90)
        max_sc = max(scores) if scores else 0.1
        for bar, sc in zip(bars, scores):
            ax.text(sc + max_sc * 0.012, bar.get_y() + bar.get_height() / 2, f"{sc:.6f}", va="center", fontsize=8)

        ax.set_xlim(0, max_sc * 1.16)
        ax.set_title(
            f"Artikel {art['article_id']}: {art.get('title', '')}\n"
            f"(Node={art['node_count']}, Edge={art['edge_count']}, Isolated={art['isolated_node_count']})",
            fontsize=9.2,
            fontweight="bold",
            loc="left",
        )
        ax.set_xlabel("Skor PageRank / TextRank", fontsize=8.5)
        ax.tick_params(axis="y", labelsize=8)
        ax.grid(axis="x", linestyle="--", alpha=0.35)

    fig.suptitle("Top 10 Kalimat dengan Skor PageRank Tertinggi per Artikel", fontsize=13.5, fontweight="bold", y=0.995)
    fig.tight_layout(rect=(0, 0.01, 1, 0.98))
    fig.savefig(target_path, dpi=200)
    plt.close(fig)
    logger.info("Menyimpan visualisasi Top 10 PageRank ke %s.", target_path)
    return target_path


def generate_pagerank_visualizations(
    pagerank_path: str | Path = "data/processed/pagerank_scores.json",
    output_dir: str | Path = "reports/figures",
) -> list[Path]:
    return [plot_pagerank_top10(pagerank_path=pagerank_path, output_dir=output_dir)]
