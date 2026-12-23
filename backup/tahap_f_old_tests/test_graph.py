"""Pengujian unit untuk modul pembangunan dan filtering graf TextRank (src/graph)."""

import json
import math
from pathlib import Path
from unittest.mock import MagicMock

import networkx as nx
import pytest

from config import SIMILARITY_THRESHOLD
from src.graph.graph_builder import SentenceGraphBuilder
from src.graph.graph_filter import (
    SentenceGraphFilter,
    filter_all_graphs,
    filter_article_graph,
    filter_edges_by_threshold,
    get_graph_statistics,
    validate_filtered_graph,
)


def _sample_article_inputs():
    article_sentences = {
        "article_id": "100",
        "url": "https://kesehatan.liputan6.com/info-sehat/read/100/uji",
        "title": "Uji Graf",
        "sentences": [
            {
                "article_id": "100",
                "sentence_id": "100_0",
                "sentence_index": 0,
                "original_sentence": "Obesitas meningkatkan risiko diabetes.",
                "tokens": ["obesitas", "meningkatkan", "risiko", "diabetes"],
                "stemmed_tokens": ["obesitas", "tingkat", "risiko", "diabetes"],
            },
            {
                "article_id": "100",
                "sentence_id": "100_1",
                "sentence_index": 1,
                "original_sentence": "Deteksi dini membantu pasien diabetes.",
                "tokens": ["deteksi", "dini", "membantu", "pasien", "diabetes"],
                "stemmed_tokens": ["deteksi", "dini", "bantu", "pasien", "diabetes"],
            },
            {
                "article_id": "100",
                "sentence_id": "100_2",
                "sentence_index": 2,
                "original_sentence": "Olahraga rutin menyehatkan jantung.",
                "tokens": ["olahraga", "rutin", "menyehatkan", "jantung"],
                "stemmed_tokens": ["olahraga", "rutin", "sehat", "jantung"],
            },
        ],
    }
    article_vectors = {
        "article_id": "100",
        "sentences": [
            {"article_id": "100", "sentence_id": "100_0", "sentence_index": 0, "tfidf_vector": [0.5, 0.5, 0.707], "vector_norm": 1.0, "non_zero_features": [1, 2, 3]},
            {"article_id": "100", "sentence_id": "100_1", "sentence_index": 1, "tfidf_vector": [0.0, 0.5, 0.866], "vector_norm": 1.0, "non_zero_features": [1, 2]},
            {"article_id": "100", "sentence_id": "100_2", "sentence_index": 2, "tfidf_vector": [0.0, 0.0, 1.0], "vector_norm": 1.0, "non_zero_features": [1]},
        ],
    }
    article_similarity = {
        "article_id": "100",
        "url": article_sentences["url"],
        "title": article_sentences["title"],
        "pairs": [
            {"article_id": "100", "sentence_id_1": "100_0", "sentence_id_2": "100_1", "sentence_index_1": 0, "sentence_index_2": 1, "similarity_score": 0.2},
            {"article_id": "100", "sentence_id_1": "100_0", "sentence_id_2": "100_2", "sentence_index_1": 0, "sentence_index_2": 2, "similarity_score": 0.1999},
            {"article_id": "100", "sentence_id_1": "100_1", "sentence_id_2": "100_2", "sentence_index_1": 1, "sentence_index_2": 2, "similarity_score": 0.0},
        ],
    }
    return article_sentences, article_similarity, article_vectors


def test_build_nodes_edges_undirected_and_attributes():
    sent_art, sim_art, vec_art = _sample_article_inputs()
    builder = SentenceGraphBuilder()
    graph, validation = builder.build_article_graph(sent_art, sim_art, vec_art)

    assert not graph.is_directed()
    assert graph.number_of_nodes() == 3
    assert graph.number_of_edges() == 3
    assert validation["is_undirected"] is True

    node0 = graph.nodes["100_0"]
    assert node0["article_id"] == "100"
    assert node0["sentence_id"] == "100_0"
    assert node0["sentence_index"] == 0
    assert node0["original_sentence"] == "Obesitas meningkatkan risiko diabetes."
    assert node0["tokens"] == ["obesitas", "meningkatkan", "risiko", "diabetes"]
    assert node0["stemmed_tokens"] == ["obesitas", "tingkat", "risiko", "diabetes"]
    assert node0["tfidf_vector_ref"]["vector_dimension"] == 3

    assert graph["100_0"]["100_1"]["weight"] == pytest.approx(0.2)
    assert graph["100_0"]["100_1"]["similarity_score"] == pytest.approx(0.2)


def test_threshold_boundary_0_2_and_isolated_nodes_preserved():
    sent_art, sim_art, vec_art = _sample_article_inputs()
    builder = SentenceGraphBuilder()
    orig_graph, _ = builder.build_article_graph(sent_art, sim_art, vec_art)

    filtered = filter_edges_by_threshold(orig_graph, threshold=SIMILARITY_THRESHOLD)
    val = validate_filtered_graph(filtered, original_graph=orig_graph, threshold=0.2)
    stats = get_graph_statistics(filtered, original_graph=orig_graph, threshold=0.2)

    # Tepat 0.2 dipertahankan, 0.1999 dan 0.0 dihapus
    assert filtered.has_edge("100_0", "100_1")
    assert filtered["100_0"]["100_1"]["weight"] == pytest.approx(0.2)
    assert not filtered.has_edge("100_0", "100_2")
    assert not filtered.has_edge("100_1", "100_2")

    # Semua node (termasuk node terisolasi 100_2) dan atributnya tetap ada
    assert filtered.number_of_nodes() == 3
    assert set(filtered.nodes()) == {"100_0", "100_1", "100_2"}
    assert list(nx.isolates(filtered)) == ["100_2"]
    assert filtered.nodes["100_2"] == orig_graph.nodes["100_2"]

    assert val["isolated_node_count"] == 1
    assert stats["edge_count_before_filtering"] == 3
    assert stats["edge_count_after_filtering"] == 1
    assert stats["removed_edge_count"] == 2
    assert stats["isolated_node_count"] == 1


def test_rejects_self_loops_and_cross_article_edges():
    builder = SentenceGraphBuilder()
    g = nx.Graph()
    builder.create_nodes(
        g,
        [
            {"article_id": "1", "sentence_id": "1_0", "sentence_index": 0, "original_sentence": "A"},
            {"article_id": "2", "sentence_id": "2_0", "sentence_index": 0, "original_sentence": "B"},
        ],
    )

    with pytest.raises(ValueError, match="Self-loop"):
        builder.create_edges(g, [{"sentence_id_1": "1_0", "sentence_id_2": "1_0", "similarity_score": 1.0}])

    with pytest.raises(ValueError, match="lintas artikel"):
        builder.create_edges(g, [{"sentence_id_1": "1_0", "sentence_id_2": "2_0", "similarity_score": 0.5}])


def test_save_json_and_database_mock_integration(tmp_path):
    sent_art, sim_art, vec_art = _sample_article_inputs()
    builder = SentenceGraphBuilder(processed_dir=tmp_path)
    orig_graph, _ = builder.build_article_graph(sent_art, sim_art, vec_art)
    filtered_res = filter_article_graph(orig_graph, threshold=0.2)

    serialized = builder.serialize_graph(filtered_res["graph"])
    saved_path = builder.save_graph_to_json(
        {"articles": [serialized]},
        output_path=tmp_path / "graph_data.json",
    )
    loaded = json.loads(saved_path.read_text(encoding="utf-8"))
    assert loaded["articles"][0]["node_count"] == 3
    assert loaded["articles"][0]["edge_count"] == 1

    mock_repo = MagicMock()
    mock_repo.insert_graph_nodes.return_value = {10: 1001, 11: 1002, 12: 1003}
    mock_repo.insert_graph_edges.return_value = [2001]

    db_res = SentenceGraphFilter.save_filtered_graph_to_database(
        repository=mock_repo,
        run_id=7,
        sentence_id_map={0: 10, 1: 11, 2: 12},
        filtered_graph=filtered_res["graph"],
    )
    assert db_res["edge_ids"] == [2001]
    mock_repo.insert_graph_nodes.assert_called_once_with(run_id=7, sentence_ids=[10, 11, 12])
    mock_repo.insert_graph_edges.assert_called_once_with(
        run_id=7,
        edges=[{"source_node_id": 1001, "target_node_id": 1002, "weight": pytest.approx(0.2)}],
    )


def test_five_actual_articles_graph_and_filtering_consistency():
    sim_path = Path("data/processed/similarity_scores.json")
    sent_path = Path("data/processed/article_sentences.json")
    vec_path = Path("data/processed/sentence_vectors.json")
    assert sim_path.exists() and sent_path.exists() and vec_path.exists()

    builder = SentenceGraphBuilder()
    built = builder.build_from_similarity_file(save_to_file=False, include_zero_weight=True)
    filtered = filter_all_graphs(built["graphs_by_article"], threshold=SIMILARITY_THRESHOLD)

    overall = filtered["overall_statistics"]
    assert overall["articles_processed"] == 5
    assert overall["total_nodes"] == 227
    assert overall["total_edges_before_filtering"] == 5258
    assert overall["total_edges_after_filtering"] == 222
    assert overall["total_removed_edges"] == 5036
    assert overall["total_isolated_nodes"] == 39

    for art_entry in filtered["articles"]:
        st = art_entry["statistics"]
        assert art_entry["node_count"] == st["node_count"]
        assert art_entry["edge_count"] == st["edge_count_after_filtering"]
        assert not art_entry["is_directed"]
        for edge in art_entry["edges"]:
            assert edge["source"] != edge["target"]
            assert edge["weight"] >= SIMILARITY_THRESHOLD
            assert math.isfinite(edge["weight"])
