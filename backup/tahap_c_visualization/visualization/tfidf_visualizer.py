"""Modul visualisasi bobot kata dan distribusi fitur TF-IDF dari data aktual."""

import json
import logging
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

logger = logging.getLogger(__name__)


def load_sentence_vectors(vectors_path: str | Path = "data/processed/sentence_vectors.json") -> dict[str, Any]:
    path = Path(vectors_path)
    if not path.exists():
        raise FileNotFoundError(f"Berkas vektor TF-IDF tidak ditemukan: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def plot_tfidf_top_terms(
    vectors_path: str | Path = "data/processed/sentence_vectors.json",
    output_dir: str | Path = "reports/figures",
    top_n: int = 10,
) -> Path:
    """Menampilkan top kata dengan bobot TF-IDF rata-rata/maksimum tertinggi per artikel."""
    data = load_sentence_vectors(vectors_path)
    articles = data.get("articles", [])
    if not articles:
        raise ValueError("Data artikel pada sentence_vectors.json kosong.")

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    target_path = out_dir / "02_tfidf_top_terms_per_article.png"

    n_articles = len(articles)
    cols = 2
    rows = (n_articles + 1) // 2
    fig, axes = plt.subplots(rows, cols, figsize=(14, 4.2 * rows), dpi=200)
    axes_flat = np.atleast_1d(axes).flatten()

    for idx, art in enumerate(articles):
        ax = axes_flat[idx]
        vocab = art.get("vocabulary", [])
        sentences = art.get("sentences", [])
        if not vocab or not sentences:
            ax.set_visible(False)
            continue

        mat = np.array([s["tfidf_vector"] for s in sentences], dtype=float)
        # Rata-rata bobot TF-IDF pada kalimat yang memuat kata (agar kata bermakna di kalimat relevan menonjol)
        sum_weights = mat.sum(axis=0)
        top_indices = np.argsort(sum_weights)[::-1][:top_n]
        top_terms = [vocab[i] for i in top_indices][::-1]
        top_scores = [float(sum_weights[i]) for i in top_indices][::-1]

        bars = ax.barh(top_terms, top_scores, color="#2563EB", alpha=0.88)
        for bar, val in zip(bars, top_scores):
            ax.text(val + max(top_scores) * 0.015, bar.get_y() + bar.get_height() / 2, f"{val:.3f}", va="center", fontsize=8)

        short_title = (art.get("title") or "")[:48]
        ax.set_title(f"Artikel {art['article_id']}: {short_title}...\n(Vocab={len(vocab)}, N={len(sentences)})", fontsize=9.5, fontweight="bold")
        ax.set_xlabel("Akumulasi Bobot TF-IDF L2 Lintas Kalimat", fontsize=8.5)
        ax.set_xlim(0, max(top_scores) * 1.18 if top_scores else 1.0)
        ax.grid(axis="x", linestyle="--", alpha=0.35)

    for extra_idx in range(n_articles, len(axes_flat)):
        axes_flat[extra_idx].set_visible(False)

    fig.suptitle("Top 10 Kata Berbobot TF-IDF Tertinggi per Artikel Liputan6 Kesehatan", fontsize=13, fontweight="bold", y=0.99)
    fig.tight_layout(rect=(0, 0.02, 1, 0.96))
    fig.savefig(target_path, dpi=200)
    plt.close(fig)
    logger.info("Menyimpan visualisasi top term TF-IDF ke %s.", target_path)
    return target_path


def plot_tfidf_distribution(
    vectors_path: str | Path = "data/processed/sentence_vectors.json",
    output_dir: str | Path = "reports/figures",
) -> Path:
    """Menampilkan distribusi bobot TF-IDF non-zero dan perbandingan jumlah fitur antarkalimat."""
    data = load_sentence_vectors(vectors_path)
    articles = data.get("articles", [])
    if not articles:
        raise ValueError("Data artikel pada sentence_vectors.json kosong.")

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    target_path = out_dir / "03_tfidf_distribution_and_features.png"

    all_nz_weights: list[float] = []
    nz_counts_per_article: list[list[int]] = []
    labels: list[str] = []

    for art in articles:
        labels.append(f"Art {art['article_id']}\n(N={art['sentence_count']})")
        counts = []
        for s in art.get("sentences", []):
            nz = s.get("non_zero_features", [])
            counts.append(len(nz))
            for feat in nz:
                all_nz_weights.append(float(feat["tfidf"]))
        nz_counts_per_article.append(counts)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2), dpi=200)

    ax1.hist(all_nz_weights, bins=24, color="#059669", edgecolor="white", alpha=0.88)
    mean_w = float(np.mean(all_nz_weights)) if all_nz_weights else 0.0
    ax1.axvline(mean_w, color="#DC2626", linestyle="--", linewidth=1.6, label=f"Rata-rata = {mean_w:.4f}")
    ax1.set_title(f"Distribusi Bobot Fitur TF-IDF Non-Zero\n(Total = {len(all_nz_weights)} fitur pada 227 kalimat)", fontsize=10.5, fontweight="bold")
    ax1.set_xlabel("Nilai Bobot TF-IDF (L2 Normalized)", fontsize=9.5)
    ax1.set_ylabel("Frekuensi Fitur", fontsize=9.5)
    ax1.legend()
    ax1.grid(axis="y", linestyle="--", alpha=0.35)

    bp = ax2.boxplot(nz_counts_per_article, tick_labels=labels, patch_artist=True)
    for patch in bp["boxes"]:
        patch.set_facecolor("#3B82F6")
        patch.set_alpha(0.70)
    ax2.set_title("Perbandingan Jumlah Fitur Non-Zero per Kalimat Antarartikel", fontsize=10.5, fontweight="bold")
    ax2.set_ylabel("Jumlah Fitur TF-IDF Non-Zero per Kalimat", fontsize=9.5)
    ax2.grid(axis="y", linestyle="--", alpha=0.35)

    fig.suptitle("Analisis Distribusi Bobot dan Kepadatan Fitur TF-IDF", fontsize=13, fontweight="bold", y=0.98)
    fig.tight_layout(rect=(0, 0.02, 1, 0.94))
    fig.savefig(target_path, dpi=200)
    plt.close(fig)
    logger.info("Menyimpan visualisasi distribusi TF-IDF ke %s.", target_path)
    return target_path


def generate_tfidf_visualizations(
    vectors_path: str | Path = "data/processed/sentence_vectors.json",
    output_dir: str | Path = "reports/figures",
) -> list[Path]:
    """Menjalankan seluruh visualisasi TF-IDF dan mengembalikan daftar path PNG."""
    return [
        plot_tfidf_top_terms(vectors_path=vectors_path, output_dir=output_dir),
        plot_tfidf_distribution(vectors_path=vectors_path, output_dir=output_dir),
    ]
