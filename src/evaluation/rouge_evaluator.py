"""Modul evaluasi otomatis ROUGE-1, ROUGE-2, dan ROUGE-L untuk ringkasan TextRank.

Menggunakan library `rouge-score` (implementasi standar Google Research mengikuti
Lin, 2004) dengan tokenisasi standar lowercase alfanumerik tanpa stemming maupun
penghapusan stopword agar makna kalimat tetap utuh.

Mode evaluasi ditentukan secara otomatis dari status anotasi referensi:
- `final` apabila seluruh artikel referensi berstatus `approved`.
- `provisional` apabila masih terdapat artikel berstatus `pending` atau `reviewed`
  (tanpa pernah mengubah status anotasi pada file referensi).
"""

import csv
from datetime import datetime
import importlib.metadata
import json
import logging
import math
from pathlib import Path
from typing import Any, Sequence

from rouge_score import rouge_scorer

from config import OUTPUT_DATA_DIR, REFERENCE_DATA_DIR

logger = logging.getLogger(__name__)

ROUGE_METRICS = ("rouge1", "rouge2", "rougeL")


def get_rouge_library_info() -> dict[str, str]:
    """Mengambil nama dan versi aktual library evaluasi ROUGE yang terpasang."""
    try:
        version = importlib.metadata.version("rouge-score")
    except importlib.metadata.PackageNotFoundError:
        version = "unknown"
    return {"name": "rouge-score", "version": version}


class RougeEvaluator:
    """Evaluator ROUGE-1, ROUGE-2, dan ROUGE-L untuk ringkasan ekstraktif TextRank."""

    def __init__(
        self,
        output_dir: str | Path = OUTPUT_DATA_DIR,
        reference_dir: str | Path = REFERENCE_DATA_DIR,
        use_stemmer: bool = False,
        metrics: Sequence[str] = ROUGE_METRICS,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.reference_dir = Path(reference_dir)
        self.use_stemmer = bool(use_stemmer)
        self.metrics = tuple(metrics)
        self._scorer = rouge_scorer.RougeScorer(
            list(self.metrics),
            use_stemmer=self.use_stemmer,
        )

    @staticmethod
    def load_system_summaries(summaries_path: str | Path) -> list[dict[str, Any]]:
        """Memuat hasil ringkasan otomatis TextRank dari berkas JSON."""
        path = Path(summaries_path)
        if not path.exists():
            raise FileNotFoundError(f"Berkas ringkasan sistem tidak ditemukan: {path}")
        payload = json.loads(path.read_text(encoding="utf-8"))
        summaries = payload.get("summaries") if isinstance(payload, dict) else payload
        if not isinstance(summaries, list):
            raise ValueError(f"Format JSON ringkasan sistem tidak valid: {path}")
        return summaries

    @staticmethod
    def load_reference_summaries(reference_path: str | Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """Memuat Human Reference Summary beserta metadata statusnya."""
        path = Path(reference_path)
        if not path.exists():
            raise FileNotFoundError(f"Berkas reference summary tidak ditemukan: {path}")
        payload = json.loads(path.read_text(encoding="utf-8"))
        references = payload.get("references") if isinstance(payload, dict) else payload
        if not isinstance(references, list):
            raise ValueError(f"Format JSON reference summary tidak valid: {path}")

        status_counts = {"pending": 0, "reviewed": 0, "approved": 0}
        for entry in references:
            status = str(entry.get("annotation_status") or "").strip()
            if status in status_counts:
                status_counts[status] += 1
            else:
                status_counts[status] = status_counts.get(status, 0) + 1

        meta = {
            "total_references": len(references),
            "status_counts": status_counts,
            "all_approved": len(references) > 0 and status_counts.get("approved", 0) == len(references),
        }
        return references, meta

    @staticmethod
    def determine_evaluation_status(
        references: Sequence[dict[str, Any]],
        allow_provisional: bool = True,
    ) -> str:
        """Menentukan status evaluasi ('final' jika semua approved, else 'provisional')."""
        if not references:
            raise ValueError("Daftar reference summary kosong.")

        non_approved = [
            str(entry.get("article_id"))
            for entry in references
            if str(entry.get("annotation_status") or "").strip() != "approved"
        ]
        if not non_approved:
            return "final"

        if not allow_provisional:
            raise ValueError(
                f"Evaluasi final ditolak karena masih ada artikel belum 'approved': {non_approved}"
            )
        return "provisional"

    @staticmethod
    def pair_articles(
        system_summaries: Sequence[dict[str, Any]],
        reference_summaries: Sequence[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Memasangkan prediksi sistem dan reference summary secara ketat berdasarkan article_id."""
        pred_by_id: dict[str, dict[str, Any]] = {}
        for item in system_summaries:
            aid = str(item.get("article_id") or "").strip()
            if not aid:
                raise ValueError("Ditemukan ringkasan sistem tanpa article_id.")
            if aid in pred_by_id:
                raise ValueError(f"Duplikasi article_id pada ringkasan sistem: {aid}")
            pred_by_id[aid] = item

        ref_by_id: dict[str, dict[str, Any]] = {}
        for item in reference_summaries:
            aid = str(item.get("article_id") or "").strip()
            if not aid:
                raise ValueError("Ditemukan reference summary tanpa article_id.")
            if aid in ref_by_id:
                raise ValueError(f"Duplikasi article_id pada reference summary: {aid}")
            ref_by_id[aid] = item

        missing_predictions = sorted(set(ref_by_id) - set(pred_by_id))
        if missing_predictions:
            raise ValueError(f"Artikel tanpa ringkasan prediksi sistem: {missing_predictions}")

        missing_references = sorted(set(pred_by_id) - set(ref_by_id))
        if missing_references:
            raise ValueError(f"Artikel tanpa human reference summary: {missing_references}")

        paired: list[dict[str, Any]] = []
        for item in reference_summaries:
            aid = str(item["article_id"]).strip()
            pred = pred_by_id[aid]
            ref = ref_by_id[aid]
            paired.append(
                {
                    "article_id": aid,
                    "title": pred.get("title") or ref.get("title") or "",
                    "source_url": pred.get("source_url") or ref.get("source_url") or "",
                    "prediction_text": str(pred.get("summary_text") or ""),
                    "reference_text": str(ref.get("reference_summary") or ""),
                    "annotation_status": str(ref.get("annotation_status") or ""),
                    "system_sentence_count": int(pred.get("summary_sentence_count", 0)),
                    "reference_sentence_count": int(ref.get("reference_sentence_count", 0)),
                }
            )
        return paired

    def score_pair(self, reference_text: str | None, prediction_text: str | None) -> dict[str, dict[str, float]]:
        """Menghitung ROUGE-1, ROUGE-2, dan ROUGE-L (precision, recall, f1) untuk satu pasangan."""
        ref = reference_text.strip() if isinstance(reference_text, str) else ""
        pred = prediction_text.strip() if isinstance(prediction_text, str) else ""

        if not ref or not pred:
            return {
                metric: {"precision": 0.0, "recall": 0.0, "f1": 0.0}
                for metric in self.metrics
            }

        raw_scores = self._scorer.score(ref, pred)
        formatted: dict[str, dict[str, float]] = {}
        for metric in self.metrics:
            score_obj = raw_scores[metric]
            p = float(score_obj.precision)
            r = float(score_obj.recall)
            f = float(score_obj.fmeasure)
            for name, val in (("precision", p), ("recall", r), ("f1", f)):
                if not math.isfinite(val) or val < 0.0 or val > 1.0:
                    raise ValueError(f"Skor {metric}.{name} di luar rentang [0, 1]: {val}")
            formatted[metric] = {"precision": p, "recall": r, "f1": f}
        return formatted

    def evaluate(
        self,
        system_summaries: Sequence[dict[str, Any]],
        reference_summaries: Sequence[dict[str, Any]],
        allow_provisional: bool = True,
        skip_empty_references: bool = False,
    ) -> dict[str, Any]:
        """Menjalankan evaluasi ROUGE penuh per artikel serta macro-average seluruh artikel."""
        eval_status = self.determine_evaluation_status(
            reference_summaries,
            allow_provisional=allow_provisional,
        )
        paired_items = self.pair_articles(system_summaries, reference_summaries)

        per_article: list[dict[str, Any]] = []
        unannotated_articles: list[dict[str, Any]] = []
        for pair in paired_items:
            if not pair["prediction_text"].strip():
                raise ValueError(f"Teks summary_text sistem kosong untuk article_id={pair['article_id']}.")
            if not pair["reference_text"].strip():
                if skip_empty_references:
                    unannotated_articles.append(
                        {
                            "article_id": pair["article_id"],
                            "title": pair["title"],
                            "source_url": pair["source_url"],
                            "annotation_status": pair["annotation_status"] or "pending",
                            "system_sentence_count": pair["system_sentence_count"],
                            "reference_sentence_count": pair["reference_sentence_count"],
                            "note": "Menunggu pengisian Human Reference Summary oleh anotator.",
                        }
                    )
                    continue
                raise ValueError(f"Teks reference_summary kosong untuk article_id={pair['article_id']}.")

            scores = self.score_pair(pair["reference_text"], pair["prediction_text"])
            per_article.append(
                {
                    "article_id": pair["article_id"],
                    "title": pair["title"],
                    "source_url": pair["source_url"],
                    "annotation_status": pair["annotation_status"],
                    "system_sentence_count": pair["system_sentence_count"],
                    "reference_sentence_count": pair["reference_sentence_count"],
                    "scores": scores,
                }
            )

        n = len(per_article)
        macro_average: dict[str, dict[str, float]] = {}
        for metric in self.metrics:
            macro_average[metric] = {
                stat: (sum(art["scores"][metric][stat] for art in per_article) / n) if n else 0.0
                for stat in ("precision", "recall", "f1")
            }

        status_counts = {"pending": 0, "reviewed": 0, "approved": 0}
        for ref in reference_summaries:
            st = str(ref.get("annotation_status") or "").strip()
            status_counts[st] = status_counts.get(st, 0) + 1

        return {
            "evaluated_at": datetime.now().isoformat(),
            "library": get_rouge_library_info(),
            "evaluation_config": {
                "metrics": list(self.metrics),
                "aggregation_level": "summary-level (keseluruhan teks ringkasan per artikel, macro-averaged lintas artikel)",
                "use_stemmer": self.use_stemmer,
                "stopword_removal": False,
                "tokenization": "rouge_score default lowercase alphanumeric regex ([^a-z0-9]+)",
            },
            "evaluation_status": eval_status,
            "is_final": eval_status == "final",
            "article_count": n,
            "reference_status_summary": {
                "total": len(reference_summaries),
                "status_counts": status_counts,
                "all_approved": eval_status == "final",
            },
            "per_article_results": per_article,
            "unannotated_articles": unannotated_articles,
            "macro_average": macro_average,
        }

    def save_evaluation_outputs(
        self,
        evaluation_result: dict[str, Any],
        json_path: str | Path | None = None,
        per_article_csv_path: str | Path | None = None,
        summary_csv_path: str | Path | None = None,
    ) -> dict[str, str]:
        """Menyimpan hasil evaluasi ROUGE ke JSON dan dua berkas CSV (per artikel & ringkasan)."""
        json_target = Path(json_path) if json_path else self.output_dir / "rouge_evaluation.json"
        article_csv_target = (
            Path(per_article_csv_path)
            if per_article_csv_path
            else self.output_dir / "rouge_evaluation_per_article.csv"
        )
        summary_csv_target = (
            Path(summary_csv_path)
            if summary_csv_path
            else self.output_dir / "rouge_evaluation_summary.csv"
        )

        for target in (json_target, article_csv_target, summary_csv_target):
            target.parent.mkdir(parents=True, exist_ok=True)

        json_target.write_text(
            json.dumps(evaluation_result, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )

        with article_csv_target.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(
                [
                    "article_id",
                    "title",
                    "annotation_status",
                    "evaluation_status",
                    "rouge1_precision",
                    "rouge1_recall",
                    "rouge1_f1",
                    "rouge2_precision",
                    "rouge2_recall",
                    "rouge2_f1",
                    "rougeL_precision",
                    "rougeL_recall",
                    "rougeL_f1",
                ]
            )
            for art in evaluation_result.get("per_article_results", []):
                sc = art["scores"]
                writer.writerow(
                    [
                        art["article_id"],
                        art["title"],
                        art["annotation_status"],
                        evaluation_result["evaluation_status"],
                        sc["rouge1"]["precision"],
                        sc["rouge1"]["recall"],
                        sc["rouge1"]["f1"],
                        sc["rouge2"]["precision"],
                        sc["rouge2"]["recall"],
                        sc["rouge2"]["f1"],
                        sc["rougeL"]["precision"],
                        sc["rougeL"]["recall"],
                        sc["rougeL"]["f1"],
                    ]
                )

        with summary_csv_target.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(
                [
                    "metric",
                    "precision",
                    "recall",
                    "f1",
                    "evaluation_status",
                    "article_count",
                ]
            )
            macro = evaluation_result.get("macro_average", {})
            for metric in self.metrics:
                vals = macro[metric]
                writer.writerow(
                    [
                        metric,
                        vals["precision"],
                        vals["recall"],
                        vals["f1"],
                        evaluation_result["evaluation_status"],
                        evaluation_result["article_count"],
                    ]
                )

        return {
            "json_file": str(json_target),
            "per_article_csv_file": str(article_csv_target),
            "summary_csv_file": str(summary_csv_target),
        }

    def evaluate_from_files(
        self,
        summaries_path: str | Path | None = None,
        reference_path: str | Path | None = None,
        allow_provisional: bool = True,
        save_outputs: bool = True,
        skip_empty_references: bool = False,
    ) -> dict[str, Any]:
        """Memuat berkas summaries.json dan reference_summaries_template.json lalu mengevaluasinya."""
        sum_file = Path(summaries_path) if summaries_path else self.output_dir / "summaries.json"
        ref_file = (
            Path(reference_path)
            if reference_path
            else self.reference_dir / "reference_summaries_template.json"
        )

        system_summaries = self.load_system_summaries(sum_file)
        reference_summaries, _ = self.load_reference_summaries(ref_file)
        result = self.evaluate(
            system_summaries=system_summaries,
            reference_summaries=reference_summaries,
            allow_provisional=allow_provisional,
            skip_empty_references=skip_empty_references,
        )
        if save_outputs:
            files = self.save_evaluation_outputs(result)
            result["output_files"] = files
        return result
