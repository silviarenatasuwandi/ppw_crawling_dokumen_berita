"""Pengujian Tahap D — Evaluasi Hasil TextRank dan ROUGE DetikSport."""

import json
import math
from pathlib import Path
import tempfile
import unittest

from config import DAMPING_FACTOR, MIN_SUMMARY_SENTENCES, SIMILARITY_THRESHOLD, SUMMARY_RATIO
from services.pipeline_service import PipelineService
from src.evaluation.rouge_evaluator import RougeEvaluator

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestEvaluationTahapD(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summaries = json.loads((PROJECT_ROOT / "data" / "output" / "summaries.json").read_text(encoding="utf-8"))
        cls.pagerank = json.loads((PROJECT_ROOT / "data" / "processed" / "pagerank_scores.json").read_text(encoding="utf-8"))
        cls.sentences = json.loads((PROJECT_ROOT / "data" / "processed" / "article_sentences.json").read_text(encoding="utf-8"))
        cls.graph_stats = json.loads((PROJECT_ROOT / "data" / "processed" / "graph_statistics.json").read_text(encoding="utf-8"))
        cls.references = json.loads(
            (PROJECT_ROOT / "data" / "reference" / "reference_summaries_template.json").read_text(encoding="utf-8")
        )
        cls.rouge = json.loads((PROJECT_ROOT / "data" / "output" / "rouge_evaluation.json").read_text(encoding="utf-8"))

    def test_summary_sentences_match_original_and_preserve_order(self) -> None:
        sent_map = {
            str(art["article_id"]): {s["sentence_index"]: s for s in art["sentences"]}
            for art in self.sentences["articles"]
        }
        self.assertEqual(len(self.summaries["summaries"]), 10)
        for row in self.summaries["summaries"]:
            aid = str(row["article_id"])
            orig_by_idx = sent_map[aid]
            sel = row["selected_sentences"]
            indices = [s["sentence_index"] for s in sel]
            self.assertEqual(indices, sorted(indices), f"Urutan kalimat tidak terjaga pada artikel {aid}")
            for s in sel:
                idx = s["sentence_index"]
                self.assertIn(idx, orig_by_idx)
                self.assertEqual(s["original_sentence"], orig_by_idx[idx]["original_sentence"])
                self.assertEqual(s["sentence_id"], orig_by_idx[idx]["sentence_id"])

    def test_pagerank_scores_valid_and_parameters_preserved(self) -> None:
        self.assertAlmostEqual(self.graph_stats["similarity_threshold"], SIMILARITY_THRESHOLD)
        self.assertAlmostEqual(self.pagerank["pagerank_config"]["damping_factor"], DAMPING_FACTOR)
        total_scored = 0
        for art in self.pagerank["articles"]:
            scores = [float(s["pagerank_score"]) for s in art["ranked_sentences"]]
            total_scored += len(scores)
            self.assertTrue(all(math.isfinite(v) and v >= 0.0 for v in scores))
            self.assertAlmostEqual(sum(scores), 1.0, places=4)
        self.assertEqual(total_scored, 261)

    def test_summary_sentence_count_formula(self) -> None:
        total_summary = 0
        for row in self.summaries["summaries"]:
            n_total = int(row["total_sentences"])
            expected = min(n_total, max(MIN_SUMMARY_SENTENCES, math.ceil(n_total * SUMMARY_RATIO)))
            self.assertEqual(row["summary_sentence_count"], expected)
            total_summary += expected
        self.assertEqual(total_summary, 55)

    def test_human_references_pending_and_final_rouge_blocked(self) -> None:
        self.assertEqual(self.references["status_counts"]["total"], 10)
        self.assertEqual(self.references["status_counts"]["pending"], 10)
        self.assertEqual(self.references["status_counts"]["approved"], 0)
        self.assertEqual(self.rouge["evaluation_status"], "provisional")
        self.assertFalse(self.rouge["is_final"])

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "data" / "output").mkdir(parents=True)
            (root / "data" / "reference").mkdir(parents=True)
            (root / "data" / "output" / "summaries.json").write_text(
                json.dumps(self.summaries), encoding="utf-8"
            )
            (root / "data" / "reference" / "reference_summaries_template.json").write_text(
                json.dumps(self.references), encoding="utf-8"
            )
            service = PipelineService(base_dir=root)
            with self.assertRaises(ValueError):
                service.run_rouge_evaluation(mode="final")

    def test_rouge_computation_when_references_provided_in_temp_dir(self) -> None:
        evaluator = RougeEvaluator()
        scores = evaluator.score_pair(
            reference_text="PBSI menyiapkan program khusus agar Ubed lolos Olimpiade 2028.",
            prediction_text="PBSI menyiapkan kelas intensif untuk Ubed menuju Olimpiade 2028.",
        )
        for metric in ("rouge1", "rouge2", "rougeL"):
            self.assertIn(metric, scores)
            self.assertGreaterEqual(scores[metric]["f1"], 0.0)
            self.assertLessEqual(scores[metric]["f1"], 1.0)


if __name__ == "__main__":
    unittest.main()
