"""Pengujian Tahap C — Sinkronisasi Visualisasi DetikSport."""

import json
from pathlib import Path
import unittest

from app import create_app
from services.visualization_service import VisualizationService

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestVisualizationsTahapC(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app(base_dir=PROJECT_ROOT, testing=True)
        self.client = self.app.test_client()
        self.vis_service = VisualizationService(base_dir=PROJECT_ROOT)

    def test_all_28_figures_exist_and_no_liputan6_references(self) -> None:
        figures = self.vis_service.get_figures()
        self.assertEqual(len(figures), 28)

        for fig in figures:
            self.assertTrue(fig["exists"], f"Gambar tidak ditemukan: {fig['filename']}")
            self.assertGreater(fig["size_kb"], 0.0)
            combined_text = f"{fig['filename']} {fig['title']} {fig['description']}".lower()
            self.assertNotIn("liputan6", combined_text)
            self.assertNotIn("kesehatan", combined_text)
            self.assertNotIn("8355", combined_text)

    def test_statistics_match_graph_statistics_json(self) -> None:
        graph_stats = json.loads(
            (PROJECT_ROOT / "data" / "processed" / "graph_statistics.json").read_text(encoding="utf-8")
        )
        figures = {fig["filename"]: fig for fig in self.vis_service.get_figures()}

        for art in graph_stats["per_article_statistics"]:
            aid = str(art["article_id"])
            graph_fig = figures[f"05_graph_similarity_{aid}.png"]
            expected_fragment = (
                f"Graf {art['node_count']} node dan {art['edge_count_after_filtering']} edge "
                f"(>= 0.2) beserta {art['isolated_node_count']} isolated nodes."
            )
            self.assertEqual(graph_fig["description"], expected_fragment)
            self.assertGreater(art["node_count"], 0)

    def test_flask_dashboard_gallery_and_figure_routes(self) -> None:
        dash_resp = self.client.get("/")
        self.assertEqual(dash_resp.status_code, 200)
        dash_html = dash_resp.get_data(as_text=True)
        self.assertIn("DetikSport", dash_html)
        self.assertNotIn("Liputan6", dash_html)

        gal_resp = self.client.get("/visualizations")
        self.assertEqual(gal_resp.status_code, 200)
        gal_html = gal_resp.get_data(as_text=True)
        self.assertIn("28 Gambar", gal_html)
        self.assertNotIn("Liputan6", gal_html)
        self.assertNotIn("8355", gal_html)

        for fig in self.vis_service.get_figures():
            resp = self.client.get(f"/figures/{fig['filename']}")
            self.assertEqual(resp.status_code, 200, f"Gagal serve {fig['filename']}")
            self.assertEqual(resp.mimetype, "image/png")
            resp.close()


if __name__ == "__main__":
    unittest.main()
