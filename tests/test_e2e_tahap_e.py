"""Pengujian Menyeluruh Tahap E — Pipeline TextRank, Aplikasi Flask, Integritas, & Keamanan."""

import json
from pathlib import Path
import tempfile
import unittest

from app import create_app
import config
import main as main_module
from services.pipeline_service import PipelineService

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestEndToEndTahapE(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = create_app(base_dir=PROJECT_ROOT, testing=True)
        cls.client = cls.app.test_client()

    def test_pipeline_integration_in_temp_dir_matches_actual_artifacts(self) -> None:
        extracted = json.loads(
            (PROJECT_ROOT / "data" / "extracted" / "extracted_articles.json").read_text(encoding="utf-8")
        )
        actual_summaries = json.loads(
            (PROJECT_ROOT / "data" / "output" / "summaries.json").read_text(encoding="utf-8")
        )
        actual_graph_stats = json.loads(
            (PROJECT_ROOT / "data" / "processed" / "graph_statistics.json").read_text(encoding="utf-8")
        )
        art1 = extracted[0]

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "data" / "extracted").mkdir(parents=True)
            (root / "data" / "processed").mkdir(parents=True)
            (root / "data" / "output").mkdir(parents=True)
            (root / "data" / "reference").mkdir(parents=True)
            (root / "data" / "extracted" / "extracted_articles.json").write_text(
                json.dumps([art1], ensure_ascii=False, indent=2), encoding="utf-8"
            )

            service = PipelineService(base_dir=root)
            result = service.run_article_pipeline(extracted_article=dict(art1))
            self.assertTrue(result["pipeline_completed"])

            temp_summaries = json.loads((root / "data" / "output" / "summaries.json").read_text(encoding="utf-8"))
            temp_graph_stats = json.loads(
                (root / "data" / "processed" / "graph_statistics.json").read_text(encoding="utf-8")
            )

            self.assertEqual(
                temp_summaries["summaries"][0]["summary_sentence_count"],
                actual_summaries["summaries"][0]["summary_sentence_count"],
            )
            self.assertTrue(bool(temp_summaries["summaries"][0]["summary_text"].strip()))
            self.assertEqual(
                temp_graph_stats["per_article_statistics"][0]["node_count"],
                actual_graph_stats["per_article_statistics"][0]["node_count"],
            )
            self.assertGreater(
                temp_graph_stats["per_article_statistics"][0]["edge_count_after_filtering"],
                0,
            )

    def test_all_flask_get_routes_render_cleanly_without_liputan6(self) -> None:
        routes = [
            "/",
            "/articles",
            "/articles/1",
            "/articles/10",
            "/crawling",
            "/summarization",
            "/visualizations",
            "/references",
            "/evaluation",
            "/preprocessing",
            "/tfidf",
            "/similarity",
            "/graph",
            "/pagerank",
        ]
        for route in routes:
            resp = self.client.get(route)
            self.assertEqual(resp.status_code, 200, f"Route {route} gagal: {resp.status_code}")
            html = resp.get_data(as_text=True)
            self.assertNotIn("Liputan6", html, f"Ditemukan referensi Liputan6 pada {route}")

        eval_html = self.client.get("/evaluation").get_data(as_text=True)
        self.assertIn("PROVISIONAL", eval_html.upper())

    def test_flask_post_routes_in_temp_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            for sub in ("extracted", "processed", "output", "reference"):
                (root / "data" / sub).mkdir(parents=True)
            (root / "reports" / "figures").mkdir(parents=True)

            for rel in (
                "data/extracted/extracted_articles.json",
                "data/processed/processed_articles.json",
                "data/processed/article_sentences.json",
                "data/processed/graph_data.json",
                "data/processed/graph_statistics.json",
                "data/processed/pagerank_scores.json",
                "data/output/summaries.json",
                "data/output/rouge_evaluation.json",
                "data/reference/reference_summaries_template.json",
            ):
                (root / rel).write_text((PROJECT_ROOT / rel).read_text(encoding="utf-8"), encoding="utf-8")

            temp_app = create_app(base_dir=root, testing=True)
            temp_client = temp_app.test_client()

            # 1. POST /crawling saat 10/10 -> dilewati tanpa error
            crawl_resp = temp_client.post("/crawling", data={"action": "start_crawl"})
            self.assertEqual(crawl_resp.status_code, 200)

            # 2. POST /references -> update & approve pada temp workspace
            upd_resp = temp_client.post(
                "/references",
                data={
                    "action": "update",
                    "article_id": "1",
                    "reference_summary": "Ringkasan acuan uji untuk artikel 1.",
                    "annotator": "Penguji",
                    "annotation_status": "reviewed",
                    "notes": "Uji Tahap E",
                },
                follow_redirects=True,
            )
            self.assertEqual(upd_resp.status_code, 200)

            # 3. POST /evaluation mode=final ditolak sebelum semua 10 approved
            eval_final_resp = temp_client.post("/evaluation", data={"mode": "final"}, follow_redirects=True)
            self.assertEqual(eval_final_resp.status_code, 200)
            self.assertIn("ditolak", eval_final_resp.get_data(as_text=True).lower())

            # 4. POST /evaluation mode=provisional berhasil
            eval_prov_resp = temp_client.post("/evaluation", data={"mode": "provisional"}, follow_redirects=True)
            self.assertEqual(eval_prov_resp.status_code, 200)

    def test_security_and_portability_config(self) -> None:
        self.assertEqual(config.DB_CONFIG["password"], "")
        self.assertEqual(config.SIMILARITY_THRESHOLD, 0.2)
        self.assertEqual(config.DAMPING_FACTOR, 0.85)
        self.assertEqual(main_module.DEFAULT_DATASET_PATH, main_module.PROJECT_ROOT / "data" / "source" / "detiksport_10_artikel.csv")


if __name__ == "__main__":
    unittest.main()
