"""Modul ekstraksi kalimat penting dan penyusunan ringkasan ekstraktif.

Memilih kalimat dengan skor PageRank tertinggi sesuai SUMMARY_RATIO dan
MIN_SUMMARY_SENTENCES, mengembalikannya ke urutan kemunculan asli dalam artikel
(sentence_index ascending), lalu menggabungkannya tanpa mengubah teks sumber.
"""

from datetime import datetime
import json
import logging
import math
from pathlib import Path
from typing import Any, Sequence

from config import (
    MIN_SUMMARY_SENTENCES,
    OUTPUT_DATA_DIR,
    PROCESSED_DATA_DIR,
    SUMMARY_RATIO,
)

logger = logging.getLogger(__name__)


class SentenceExtractor:
    """Ekstraktor kalimat ringkasan berbasis skor PageRank / TextRank."""

    def __init__(
        self,
        summary_ratio: float = SUMMARY_RATIO,
        min_sentences: int = MIN_SUMMARY_SENTENCES,
        processed_dir: str | Path = PROCESSED_DATA_DIR,
        output_dir: str | Path = OUTPUT_DATA_DIR,
    ) -> None:
        if not (0.0 < float(summary_ratio) <= 1.0):
            raise ValueError(f"summary_ratio harus berada di rentang (0, 1], ditemukan: {summary_ratio}")
        if int(min_sentences) < 1:
            raise ValueError(f"min_sentences harus >= 1, ditemukan: {min_sentences}")

        self.summary_ratio = float(summary_ratio)
        self.min_sentences = int(min_sentences)
        self.processed_dir = Path(processed_dir)
        self.output_dir = Path(output_dir)

    def calculate_summary_sentence_count(
        self,
        total_sentences: int,
        summary_ratio: float | None = None,
        min_sentences: int | None = None,
    ) -> int:
        """Menghitung jumlah kalimat ringkasan menggunakan ceil(total * ratio) dengan batas min/max."""
        total = int(total_sentences)
        if total <= 0:
            return 0

        ratio = self.summary_ratio if summary_ratio is None else float(summary_ratio)
        minimum = self.min_sentences if min_sentences is None else int(min_sentences)
        if not (0.0 < ratio <= 1.0):
            raise ValueError(f"summary_ratio tidak valid: {ratio}")
        if minimum < 1:
            raise ValueError(f"min_sentences tidak valid: {minimum}")

        ratio_count = math.ceil(total * ratio)
        target = max(ratio_count, minimum)
        return min(target, total)

    @staticmethod
    def select_top_sentences(
        ranked_sentences: Sequence[dict[str, Any]],
        count: int,
    ) -> list[dict[str, Any]]:
        """Memilih `count` kalimat dengan skor PageRank tertinggi secara deterministik tanpa duplikasi."""
        if count <= 0 or not ranked_sentences:
            return []

        ordered_by_score = sorted(
            ranked_sentences,
            key=lambda s: (-float(s["pagerank_score"]), int(s["sentence_index"])),
        )

        selected: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        seen_indices: set[int] = set()

        for sent in ordered_by_score:
            orig_text = str(sent.get("original_sentence") or "").strip()
            if not orig_text:
                continue

            sid = str(sent.get("sentence_id") or "").strip()
            sidx = int(sent["sentence_index"])
            if (sid and sid in seen_ids) or (sidx in seen_indices):
                continue

            if sid:
                seen_ids.add(sid)
            seen_indices.add(sidx)

            selected.append(
                {
                    "article_id": sent.get("article_id"),
                    "sentence_id": sid,
                    "sentence_index": sidx,
                    "original_sentence": str(sent["original_sentence"]),
                    "pagerank_score": float(sent["pagerank_score"]),
                    "rank": int(sent["rank"]),
                }
            )
            if len(selected) >= count:
                break

        return selected

    @staticmethod
    def restore_original_order(
        selected_sentences: Sequence[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Mengembalikan kalimat terpilih ke urutan kemunculan asli (sentence_index ascending)."""
        return sorted(
            [dict(item) for item in selected_sentences],
            key=lambda s: int(s["sentence_index"]),
        )

    @staticmethod
    def build_summary_text(ordered_sentences: Sequence[dict[str, Any]]) -> str:
        """Menggabungkan kalimat terurut menjadi satu teks ringkasan dengan pemisah spasi."""
        return " ".join(str(item["original_sentence"]) for item in ordered_sentences)

    def validate_summary(
        self,
        source_article: dict[str, Any],
        summary_result: dict[str, Any],
    ) -> dict[str, Any]:
        """Memvalidasi 12 syarat kualitas ekstraktif dan integritas ringkasan."""
        source_aid = str(source_article.get("article_id"))
        if str(summary_result.get("article_id")) != source_aid:
            raise ValueError("article_id ringkasan tidak cocok dengan artikel sumber.")

        source_sentences = list(source_article.get("ranked_sentences") or [])
        source_by_id = {str(s["sentence_id"]): s for s in source_sentences}

        selected = list(summary_result.get("selected_sentences") or [])
        expected_count = self.calculate_summary_sentence_count(len(source_sentences))
        if len(selected) != expected_count or int(summary_result.get("summary_sentence_count", -1)) != expected_count:
            raise ValueError(
                f"Jumlah kalimat ringkasan ({len(selected)}) != target ({expected_count})."
            )

        seen_ids: set[str] = set()
        prev_index = -1
        for item in selected:
            sid = str(item.get("sentence_id") or "").strip()
            if not sid or sid not in source_by_id:
                raise ValueError(f"sentence_id tidak valid atau bukan milik sumber: {sid!r}")
            if sid in seen_ids:
                raise ValueError(f"Kalimat duplikat terdeteksi pada ringkasan: {sid}")
            seen_ids.add(sid)

            src = source_by_id[sid]
            if str(item.get("article_id")) != source_aid or str(src.get("article_id")) != source_aid:
                raise ValueError(f"Kalimat {sid} berasal dari artikel berbeda.")

            orig = str(item.get("original_sentence") or "")
            if not orig.strip():
                raise ValueError(f"Kalimat kosong ditemukan pada {sid}.")
            if orig != str(src["original_sentence"]):
                raise ValueError(f"Teks kalimat {sid} berbeda dari artikel sumber.")

            score = float(item["pagerank_score"])
            if not math.isfinite(score) or score != float(src["pagerank_score"]):
                raise ValueError(f"Skor PageRank {sid} tidak sesuai dengan sumber.")

            sidx = int(item["sentence_index"])
            if sidx != int(src["sentence_index"]):
                raise ValueError(f"sentence_index {sid} tidak sesuai dengan sumber.")
            if sidx <= prev_index:
                raise ValueError("Urutan kalimat ringkasan tidak mengikuti posisi asli artikel secara ascending.")
            prev_index = sidx

        expected_text = self.build_summary_text(selected)
        if str(summary_result.get("summary_text") or "") != expected_text:
            raise ValueError("summary_text tidak sama persis dengan penggabungan selected_sentences.")

        return {
            "all_from_source": True,
            "valid_sentence_ids": True,
            "no_duplicates": True,
            "no_empty_sentences": True,
            "original_order_preserved": True,
            "scores_match_source": True,
            "count_matches_ratio": True,
            "no_cross_article_leak": True,
            "summary_text_exact_join": True,
        }

    def summarize_article(self, article_pagerank: dict[str, Any]) -> dict[str, Any]:
        """Menyusun ringkasan ekstraktif untuk satu artikel dari hasil PageRank."""
        ranked_sentences = list(article_pagerank.get("ranked_sentences") or [])
        total_sentences = len(ranked_sentences)
        target_count = self.calculate_summary_sentence_count(total_sentences)

        top_selected = self.select_top_sentences(ranked_sentences, target_count)
        ordered_selected = self.restore_original_order(top_selected)
        summary_text = self.build_summary_text(ordered_selected)

        actual_ratio = (target_count / total_sentences) if total_sentences > 0 else 0.0
        result = {
            "article_id": article_pagerank.get("article_id"),
            "title": article_pagerank.get("title"),
            "source_url": article_pagerank.get("url"),
            "total_sentences": total_sentences,
            "summary_sentence_count": len(ordered_selected),
            "configured_summary_ratio": self.summary_ratio,
            "min_summary_sentences": self.min_sentences,
            "summary_ratio": actual_ratio,
            "selected_sentence_indices": [int(s["sentence_index"]) for s in ordered_selected],
            "summary_text": summary_text,
            "selected_sentences": ordered_selected,
        }
        result["validation"] = self.validate_summary(article_pagerank, result)
        return result

    def summarize_all_articles(
        self,
        pagerank_articles: Sequence[dict[str, Any]],
    ) -> dict[str, Any]:
        """Menyusun ringkasan untuk seluruh artikel dan memvalidasi kelengkapannya."""
        summaries: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        source_ids: list[str] = []

        for article in pagerank_articles:
            aid = str(article.get("article_id"))
            if aid in seen_ids:
                continue
            seen_ids.add(aid)
            source_ids.append(aid)
            summaries.append(self.summarize_article(article))

        if [str(s["article_id"]) for s in summaries] != source_ids:
            raise AssertionError("Daftar artikel ringkasan tidak cocok dengan artikel sumber.")

        total_src_sentences = sum(s["total_sentences"] for s in summaries)
        total_sum_sentences = sum(s["summary_sentence_count"] for s in summaries)
        overall_stats = {
            "articles_summarized": len(summaries),
            "total_source_sentences": total_src_sentences,
            "total_summary_sentences": total_sum_sentences,
            "overall_summary_ratio": (
                total_sum_sentences / total_src_sentences if total_src_sentences else 0.0
            ),
            "all_articles_validated": all(
                all(s["validation"].values()) for s in summaries
            ),
        }

        return {
            "generated_at": datetime.now().isoformat(),
            "summarization_config": {
                "method": "Extractive TextRank Summarization",
                "summary_ratio": self.summary_ratio,
                "min_summary_sentences": self.min_sentences,
                "rounding": "ceil",
                "selection_order": "pagerank_score DESC, sentence_index ASC",
                "output_order": "sentence_index ASC",
            },
            "statistics": overall_stats,
            "summaries": summaries,
        }

    def save_summaries(
        self,
        summaries_payload: dict[str, Any],
        output_path: str | Path | None = None,
    ) -> Path:
        """Menyimpan seluruh ringkasan ekstraktif ke berkas JSON."""
        target_path = (
            Path(output_path)
            if output_path
            else self.output_dir / "summaries.json"
        )
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(
            json.dumps(summaries_payload, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        logger.info(
            "Menyimpan %s ringkasan artikel ke %s.",
            summaries_payload.get("statistics", {}).get("articles_summarized", 0),
            target_path,
        )
        return target_path

    def extract_from_pagerank_file(
        self,
        input_path: str | Path | None = None,
        output_path: str | Path | None = None,
    ) -> dict[str, Any]:
        """Membaca data/processed/pagerank_scores.json dan menyimpan data/output/summaries.json."""
        source_path = (
            Path(input_path)
            if input_path
            else self.processed_dir / "pagerank_scores.json"
        )
        if not source_path.exists():
            raise FileNotFoundError(f"Berkas skor PageRank tidak ditemukan: {source_path}")

        payload = json.loads(source_path.read_text(encoding="utf-8"))
        articles = payload.get("articles") if isinstance(payload, dict) else payload
        if not isinstance(articles, list):
            raise ValueError(f"Format JSON pagerank_scores tidak valid: {source_path}")

        result = self.summarize_all_articles(articles)
        saved_path = self.save_summaries(result, output_path=output_path)
        result["output_file"] = str(saved_path)
        return result

    @staticmethod
    def save_article_summary_to_database(
        repository: Any,
        run_id: int,
        db_article_id: int,
        sentence_id_map: dict[int, int],
        article_summary: dict[str, Any],
    ) -> int:
        """Menyimpan hasil ringkasan satu artikel ke tabel summaries melalui repository."""
        selected_db_ids = []
        for sent in article_summary.get("selected_sentences", []):
            sidx = int(sent["sentence_index"])
            if sidx not in sentence_id_map:
                raise KeyError(f"sentence_index {sidx} tidak ditemukan di sentence_id_map.")
            selected_db_ids.append(int(sentence_id_map[sidx]))

        return repository.insert_summary(
            run_id=run_id,
            article_id=db_article_id,
            summary_text=article_summary["summary_text"],
            selected_sentence_ids=selected_db_ids,
            original_sentence_count=int(article_summary["total_sentences"]),
            summary_sentence_count=int(article_summary["summary_sentence_count"]),
            compression_ratio=float(article_summary["summary_ratio"]),
        )
