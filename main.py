"""Entry point integrasi pipeline TextRank Summarization untuk dataset DetikSport Tahap 2.

Menjalankan alur yang sudah tersedia di `PipelineService` per artikel secara terpisah:
preprocessing, sentence segmentation, TF-IDF, cosine similarity, graph filtering,
PageRank/TextRank, ringkasan ekstraktif, template referensi, dan evaluasi ROUGE.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
from urllib.parse import urlparse

import pandas as pd

from config import (
    DAMPING_FACTOR,
    EXTRACTED_DATA_DIR,
    MAX_ITERATIONS,
    MIN_SUMMARY_SENTENCES,
    OUTPUT_DATA_DIR,
    PROCESSED_DATA_DIR,
    REFERENCE_DATA_DIR,
    SIMILARITY_THRESHOLD,
    SUMMARY_RATIO,
    TOLERANCE,
)
from services.pipeline_service import PipelineService

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_RELATIVE_DATASET_PATH = Path("data") / "source" / "detiksport_10_artikel.csv"
DEFAULT_DATASET_PATH = (
    Path(os.environ["DETIKSPORT_DATASET"])
    if os.environ.get("DETIKSPORT_DATASET")
    else PROJECT_ROOT / DEFAULT_RELATIVE_DATASET_PATH
)
REQUIRED_DATASET_COLUMNS = ("id", "judul", "url", "tanggal", "kategori", "isi_berita")
MAX_ARTICLES = 10
ARTIFACT_RELATIVE_PATHS = (
    f"{EXTRACTED_DATA_DIR}/extracted_articles.json",
    f"{PROCESSED_DATA_DIR}/processed_articles.json",
    f"{PROCESSED_DATA_DIR}/article_sentences.json",
    f"{PROCESSED_DATA_DIR}/sentence_vectors.json",
    f"{PROCESSED_DATA_DIR}/similarity_scores.json",
    f"{PROCESSED_DATA_DIR}/graph_data.json",
    f"{PROCESSED_DATA_DIR}/graph_statistics.json",
    f"{PROCESSED_DATA_DIR}/pagerank_scores.json",
    f"{OUTPUT_DATA_DIR}/summaries.json",
    f"{OUTPUT_DATA_DIR}/rouge_evaluation.json",
    f"{OUTPUT_DATA_DIR}/rouge_evaluation_per_article.csv",
    f"{OUTPUT_DATA_DIR}/rouge_evaluation_summary.csv",
    f"{OUTPUT_DATA_DIR}/crawl_activity_log.json",
    f"{REFERENCE_DATA_DIR}/reference_summaries_template.json",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def load_detikspor_dataset(dataset_path: Path) -> list[dict[str, str]]:
    if not dataset_path.is_file():
        raise FileNotFoundError(f"Dataset tidak ditemukan: {dataset_path}")

    frame = pd.read_csv(dataset_path, dtype=str)
    missing_columns = [col for col in REQUIRED_DATASET_COLUMNS if col not in frame.columns]
    if missing_columns:
        raise ValueError(f"Kolom dataset tidak lengkap: {missing_columns}")
    if frame.empty:
        raise ValueError("Dataset kosong.")
    if len(frame) > MAX_ARTICLES:
        raise ValueError(
            f"Dataset berisi {len(frame)} artikel; melebihi batas maksimal {MAX_ARTICLES} artikel."
        )
    if frame[list(REQUIRED_DATASET_COLUMNS)].isna().any().any():
        raise ValueError("Dataset memiliki nilai kosong (NaN) pada kolom yang wajib diisi.")

    extracted_at = datetime.now().isoformat(timespec="seconds")
    articles: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    seen_urls: set[str] = set()

    for row in frame.to_dict(orient="records"):
        article_id = str(row["id"]).strip()
        title = str(row["judul"]).strip()
        url = str(row["url"]).strip()
        category = str(row["kategori"]).strip()
        published_date = str(row["tanggal"]).strip()
        content = str(row["isi_berita"])

        if not all((article_id, title, url, category, published_date, content.strip())):
            raise ValueError(f"Artikel id={article_id!r} memiliki kolom wajib yang kosong.")
        if article_id in seen_ids:
            raise ValueError(f"id artikel duplikat: {article_id}")
        if url in seen_urls:
            raise ValueError(f"url artikel duplikat: {url}")

        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme not in {"http", "https"} or not (host == "sport.detik.com" or host.endswith(".sport.detik.com")):
            raise ValueError(f"URL artikel id={article_id} bukan berasal dari DetikSport: {url}")

        seen_ids.add(article_id)
        seen_urls.add(url)
        articles.append(
            {
                "article_id": article_id,
                "title": title,
                "url": url,
                "category": category,
                "published_date": published_date,
                "content": content,
                "status": "extracted",
                "extracted_at": extracted_at,
            }
        )

    return articles


def archive_existing_data(base_dir: Path) -> Path | None:
    artifact_paths = [base_dir / rel for rel in ARTIFACT_RELATIVE_PATHS]
    if not any(path.exists() for path in artifact_paths):
        return None

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = base_dir / "backup" / f"liputan6_sebelum_detiksport_{stamp}"
    data_dir = base_dir / "data"
    if data_dir.exists():
        shutil.copytree(data_dir, backup_dir / "data")
    else:
        backup_dir.mkdir(parents=True, exist_ok=False)
    return backup_dir


def clear_artifacts(base_dir: Path) -> None:
    for rel in ARTIFACT_RELATIVE_PATHS:
        path = base_dir / rel
        if path.exists():
            path.unlink()
    for tmp_path in (base_dir / "data").rglob(".*.tmp"):
        if tmp_path.is_file():
            tmp_path.unlink()


def write_extracted_articles(base_dir: Path, articles: list[dict[str, str]]) -> Path:
    target = base_dir / EXTRACTED_DATA_DIR / "extracted_articles.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(f".{target.name}.tmp")
    tmp_path.write_text(
        json.dumps(articles, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )
    os.replace(tmp_path, target)
    return target


def run_pipeline_integration(base_dir: Path, dataset_path: Path, reset: bool = False) -> dict:
    dataset_path = dataset_path.resolve()
    source_hash_before = sha256_file(dataset_path)
    articles = load_detikspor_dataset(dataset_path)
    print(f"Dataset: {dataset_path}")
    print(f"Artikel tervalidasi: {len(articles)} | SHA-256: {source_hash_before}")

    backup_dir = None
    if reset:
        backup_dir = archive_existing_data(base_dir)
        if backup_dir is not None:
            print(f"Artefak lama diarsipkan ke: {backup_dir}")
        clear_artifacts(base_dir)
        print("Artefak tahap pipeline lama dibersihkan dari folder data.")

    extracted_path = write_extracted_articles(base_dir, articles)
    print(f"extracted_articles.json ditulis: {extracted_path}")

    service = PipelineService(base_dir=base_dir)
    started_all = time.perf_counter()
    results: list[dict] = []
    failed = 0

    for index, article in enumerate(articles, start=1):
        article_id = article["article_id"]
        started = time.perf_counter()
        try:
            result = service.run_article_pipeline(extracted_article=dict(article))
            elapsed = time.perf_counter() - started
            completed = bool(result.get("pipeline_completed"))
            summary = result.get("summary") or {}
            entry = {
                "article_id": article_id,
                "title": article["title"],
                "pipeline_completed": completed,
                "elapsed_seconds": round(elapsed, 3),
                "summary_sentence_count": summary.get("summary_sentence_count"),
                "total_sentences": summary.get("total_sentences"),
                "rouge_status": result.get("rouge_status"),
                "failed_stage": result.get("failed_stage"),
                "message": result.get("message"),
            }
            if not completed:
                failed += 1
        except Exception as exc:  # pragma: no cover - jalur kegagalan tak terduga
            elapsed = time.perf_counter() - started
            completed = False
            failed += 1
            entry = {
                "article_id": article_id,
                "title": article["title"],
                "pipeline_completed": False,
                "elapsed_seconds": round(elapsed, 3),
                "failed_stage": "exception",
                "message": f"{type(exc).__name__}: {exc}",
            }
        results.append(entry)
        print(
            f"[{index}/{len(articles)}] id={article_id} | "
            f"completed={completed} | {entry['elapsed_seconds']:.2f}s | "
            f"{entry.get('summary_sentence_count')}/{entry.get('total_sentences')} kalimat"
        )

    total_elapsed = time.perf_counter() - started_all
    source_hash_after = sha256_file(dataset_path)
    if source_hash_after != source_hash_before:
        raise RuntimeError("Hash dataset sumber berubah selama proses; integritas dataset terganggu.")

    summary_payload = {
        "stage": "Tahap 3 - Integrasi Pipeline TextRank pada Dataset DetikSport",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "dataset": {
            "path": str(dataset_path),
            "sha256": source_hash_before,
            "article_count": len(articles),
            "unchanged": source_hash_before == source_hash_after,
        },
        "configuration": {
            "similarity_threshold": SIMILARITY_THRESHOLD,
            "damping_factor": DAMPING_FACTOR,
            "max_iterations": MAX_ITERATIONS,
            "tolerance": TOLERANCE,
            "summary_ratio": SUMMARY_RATIO,
            "min_summary_sentences": MIN_SUMMARY_SENTENCES,
        },
        "data_migration": {
            "reset_requested": reset,
            "backup_dir": str(backup_dir) if backup_dir else None,
        },
        "totals": {
            "articles_submitted": len(articles),
            "articles_completed": len(articles) - failed,
            "articles_failed": failed,
            "elapsed_seconds": round(total_elapsed, 2),
        },
        "artifacts": [
            rel
            for rel in ARTIFACT_RELATIVE_PATHS
            if (base_dir / rel).exists()
        ],
        "articles": results,
    }
    report_path = base_dir / "reports" / "tahap3_detiksport_integration.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(summary_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Ringkasan integrasi ditulis: {report_path}")
    print(
        f"Selesai: {len(articles) - failed}/{len(articles)} artikel | "
        f"gagal={failed} | total={total_elapsed:.2f}s"
    )
    if failed:
        raise RuntimeError(f"{failed} artikel gagal diproses pada pipeline.")
    return summary_payload


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Integrasi dataset DetikSport Tahap 2 ke pipeline TextRank proyek."
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET_PATH,
        help="Path CSV dataset DetikSport hasil Tahap 2.",
    )
    parser.add_argument(
        "--base-dir",
        type=Path,
        default=PROJECT_ROOT,
        help="Direktori proyek tujuan (default: direktori main.py).",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Arsipkan artefak sumber lama ke folder backup lalu bersihkan artefak pipeline sebelum integrasi.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        run_pipeline_integration(
            base_dir=args.base_dir.resolve(),
            dataset_path=args.dataset,
            reset=args.reset,
        )
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
