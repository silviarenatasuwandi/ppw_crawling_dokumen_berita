"""Pengujian unit untuk modul perhitungan skor PageRank / TextRank (src/ranking/pagerank.py)."""

import json
import math
from pathlib import Path
from unittest.mock import MagicMock, patch

import networkx as nx
import pytest

from src.ranking.pagerank import PageRankConvergenceError, TextRankScorer


def _make_node(article_id, idx, text):
    return {
        "article_id": article_id,
        "sentence_id": f"{article_id}_{idx}",
        "sentence_index": idx,
        "original_sentence": text,
    }


def test_simple_and_weighted_pagerank_influence():
    scorer = TextRankScorer(damping_factor=0.85, max_iterations=100, tolerance=1e-6)

    # 1. Graph sederhana (star graph: node 0 di tengah terhubung ke 1, 2, 3)
    g_simple = nx.Graph(article_id="S")
    for idx in range(4):
        g_simple.add_node(f"S_{idx}", **_make_node("S", idx, f"Kalimat {idx}"))
    g_simple.add_edge("S_0", "S_1", weight=0.5)
    g_simple.add_edge("S_0", "S_2", weight=0.5)
    g_simple.add_edge("S_0", "S_3", weight=0.5)

    res_simple = scorer.calculate_article_pagerank(g_simple)
    assert res_simple["ranked_sentences"][0]["sentence_id"] == "S_0"
    assert res_simple["total_score"] == pytest.approx(1.0)

    # 2 & 3. Pengaruh bobot edge terhadap skor:
    # Pada graph berbobot tidak simetris, node yang terhubung oleh edge berbobot lebih besar
    # harus menerima proporsi skor lebih tinggi dari tetangganya dibanding edge berbobot kecil.
    g_weighted = nx.Graph(article_id="W")
    for idx in range(3):
        g_weighted.add_node(f"W_{idx}", **_make_node("W", idx, f"Kalimat {idx}"))
    g_weighted.add_edge("W_0", "W_1", weight=0.95)
    g_weighted.add_edge("W_0", "W_2", weight=0.20)

    res_weighted = scorer.calculate_article_pagerank(g_weighted)
    scores = res_weighted["scores"]
    assert scores["W_1"] > scores["W_2"]
    assert res_weighted["total_score"] == pytest.approx(1.0)


def test_isolated_nodes_dangling_redistribution_and_score_properties():
    scorer = TextRankScorer()
    g = nx.Graph(article_id="ISO")
    for idx in range(4):
        g.add_node(f"ISO_{idx}", **_make_node("ISO", idx, f"Kalimat {idx}"))
    g.add_edge("ISO_0", "ISO_1", weight=0.6)
    # ISO_2 dan ISO_3 adalah isolated nodes (degree = 0)

    res = scorer.calculate_article_pagerank(g)
    assert res["node_count"] == 4
    assert res["isolated_node_count"] == 2
    assert res["total_score"] == pytest.approx(1.0)

    for item in res["ranked_sentences"]:
        assert math.isfinite(item["pagerank_score"])
        assert item["pagerank_score"] > 0.0  # Tidak boleh 0 atau negatif untuk isolated nodes
        assert item["article_id"] == "ISO"

    assert res["scores"]["ISO_2"] == pytest.approx(res["scores"]["ISO_3"])


def test_descending_sort_and_deterministic_sentence_index_tie_breaking():
    scorer = TextRankScorer()
    g = nx.Graph(article_id="TIE")
    # Tambahkan node dalam urutan acak, semua terisolasi -> skor identik (0.25)
    for idx in (3, 1, 2, 0):
        g.add_node(f"TIE_{idx}", **_make_node("TIE", idx, f"Kalimat {idx}"))

    res = scorer.calculate_article_pagerank(g)
    indices = [item["sentence_index"] for item in res["ranked_sentences"]]
    ranks = [item["rank"] for item in res["ranked_sentences"]]
    assert indices == [0, 1, 2, 3]
    assert ranks == [1, 2, 3, 4]


def test_empty_and_single_node_graphs():
    scorer = TextRankScorer()

    g_empty = nx.Graph(article_id="EMPTY")
    res_empty = scorer.calculate_article_pagerank(g_empty)
    assert res_empty["node_count"] == 0
    assert res_empty["ranked_sentences"] == []
    assert res_empty["total_score"] == 0.0

    g_single = nx.Graph(article_id="ONE")
    g_single.add_node("ONE_0", **_make_node("ONE", 0, "Satu kalimat."))
    res_single = scorer.calculate_article_pagerank(g_single)
    assert res_single["node_count"] == 1
    assert res_single["isolated_node_count"] == 1
    assert res_single["scores"]["ONE_0"] == pytest.approx(1.0)
    assert res_single["ranked_sentences"][0]["rank"] == 1


def test_convergence_failure_raises_informative_error():
    scorer = TextRankScorer(max_iterations=5, tolerance=1e-12)
    g = nx.Graph(article_id="CONV")
    g.add_node("CONV_0", **_make_node("CONV", 0, "A"))
    g.add_node("CONV_1", **_make_node("CONV", 1, "B"))
    g.add_edge("CONV_0", "CONV_1", weight=0.5)

    with patch(
        "src.ranking.pagerank.nx.pagerank",
        side_effect=nx.PowerIterationFailedConvergence(5),
    ):
        with pytest.raises(PageRankConvergenceError, match="gagal konvergen"):
            scorer.calculate_article_pagerank(g)


def test_save_json_and_database_mock_integration(tmp_path):
    scorer = TextRankScorer(processed_dir=tmp_path)
    g = nx.Graph(article_id="77", title="Uji PageRank", url="https://kesehatan.liputan6.com/read/77/uji")
    g.add_node("77_0", **_make_node("77", 0, "Kalimat pertama."))
    g.add_node("77_1", **_make_node("77", 1, "Kalimat kedua."))
    g.add_edge("77_0", "77_1", weight=0.45)

    batch = scorer.calculate_all_pagerank({"77": g})
    out_file = tmp_path / "pagerank_scores.json"
    saved = scorer.save_pagerank_scores(batch, output_path=out_file)
    assert saved == out_file

    loaded = json.loads(out_file.read_text(encoding="utf-8"))
    assert loaded["overall_statistics"]["total_nodes_scored"] == 2
    ranked = loaded["articles"][0]["ranked_sentences"]
    assert ranked[0]["original_sentence"] in ("Kalimat pertama.", "Kalimat kedua.")

    mock_repo = MagicMock()
    mock_repo.insert_pagerank_scores.return_value = [301, 302]
    ids = TextRankScorer.save_article_pagerank_to_database(
        repository=mock_repo,
        run_id=11,
        sentence_id_map={0: 100, 1: 101},
        node_id_map={100: 200, 101: 201},
        ranked_sentences=ranked,
    )
    assert ids == [301, 302]
    mock_repo.insert_pagerank_scores.assert_called_once()


def test_ten_actual_articles_pagerank_consistency():
    graph_path = Path("data/processed/graph_data.json")
    assert graph_path.exists()

    payload = json.loads(graph_path.read_text(encoding="utf-8"))
    scorer = TextRankScorer(damping_factor=0.85, max_iterations=100, tolerance=1e-6)
    results = scorer.calculate_all_pagerank(payload["articles"])

    overall = results["overall_statistics"]
    assert overall["articles_processed"] == 10
    assert overall["total_nodes_scored"] == 261
    assert overall["total_valid_scores"] == 261
    assert overall["total_edges"] == 209
    assert overall["total_isolated_nodes"] == 75

    for art in results["articles"]:
        assert art["total_score"] == pytest.approx(1.0, abs=1e-5)
        assert art["valid_score_count"] == art["node_count"]
        ranks = [s["rank"] for s in art["ranked_sentences"]]
        assert ranks == list(range(1, art["node_count"] + 1))
        for item in art["ranked_sentences"]:
            assert math.isfinite(item["pagerank_score"])
            assert item["pagerank_score"] > 0.0
