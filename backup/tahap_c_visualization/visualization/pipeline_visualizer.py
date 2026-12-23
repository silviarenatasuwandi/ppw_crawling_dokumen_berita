"""Modul visualisasi diagram alur pipeline TextRank Summarization."""

import json
import logging
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt

logger = logging.getLogger(__name__)


def _safe_load_json(path: Path) -> Any:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def plot_pipeline_diagram(
    output_dir: str | Path = "reports/figures",
    processed_dir: str | Path = "data/processed",
    output_data_dir: str | Path = "data/output",
    extracted_dir: str | Path = "data/extracted",
) -> Path:
    """Membuat diagram alur pipeline 10 tahap TextRank Summarization menggunakan Matplotlib."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    target_path = out_dir / "01_pipeline_textrank.png"

    extracted = _safe_load_json(Path(extracted_dir) / "extracted_articles.json") or []
    processed = _safe_load_json(Path(processed_dir) / "processed_articles.json") or []
    sentences = _safe_load_json(Path(processed_dir) / "article_sentences.json") or {}
    vectors = _safe_load_json(Path(processed_dir) / "sentence_vectors.json") or {}
    similarity = _safe_load_json(Path(processed_dir) / "similarity_scores.json") or {}
    graph_stats = _safe_load_json(Path(processed_dir) / "graph_statistics.json") or {}
    pagerank = _safe_load_json(Path(processed_dir) / "pagerank_scores.json") or {}
    summaries = _safe_load_json(Path(output_data_dir) / "summaries.json") or {}
    rouge = _safe_load_json(Path(output_data_dir) / "rouge_evaluation.json") or {}

    n_articles = len(extracted) if isinstance(extracted, list) else 5
    n_words_before = sum(a.get("word_count_before", 0) for a in processed) if isinstance(processed, list) else 0
    n_words_after = sum(a.get("word_count_after", 0) for a in processed) if isinstance(processed, list) else 0
    n_sentences = sentences.get("statistics", {}).get("total_sentences", 0)
    n_nonzero = vectors.get("statistics", {}).get("total_non_zero_features", 0)
    n_pairs = similarity.get("statistics", {}).get("total_pairs", 0)
    n_edges_after = graph_stats.get("overall_statistics", {}).get("total_edges_after_filtering", 0)
    n_nodes_scored = pagerank.get("overall_statistics", {}).get("total_nodes_scored", 0)
    n_summary_sents = summaries.get("statistics", {}).get("total_summary_sentences", 0)
    eval_status = str(rouge.get("evaluation_status", "provisional")).upper()

    steps = [
        ("1. Crawling", f"Liputan6 Kesehatan\n({n_articles} URL valid)", "#1F4E78"),
        ("2. Ekstraksi", f"Judul, Metadata, Konten\n({n_articles} artikel bersih)", "#245E8F"),
        ("3. Preprocessing", f"Clean, Stopword, Stem\n({n_words_before} -> {n_words_after} token)", "#2B6FA8"),
        ("4. Segmentasi Kalimat", f"Pemisahan Kalimat\n({n_sentences} kalimat)", "#3280BF"),
        ("5. TF-IDF", f"Vektor per Artikel\n({n_nonzero} fitur non-zero)", "#2E8B57"),
        ("6. Cosine Similarity", f"Pasangan Unik i < j\n({n_pairs} pasangan)", "#3A9D68"),
        ("7. Graph & Filtering", f"Threshold >= 0.2\n({n_sentences} node, {n_edges_after} edge)", "#D97706"),
        ("8. PageRank", f"Weighted TextRank\n({n_nodes_scored} node diskor)", "#EA580C"),
        ("9. Sentence Extraction", f"Rasio 20% (ceil)\n({n_summary_sents} kalimat terpilih)", "#B91C1C"),
        ("10. ROUGE Evaluation", f"ROUGE-1, ROUGE-2, ROUGE-L\n(Status: {eval_status})", "#6D28D9"),
    ]

    fig, ax = plt.subplots(figsize=(15, 6.8), dpi=220)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.6)
    ax.axis("off")

    fig.suptitle(
        "Diagram Alur Pipeline Sistem TextRank Summarization Berita Kesehatan Liputan6",
        fontsize=14,
        fontweight="bold",
        y=0.96,
    )
    ax.set_title(
        f"Data Aktual: {n_articles} Artikel Kesehatan | {n_sentences} Kalimat Sumber | "
        f"{n_summary_sents} Kalimat Ringkasan | Evaluasi ROUGE: {eval_status}",
        fontsize=10,
        color="#374151",
        pad=8,
    )

    box_w = 1.68
    box_h = 1.05
    xs = [0.25 + i * 1.92 for i in range(5)]
    top_y = 2.75
    bot_y = 0.85

    positions: list[tuple[float, float]] = []
    for idx, (title, subtitle, color) in enumerate(steps):
        row = 0 if idx < 5 else 1
        col = idx if idx < 5 else idx - 5
        x = xs[col]
        y = top_y if row == 0 else bot_y
        positions.append((x, y))

        rect = patches.FancyBboxPatch(
            (x, y),
            box_w,
            box_h,
            boxstyle="round,pad=0.04,rounding_size=0.10",
            linewidth=1.5,
            edgecolor=color,
            facecolor=color,
            alpha=0.92,
        )
        ax.add_patch(rect)
        ax.text(
            x + box_w / 2,
            y + box_h * 0.67,
            title,
            ha="center",
            va="center",
            fontsize=9.5,
            fontweight="bold",
            color="white",
        )
        ax.text(
            x + box_w / 2,
            y + box_h * 0.30,
            subtitle,
            ha="center",
            va="center",
            fontsize=8.0,
            color="#F9FAFB",
        )

    arrow_kw = dict(arrowstyle="-|>,head_width=0.22,head_length=0.35", lw=1.8, color="#374151")
    for idx in range(4):
        x1, y1 = positions[idx]
        x2, _ = positions[idx + 1]
        ax.annotate("", xy=(x2 - 0.04, y1 + box_h / 2), xytext=(x1 + box_w + 0.04, y1 + box_h / 2), arrowprops=arrow_kw)

    # Panah penghubung dari langkah 5 (baris atas kanan) ke langkah 6 (baris bawah kiri)
    x5, y5 = positions[4]
    x6, y6 = positions[5]
    mid_y = (y5 + y6 + box_h) / 2
    ax.plot(
        [x5 + box_w / 2, x5 + box_w / 2, x6 + box_w / 2],
        [y5 - 0.04, mid_y, mid_y],
        color="#374151",
        lw=1.8,
    )
    ax.annotate(
        "",
        xy=(x6 + box_w / 2, y6 + box_h + 0.05),
        xytext=(x6 + box_w / 2, mid_y),
        arrowprops=arrow_kw,
    )

    for idx in range(5, 9):
        x1, y1 = positions[idx]
        x2, _ = positions[idx + 1]
        ax.annotate("", xy=(x2 - 0.04, y1 + box_h / 2), xytext=(x1 + box_w + 0.04, y1 + box_h / 2), arrowprops=arrow_kw)

    fig.text(
        0.5,
        0.03,
        "Sumber: Artefak aktual proyek TextRank Summarization (data/extracted, data/processed, data/output).",
        ha="center",
        fontsize=8.5,
        color="#6B7280",
    )
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    fig.savefig(target_path, dpi=220)
    plt.close(fig)
    logger.info("Menyimpan diagram pipeline ke %s.", target_path)
    return target_path
