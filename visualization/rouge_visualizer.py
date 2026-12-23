"""Modul visualisasi hasil evaluasi ROUGE-1, ROUGE-2, dan ROUGE-L.

Menampilkan skor Precision, Recall, dan F1-score per artikel serta macro-average
dengan label eksplisit sesuai status evaluasi pada rouge_evaluation.json
(misalnya PROVISIONAL apabila referensi masih berstatus pending).
"""

import json
import logging
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

logger = logging.getLogger(__name__)


def load_rouge_evaluation(rouge_path: str | Path = "data/output/rouge_evaluation.json") -> dict[str, Any]:
    path = Path(rouge_path)
    if not path.exists():
        raise FileNotFoundError(f"Berkas rouge_evaluation.json tidak ditemukan: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _status_banner(eval_data: dict[str, Any]) -> str:
    status = str(eval_data.get("evaluation_status", "provisional")).upper()
    if status != "FINAL":
        pending_cnt = eval_data.get("reference_status_summary", {}).get("status_counts", {}).get("pending", 0)
        return f"STATUS: {status} (NON-FINAL — {pending_cnt} Referensi Masih Pending)"
    return "STATUS: FINAL (Seluruh Referensi Approved)"


def _plot_pending_rouge_figure(data: dict[str, Any], target_path: Path, heading: str) -> Path:
    """Membuat panel status visualisasi ROUGE saat belum ada referensi yang dievaluasi."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    ref_summary = data.get("reference_status_summary", {})
    counts = ref_summary.get("status_counts", {})
    total_ref = ref_summary.get("total", 0)
    pending_cnt = counts.get("pending", 0)
    reviewed_cnt = counts.get("reviewed", 0)
    approved_cnt = counts.get("approved", 0)
    eval_status = str(data.get("evaluation_status", "provisional")).upper()

    fig, ax = plt.subplots(figsize=(10.5, 4.8), dpi=200)
    ax.axis("off")
    ax.set_title(f"{heading}\n{_status_banner(data)}", fontsize=11.5, fontweight="bold", pad=12)
    ax.text(
        0.5,
        0.55,
        (
            f"Belum ada skor ROUGE yang dapat dihitung (0/{total_ref} artikel dievaluasi).\n"
            f"Status Evaluasi: {eval_status} | Total Referensi: {total_ref}\n"
            f"Pending: {pending_cnt} | Reviewed: {reviewed_cnt} | Approved: {approved_cnt}\n\n"
            "Skor ROUGE akan muncul otomatis setelah Human Reference Summary diisi."
        ),
        ha="center",
        va="center",
        fontsize=10.5,
        color="#374151",
        bbox=dict(boxstyle="round,pad=0.8", facecolor="#FEF3C7", edgecolor="#D97706", linewidth=1.2),
    )
    fig.tight_layout()
    fig.savefig(target_path, dpi=200)
    plt.close(fig)
    logger.info("Menyimpan status visualisasi ROUGE ke %s.", target_path)
    return target_path


def plot_rouge_per_article(
    rouge_path: str | Path = "data/output/rouge_evaluation.json",
    output_dir: str | Path = "reports/figures",
) -> Path:
    """Membuat grafik ROUGE-1, ROUGE-2, dan ROUGE-L (P, R, F1) untuk seluruh artikel."""
    data = load_rouge_evaluation(rouge_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    target_path = out_dir / "09_rouge_per_article_metrics.png"

    per_article = data.get("per_article_results", [])
    if not per_article:
        return _plot_pending_rouge_figure(
            data,
            target_path,
            "Skor ROUGE-1, ROUGE-2, dan ROUGE-L per Artikel DetikSport",
        )

    aids = [f"Art {art['article_id']}" for art in per_article]
    metrics = [("rouge1", "ROUGE-1 (Unigram)"), ("rouge2", "ROUGE-2 (Bigram)"), ("rougeL", "ROUGE-L (LCS)")]
    x = np.arange(len(per_article))
    width = 0.25

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.4), dpi=200, sharey=True)

    for ax, (metric_key, metric_title) in zip(axes, metrics):
        p_vals = [float(art["scores"][metric_key]["precision"]) for art in per_article]
        r_vals = [float(art["scores"][metric_key]["recall"]) for art in per_article]
        f_vals = [float(art["scores"][metric_key]["f1"]) for art in per_article]

        b1 = ax.bar(x - width, p_vals, width, label="Precision", color="#3B82F6")
        b2 = ax.bar(x, r_vals, width, label="Recall", color="#10B981")
        b3 = ax.bar(x + width, f_vals, width, label="F1-Score", color="#F59E0B")

        for bars in (b1, b2, b3):
            for rect in bars:
                h = rect.get_height()
                ax.text(rect.get_x() + rect.get_width() / 2, h + 0.012, f"{h:.2f}", ha="center", va="bottom", fontsize=7.2)

        ax.set_xticks(x)
        ax.set_xticklabels(aids, fontsize=8.5, rotation=12)
        ax.set_ylim(0, 0.72)
        ax.set_title(metric_title, fontsize=10.5, fontweight="bold")
        ax.grid(axis="y", linestyle="--", alpha=0.35)

    axes[0].set_ylabel("Skor ROUGE (0.0 – 1.0)", fontsize=9.5)
    axes[2].legend(loc="upper right", fontsize=8.5)

    banner = _status_banner(data)
    fig.suptitle(
        f"Perbandingan Skor ROUGE-1, ROUGE-2, dan ROUGE-L per Artikel\n[{banner}]",
        fontsize=12.5,
        fontweight="bold",
        y=0.98,
    )
    fig.tight_layout(rect=(0, 0.02, 1, 0.91))
    fig.savefig(target_path, dpi=200)
    plt.close(fig)
    logger.info("Menyimpan visualisasi ROUGE per artikel ke %s.", target_path)
    return target_path


def plot_rouge_macro_average(
    rouge_path: str | Path = "data/output/rouge_evaluation.json",
    output_dir: str | Path = "reports/figures",
) -> Path:
    """Membuat grafik Macro-Average ROUGE-1, ROUGE-2, dan ROUGE-L dengan label status."""
    data = load_rouge_evaluation(rouge_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    target_path = out_dir / "10_rouge_macro_average.png"

    macro = data.get("macro_average", {})
    if not macro:
        return _plot_pending_rouge_figure(
            data,
            target_path,
            "Macro-Average Evaluasi ROUGE DetikSport",
        )

    metric_keys = ["rouge1", "rouge2", "rougeL"]
    metric_labels = ["ROUGE-1\n(Unigram)", "ROUGE-2\n(Bigram)", "ROUGE-L\n(LCS)"]
    p_vals = [float(macro[m]["precision"]) for m in metric_keys]
    r_vals = [float(macro[m]["recall"]) for m in metric_keys]
    f_vals = [float(macro[m]["f1"]) for m in metric_keys]

    x = np.arange(len(metric_keys))
    width = 0.24

    fig, ax = plt.subplots(figsize=(9.5, 5.6), dpi=200)
    b1 = ax.bar(x - width, p_vals, width, label="Macro Precision", color="#2563EB")
    b2 = ax.bar(x, r_vals, width, label="Macro Recall", color="#059669")
    b3 = ax.bar(x + width, f_vals, width, label="Macro F1-Score", color="#D97706")

    for bars in (b1, b2, b3):
        for rect in bars:
            h = rect.get_height()
            ax.text(rect.get_x() + rect.get_width() / 2, h + 0.012, f"{h:.4f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(metric_labels, fontsize=10)
    ax.set_ylabel("Skor Macro-Average (0.0 – 1.0)", fontsize=10)
    ax.set_ylim(0, 0.60)
    ax.legend(loc="upper right", fontsize=9)
    ax.grid(axis="y", linestyle="--", alpha=0.35)

    banner = _status_banner(data)
    lib_info = data.get("library", {})
    ax.set_title(
        f"Macro-Average Evaluasi ROUGE ({data.get('article_count', 10)} Artikel DetikSport)\n"
        f"{banner}",
        fontsize=11.5,
        fontweight="bold",
        pad=12,
    )
    fig.text(
        0.5,
        0.02,
        f"Library: {lib_info.get('name', 'rouge-score')} v{lib_info.get('version', '?')} | "
        f"use_stemmer=False | Agregasi: summary-level macro-average",
        ha="center",
        fontsize=8.5,
        color="#4B5563",
    )

    fig.tight_layout(rect=(0, 0.05, 1, 0.98))
    fig.savefig(target_path, dpi=200)
    plt.close(fig)
    logger.info("Menyimpan visualisasi macro-average ROUGE ke %s.", target_path)
    return target_path


def generate_rouge_visualizations(
    rouge_path: str | Path = "data/output/rouge_evaluation.json",
    output_dir: str | Path = "reports/figures",
) -> list[Path]:
    return [
        plot_rouge_per_article(rouge_path=rouge_path, output_dir=output_dir),
        plot_rouge_macro_average(rouge_path=rouge_path, output_dir=output_dir),
    ]
