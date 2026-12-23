"""Pengujian unit dan integrasi untuk modul visualisasi penelitian (visualization/)."""

import hashlib
import json
import re
from pathlib import Path

from PIL import Image

from visualization.generate_visualizations import generate_all_visualizations
from visualization.graph_visualization import (
    _build_nx_graph_with_pagerank,
    build_edge_labels,
    filter_article_graph_for_display,
    format_similarity_label,
    generate_graph_visualizations,
    normalize_similarity_threshold,
    render_article_graph_png_bytes,
)
from visualization.pagerank_visualization import generate_pagerank_visualizations
from visualization.pipeline_visualizer import plot_pipeline_diagram
from visualization.rouge_visualizer import generate_rouge_visualizations, load_rouge_evaluation
from visualization.similarity_visualizer import generate_similarity_heatmaps
from visualization.summary_visualizer import generate_summary_visualizations
from visualization.tfidf_visualizer import generate_tfidf_visualizations


def test_source_artifacts_readable_and_have_five_articles():
    required_json = [
        Path("data/processed/processed_articles.json"),
        Path("data/processed/article_sentences.json"),
        Path("data/processed/sentence_vectors.json"),
        Path("data/processed/similarity_scores.json"),
        Path("data/processed/graph_data.json"),
        Path("data/processed/graph_statistics.json"),
        Path("data/processed/pagerank_scores.json"),
        Path("data/output/summaries.json"),
        Path("data/output/rouge_evaluation.json"),
    ]
    for path in required_json:
        assert path.exists(), f"Artefak sumber tidak ditemukan: {path}"
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            assert len(data) == 5
        elif "articles" in data:
            assert len(data["articles"]) == 5
        elif "summaries" in data:
            assert len(data["summaries"]) == 5
        elif "per_article_results" in data:
            assert len(data["per_article_results"]) == 5
        elif "per_article_statistics" in data:
            assert len(data["per_article_statistics"]) == 5


def test_actual_generated_figures_exist_non_empty_and_valid_png():
    fig_dir = Path("reports/figures")
    expected_files = [
        "01_pipeline_textrank.png",
        "02_tfidf_top_terms_per_article.png",
        "03_tfidf_distribution_and_features.png",
        "04_similarity_heatmap_8355494.png",
        "04_similarity_heatmap_8355219.png",
        "04_similarity_heatmap_8355375.png",
        "04_similarity_heatmap_8355321.png",
        "04_similarity_heatmap_8355297.png",
        "05_graph_similarity_8355494.png",
        "05_graph_similarity_8355219.png",
        "05_graph_similarity_8355375.png",
        "05_graph_similarity_8355321.png",
        "05_graph_similarity_8355297.png",
        "06_pagerank_top10_per_article.png",
        "07_summarization_comparison.png",
        "08_summarization_text_comparison.png",
        "09_rouge_per_article_metrics.png",
        "10_rouge_macro_average.png",
    ]
    for filename in expected_files:
        p = fig_dir / filename
        assert p.exists(), f"Gambar tidak ditemukan: {p}"
        assert p.stat().st_size > 10_000, f"Gambar terlalu kecil/kosong: {p}"
        with Image.open(p) as img:
            assert img.format == "PNG"
            w, h = img.size
            assert w >= 1000 and h >= 800


def test_visualizers_run_cleanly_in_temp_dir_and_preserve_source_artifacts(tmp_path):
    source_paths = [
        Path("data/extracted/extracted_articles.json"),
        Path("data/processed/processed_articles.json"),
        Path("data/processed/article_sentences.json"),
        Path("data/processed/sentence_vectors.json"),
        Path("data/processed/similarity_scores.json"),
        Path("data/processed/graph_data.json"),
        Path("data/processed/graph_statistics.json"),
        Path("data/processed/pagerank_scores.json"),
        Path("data/output/summaries.json"),
        Path("data/reference/reference_summaries_template.json"),
        Path("data/output/rouge_evaluation.json"),
        Path("data/output/rouge_evaluation_per_article.csv"),
        Path("data/output/rouge_evaluation_summary.csv"),
    ]
    hashes_before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in source_paths}

    manifest = generate_all_visualizations(output_dir=tmp_path)
    assert manifest["total_figures"] == 18
    assert len(manifest["figures_by_category"]["similarity"]) == 5
    assert len(manifest["figures_by_category"]["graph"]) == 5

    for out_file in manifest["all_files"]:
        p = Path(out_file)
        assert p.exists() and p.stat().st_size > 10_000

    # Status ROUGE yang dibaca tetap provisional (tidak berubah ke final)
    rouge_data = load_rouge_evaluation("data/output/rouge_evaluation.json")
    assert rouge_data["evaluation_status"] == "provisional"

    for p, h_before in hashes_before.items():
        assert hashlib.sha256(p.read_bytes()).hexdigest() == h_before, f"Artefak berubah: {p}"


def test_individual_visualizer_entrypoints(tmp_path):
    assert plot_pipeline_diagram(output_dir=tmp_path).exists()
    assert len(generate_tfidf_visualizations(output_dir=tmp_path)) == 2
    assert len(generate_similarity_heatmaps(output_dir=tmp_path)) == 5
    assert len(generate_graph_visualizations(output_dir=tmp_path)) == 5
    assert len(generate_pagerank_visualizations(output_dir=tmp_path)) == 1
    assert len(generate_summary_visualizations(output_dir=tmp_path)) == 2
    assert len(generate_rouge_visualizations(output_dir=tmp_path)) == 2


def test_graph_edge_labels_match_weights_and_preserve_isolated_nodes():
    graph_data = json.loads(Path("data/processed/graph_data.json").read_text(encoding="utf-8"))
    pagerank_data = json.loads(Path("data/processed/pagerank_scores.json").read_text(encoding="utf-8"))
    pr_by_id = {str(item["article_id"]): item for item in pagerank_data["articles"]}

    assert len(graph_data["articles"]) == 5
    for article in graph_data["articles"]:
        aid = str(article["article_id"])
        g = _build_nx_graph_with_pagerank(article, pr_by_id.get(aid))
        labels = build_edge_labels(g, decimals=3)

        assert g.number_of_nodes() == len(article["nodes"])
        assert len(labels) == len(article["edges"])

        isolated = [n for n, deg in g.degree() if deg == 0]
        expected_isolated_count = int(article["statistics"]["isolated_node_count"])
        assert len(isolated) == expected_isolated_count
        assert len(isolated) == int(article["validation"]["isolated_node_count"])

        for edge in article["edges"]:
            key_a = (edge["source"], edge["target"])
            key_b = (edge["target"], edge["source"])
            assert key_a in labels or key_b in labels
            label = labels.get(key_a) or labels.get(key_b)
            assert re.fullmatch(r"\d+\.\d{3}", label)
            assert label == format_similarity_label(float(edge["weight"]), decimals=3)
            assert abs(float(label) - float(edge["weight"])) <= 0.001


def test_graph_display_filter_thresholds_isolated_recalculation_and_png():
    graph_data = json.loads(Path("data/processed/graph_data.json").read_text(encoding="utf-8"))
    pagerank_data = json.loads(Path("data/processed/pagerank_scores.json").read_text(encoding="utf-8"))
    pr_by_id = {str(item["article_id"]): item for item in pagerank_data["articles"]}

    assert normalize_similarity_threshold(None) == (0.20, None)
    assert normalize_similarity_threshold("0.35")[0] == 0.35
    fallback_val, warn = normalize_similarity_threshold("1.50")
    assert fallback_val == 0.20 and warn is not None
    fallback_bad, warn_bad = normalize_similarity_threshold("abc")
    assert fallback_bad == 0.20 and warn_bad is not None

    for article in graph_data["articles"]:
        aid = str(article["article_id"])
        orig_edges = article["edges"]
        total_nodes = len(article["nodes"])

        prev_edge_count = len(orig_edges)
        prev_iso_count = 0
        for threshold in (0.20, 0.30, 0.40):
            filtered = filter_article_graph_for_display(article, min_similarity=threshold)
            stats = filtered["display_stats"]
            edges = filtered["filtered_edges"]

            assert stats["total_nodes"] == total_nodes
            assert len(filtered["nodes"]) == total_nodes
            assert stats["original_edge_count"] == len(orig_edges)
            assert stats["filtered_edge_count"] == len(edges)
            assert stats["hidden_edge_count"] == len(orig_edges) - len(edges)
            assert all(float(e["weight"]) >= threshold for e in edges)
            assert stats["filtered_edge_count"] <= prev_edge_count
            assert stats["filtered_isolated_node_count"] >= prev_iso_count

            g = _build_nx_graph_with_pagerank(filtered["article_graph"], pr_by_id.get(aid))
            assert g.number_of_nodes() == total_nodes
            assert g.number_of_edges() == len(edges)
            calc_iso = [n for n, deg in g.degree() if deg == 0]
            assert len(calc_iso) == stats["filtered_isolated_node_count"] == len(filtered["isolated_nodes"])

            labels = build_edge_labels(g, decimals=3)
            assert len(labels) == len(edges)
            for edge in edges:
                lbl = labels.get((edge["source"], edge["target"])) or labels.get((edge["target"], edge["source"]))
                assert lbl == format_similarity_label(float(edge["weight"]), decimals=3)

            prev_edge_count = stats["filtered_edge_count"]
            prev_iso_count = stats["filtered_isolated_node_count"]

        png_030 = render_article_graph_png_bytes(article, pr_by_id.get(aid), decimals=3, min_similarity=0.30)
        assert png_030.startswith(b"\x89PNG")
        assert len(png_030) > 10_000

        # Threshold ekstrem 1.00 (semua edge tersaring -> seluruh node tetap ada sebagai isolated)
        png_100 = render_article_graph_png_bytes(article, pr_by_id.get(aid), decimals=3, min_similarity=1.00)
        assert png_100.startswith(b"\x89PNG")
        assert len(png_100) > 10_000
