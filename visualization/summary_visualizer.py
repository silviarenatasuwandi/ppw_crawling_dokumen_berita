"""Modul visualisasi hasil ringkasan ekstraktif TextRank per artikel."""

import json
import logging
from pathlib import Path
import textwrap
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

logger = logging.getLogger(__name__)


def load_summaries(summaries_path: str | Path = "data/output/summaries.json") -> dict[str, Any]:
    path = Path(summaries_path)
    if not path.exists():
        raise FileNotFoundError(f"Berkas summaries.json tidak ditemukan: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def plot_summarization_metrics(
    summaries_path: str | Path = "data/output/summaries.json",
    processed_path: str | Path = "data/processed/processed_articles.json",
    output_dir: str | Path = "reports/figures",
) -> Path:
    """Membuat grafik perbandingan jumlah kalimat sumber, kalimat terpilih, rasio, dan jumlah kata."""
    sum_data = load_summaries(summaries_path)
    summaries = sum_data.get("summaries", [])
    if not summaries:
        raise ValueError("Daftar ringkasan pada summaries.json kosong.")

    proc_by_id: dict[str, dict[str, Any]] = {}
    proc_file = Path(processed_path)
    if proc_file.exists():
        proc_list = json.loads(proc_file.read_text(encoding="utf-8"))
        proc_by_id = {str(a["article_id"]): a for a in proc_list}

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    target_path = out_dir / "07_summarization_comparison.png"

    aids = [f"Art {s['article_id']}" for s in summaries]
    total_sents = [int(s["total_sentences"]) for s in summaries]
    selected_sents = [int(s["summary_sentence_count"]) for s in summaries]
    ratios_pct = [float(s["summary_ratio"]) * 100.0 for s in summaries]

    orig_words = [
        int(proc_by_id.get(str(s["article_id"]), {}).get("word_count_before") or len(str(proc_by_id.get(str(s["article_id"]), {}).get("original_content", "")).split()))
        for s in summaries
    ]
    sum_words = [len(str(s["summary_text"]).split()) for s in summaries]

    x = np.arange(len(summaries))
    width = 0.36

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.6), dpi=200)

    b1 = ax1.bar(x - width / 2, total_sents, width, label="Kalimat Sumber", color="#64748B")
    b2 = ax1.bar(x + width / 2, selected_sents, width, label="Kalimat Ringkasan Terpilih", color="#2563EB")
    for rect, val in zip(b1, total_sents):
        ax1.text(rect.get_x() + rect.get_width() / 2, val + 0.8, str(val), ha="center", va="bottom", fontsize=8.5)
    for rect, val, pct in zip(b2, selected_sents, ratios_pct):
        ax1.text(rect.get_x() + rect.get_width() / 2, val + 0.8, f"{val}\n({pct:.1f}%)", ha="center", va="bottom", fontsize=8)

    ax1.set_xticks(x)
    ax1.set_xticklabels(aids, fontsize=9)
    ax1.set_ylabel("Jumlah Kalimat", fontsize=9.5)
    ax1.set_ylim(0, max(total_sents) * 1.2)
    ax1.set_title("Perbandingan Jumlah Kalimat Sumber vs Terpilih\n(Konfigurasi SUMMARY_RATIO = 20%, ceil)", fontsize=10.5, fontweight="bold")
    ax1.legend()
    ax1.grid(axis="y", linestyle="--", alpha=0.35)

    w1 = ax2.bar(x - width / 2, orig_words, width, label="Kata Artikel Asli", color="#94A3B8")
    w2 = ax2.bar(x + width / 2, sum_words, width, label="Kata Ringkasan Ekstraktif", color="#059669")
    for rect, val in zip(w1, orig_words):
        ax2.text(rect.get_x() + rect.get_width() / 2, val + 12, str(val), ha="center", va="bottom", fontsize=8.5)
    for rect, val, orig in zip(w2, sum_words, orig_words):
        pct_w = (val / orig * 100.0) if orig else 0.0
        ax2.text(rect.get_x() + rect.get_width() / 2, val + 12, f"{val}\n({pct_w:.1f}%)", ha="center", va="bottom", fontsize=8)

    ax2.set_xticks(x)
    ax2.set_xticklabels(aids, fontsize=9)
    ax2.set_ylabel("Jumlah Kata", fontsize=9.5)
    ax2.set_ylim(0, max(orig_words) * 1.2)
    ax2.set_title("Perbandingan Panjang Teks Asli vs Ringkasan (Kata)", fontsize=10.5, fontweight="bold")
    ax2.legend()
    ax2.grid(axis="y", linestyle="--", alpha=0.35)

    overall_stats = sum_data.get("statistics", {})
    fig.suptitle(
        f"Statistik Ringkasan Ekstraktif TextRank — Total: {overall_stats.get('total_summary_sentences', sum(selected_sents))} "
        f"dari {overall_stats.get('total_source_sentences', sum(total_sents))} Kalimat "
        f"({overall_stats.get('overall_summary_ratio', 0.0) * 100:.2f}%)",
        fontsize=12.5,
        fontweight="bold",
        y=0.98,
    )
    fig.tight_layout(rect=(0, 0.02, 1, 0.93))
    fig.savefig(target_path, dpi=200)
    plt.close(fig)
    logger.info("Menyimpan visualisasi metrik summarization ke %s.", target_path)
    return target_path


def plot_summarization_text_comparison(
    summaries_path: str | Path = "data/output/summaries.json",
    processed_path: str | Path = "data/processed/processed_articles.json",
    output_dir: str | Path = "reports/figures",
) -> Path:
    """Membuat panel perbandingan cuplikan teks asli vs ringkasan ekstraktif untuk 5 artikel."""
    sum_data = load_summaries(summaries_path)
    summaries = sum_data.get("summaries", [])
    proc_file = Path(processed_path)
    proc_by_id: dict[str, dict[str, Any]] = {}
    if proc_file.exists():
        proc_by_id = {str(a["article_id"]): a for a in json.loads(proc_file.read_text(encoding="utf-8"))}

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    target_path = out_dir / "08_summarization_text_comparison.png"

    n = len(summaries)
    fig, axes = plt.subplots(n, 1, figsize=(15, 3.15 * n), dpi=200)
    axes_list = np.atleast_1d(axes).tolist()

    for ax, sm in zip(axes_list, summaries):
        aid = str(sm["article_id"])
        ax.axis("off")
        orig_full = str(proc_by_id.get(aid, {}).get("original_content") or "").replace("\n\n", " ")
        orig_preview = textwrap.fill(orig_full[:340] + ("..." if len(orig_full) > 340 else ""), width=64)
        sum_full = str(sm["summary_text"])
        sum_preview = textwrap.fill(sum_full[:380] + ("..." if len(sum_full) > 380 else ""), width=64)

        ax.text(
            0.0,
            0.96,
            f"Artikel {aid}: {sm['title']} | Terpilih: {sm['summary_sentence_count']}/{sm['total_sentences']} kalimat "
            f"({sm['summary_ratio']*100:.2f}%) | Indeks: {sm['selected_sentence_indices']}",
            fontsize=9.2,
            fontweight="bold",
            va="top",
            color="#0F172A",
        )
        ax.text(
            0.01,
            0.78,
            f"Cuplikan Teks Asli ({len(orig_full)} karakter):\n{orig_preview}",
            fontsize=8.0,
            va="top",
            family="sans-serif",
            bbox=dict(boxstyle="round,pad=0.45", facecolor="#F1F5F9", edgecolor="#94A3B8"),
        )
        ax.text(
            0.51,
            0.78,
            f"Ringkasan Ekstraktif TextRank ({len(sum_full)} karakter):\n{sum_preview}",
            fontsize=8.0,
            va="top",
            family="sans-serif",
            bbox=dict(boxstyle="round,pad=0.45", facecolor="#EFF6FF", edgecolor="#2563EB"),
        )

    fig.suptitle("Perbandingan Teks Sumber vs Ringkasan Ekstraktif TextRank (5 Artikel Aktual)", fontsize=13, fontweight="bold", y=0.995)
    fig.tight_layout(rect=(0, 0.01, 1, 0.975))
    fig.savefig(target_path, dpi=200)
    plt.close(fig)
    logger.info("Menyimpan visualisasi perbandingan teks ringkasan ke %s.", target_path)
    return target_path


def generate_summary_visualizations(
    summaries_path: str | Path = "data/output/summaries.json",
    processed_path: str | Path = "data/processed/processed_articles.json",
    output_dir: str | Path = "reports/figures",
) -> list[Path]:
    return [
        plot_summarization_metrics(summaries_path=summaries_path, processed_path=processed_path, output_dir=output_dir),
        plot_summarization_text_comparison(summaries_path=summaries_path, processed_path=processed_path, output_dir=output_dir),
    ]
