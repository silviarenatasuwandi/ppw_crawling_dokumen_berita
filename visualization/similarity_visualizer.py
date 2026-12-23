"""Modul visualisasi heatmap matriks Cosine Similarity per artikel."""

from io import BytesIO
import json
import logging
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

logger = logging.getLogger(__name__)


def load_similarity_scores(similarity_path: str | Path = "data/processed/similarity_scores.json") -> dict[str, Any]:
    path = Path(similarity_path)
    if not path.exists():
        raise FileNotFoundError(f"Berkas similarity_scores.json tidak ditemukan: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _build_similarity_heatmap_figure(article_sim: dict[str, Any]) -> tuple[matplotlib.figure.Figure, str]:
    """Membangun Figure Matplotlib untuk heatmap matriks Cosine Similarity satu artikel."""
    aid = str(article_sim["article_id"])
    title = str(article_sim.get("title") or "")
    matrix = np.asarray(article_sim["similarity_matrix"], dtype=float)
    n = matrix.shape[0]

    fig_size = 7.8 if n <= 35 else 9.2
    fig, ax = plt.subplots(figsize=(fig_size, fig_size * 0.88), dpi=200)
    im = ax.imshow(matrix, cmap="YlGnBu", vmin=0.0, vmax=1.0, aspect="auto")

    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Skor Cosine Similarity", fontsize=9.5)

    step = 1 if n <= 30 else 2 if n <= 45 else 3
    ticks = list(range(0, n, step))
    tick_labels = [f"S{i}" for i in ticks]
    ax.set_xticks(ticks)
    ax.set_xticklabels(tick_labels, fontsize=7.5, rotation=90)
    ax.set_yticks(ticks)
    ax.set_yticklabels(tick_labels, fontsize=7.5)

    ax.set_xlabel("Indeks Kalimat (S_j)", fontsize=9.5)
    ax.set_ylabel("Indeks Kalimat (S_i)", fontsize=9.5)
    ax.set_title(
        f"Heatmap Cosine Similarity — Artikel {aid}\n"
        f"{title}\n"
        f"(N={n} kalimat | Pasangan={article_sim['pair_count']} | "
        f"Max Off-Diag={article_sim['max_similarity']:.4f} | Mean={article_sim['mean_similarity']:.4f})",
        fontsize=10,
        fontweight="bold",
        pad=10,
    )

    fig.tight_layout()
    return fig, aid


def render_similarity_heatmap_png_bytes(article_sim: dict[str, Any]) -> bytes:
    """Merender heatmap Cosine Similarity ke bytes PNG di memori."""
    fig, _ = _build_similarity_heatmap_figure(article_sim)
    buf = BytesIO()
    try:
        fig.savefig(buf, format="png", dpi=200)
        return buf.getvalue()
    finally:
        plt.close(fig)


def plot_article_similarity_heatmap(
    article_sim: dict[str, Any],
    output_dir: str | Path = "reports/figures",
) -> Path:
    """Membuat heatmap matriks Cosine Similarity untuk satu artikel."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    fig, aid = _build_similarity_heatmap_figure(article_sim)
    target_path = out_dir / f"04_similarity_heatmap_{aid}.png"
    try:
        fig.savefig(target_path, dpi=200)
    finally:
        plt.close(fig)
    logger.info("Menyimpan heatmap similarity artikel %s ke %s.", aid, target_path)
    return target_path


def generate_similarity_heatmaps(
    similarity_path: str | Path = "data/processed/similarity_scores.json",
    output_dir: str | Path = "reports/figures",
) -> list[Path]:
    """Menghasilkan heatmap Cosine Similarity untuk seluruh artikel."""
    data = load_similarity_scores(similarity_path)
    articles = data.get("articles", [])
    if not articles:
        raise ValueError("Daftar artikel pada similarity_scores.json kosong.")
    return [
        plot_article_similarity_heatmap(art, output_dir=output_dir)
        for art in articles
    ]
