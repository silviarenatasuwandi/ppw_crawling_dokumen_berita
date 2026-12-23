"""Pengujian unit untuk modul perhitungan Cosine Similarity (src/similarity/cosine_similarity.py)."""

import json
import math
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest

from src.similarity.cosine_similarity import CosineSimilarityCalculator


def test_identical_orthogonal_and_partial_similarity():
    calc = CosineSimilarityCalculator()

    # 1. Dua vektor identik
    assert calc.calculate_similarity([0.6, 0.8], [0.6, 0.8]) == pytest.approx(1.0)
    assert calc.calculate_similarity([2.0, 4.0], [1.0, 2.0]) == pytest.approx(1.0)

    # 2. Dua vektor ortogonal
    assert calc.calculate_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)

    # 3. Kemiripan parsial: (1*1 + 1*0 + 0*1) / (sqrt(2) * sqrt(2)) = 0.5
    assert calc.calculate_similarity([1.0, 1.0, 0.0], [1.0, 0.0, 1.0]) == pytest.approx(0.5)


def test_zero_vectors_and_dimension_mismatch():
    calc = CosineSimilarityCalculator()

    # 4. Vektor nol tanpa division by zero
    assert calc.calculate_similarity([0.0, 0.0, 0.0], [0.5, 0.5, 0.0]) == 0.0
    assert calc.calculate_similarity([0.0, 0.0], [0.0, 0.0]) == 0.0
    assert calc.calculate_similarity([], []) == 0.0

    # 5. Dimensi tidak sama
    with pytest.raises(ValueError, match="Dimensi vektor tidak sama"):
        calc.calculate_similarity([1.0, 0.0], [1.0, 0.0, 0.0])


def test_nan_and_infinity_rejected():
    calc = CosineSimilarityCalculator()

    with pytest.raises(ValueError, match="non-finite"):
        calc.calculate_similarity([float("nan"), 1.0], [1.0, 0.0])
    with pytest.raises(ValueError, match="non-finite"):
        calc.calculate_similarity([1.0, 0.0], [float("inf"), 1.0])

    with pytest.raises(ValueError, match="non-finite"):
        calc.validate_similarity_matrix([[1.0, float("nan")], [float("nan"), 1.0]])


def test_matrix_symmetry_diagonal_and_sklearn_crosscheck():
    calc = CosineSimilarityCalculator()
    vectors = [
        [0.8, 0.6, 0.0],
        [0.6, 0.0, 0.8],
        [0.0, 0.0, 0.0],
        [0.8, 0.6, 0.0],
    ]
    norms = [1.0, 1.0, 0.0, 1.0]

    matrix = calc.calculate_similarity_matrix(vectors)
    validation = calc.validate_similarity_matrix(matrix, vector_norms=norms)
    assert validation["is_symmetric"] is True
    assert validation["diagonal_valid"] is True

    assert matrix[0][0] == pytest.approx(1.0)
    assert matrix[1][1] == pytest.approx(1.0)
    assert matrix[2][2] == 0.0
    assert matrix[3][3] == pytest.approx(1.0)
    assert matrix[0][1] == pytest.approx(matrix[1][0])

    sklearn_mat = calc.verify_with_sklearn(vectors)
    assert np.allclose(np.array(matrix), sklearn_mat, atol=1e-12)


def test_unique_pairs_no_self_and_no_cross_article_comparison():
    calc = CosineSimilarityCalculator()

    art_a = {
        "article_id": "A",
        "sentences": [
            {"article_id": "A", "sentence_id": "A_0", "sentence_index": 0, "original_sentence": "S0", "tfidf_vector": [1.0, 0.0], "vector_norm": 1.0},
            {"article_id": "A", "sentence_id": "A_1", "sentence_index": 1, "original_sentence": "S1", "tfidf_vector": [0.6, 0.8], "vector_norm": 1.0},
            {"article_id": "A", "sentence_id": "A_2", "sentence_index": 2, "original_sentence": "S2", "tfidf_vector": [0.0, 1.0], "vector_norm": 1.0},
        ],
    }
    art_b = {
        "article_id": "B",
        "sentences": [
            {"article_id": "B", "sentence_id": "B_0", "sentence_index": 0, "original_sentence": "T0", "tfidf_vector": [1.0, 0.0], "vector_norm": 1.0},
            {"article_id": "B", "sentence_id": "B_1", "sentence_index": 1, "original_sentence": "T1", "tfidf_vector": [0.0, 1.0], "vector_norm": 1.0},
        ],
    }

    batch = calc.calculate_batch_similarity([art_a, art_b])
    res_a, res_b = batch["articles"]

    assert res_a["pair_count"] == 3 * 2 // 2 == 3
    assert res_b["pair_count"] == 2 * 1 // 2 == 1
    assert [(p["sentence_index_1"], p["sentence_index_2"]) for p in res_a["pairs"]] == [(0, 1), (0, 2), (1, 2)]

    for pair in res_a["pairs"]:
        assert pair["sentence_index_1"] < pair["sentence_index_2"]
        assert pair["article_id"] == "A"
    for pair in res_b["pairs"]:
        assert pair["article_id"] == "B"

    with pytest.raises(ValueError, match="lintas artikel"):
        calc.calculate_pair_similarity(art_a["sentences"][0], art_b["sentences"][0])

    with pytest.raises(ValueError, match="dirinya sendiri"):
        calc.calculate_pair_similarity(art_a["sentences"][0], art_a["sentences"][0])


def test_save_similarity_to_json_and_database_mapping(tmp_path):
    calc = CosineSimilarityCalculator(processed_dir=tmp_path)
    batch = calc.calculate_batch_similarity(
        [
            {
                "article_id": "55",
                "url": "https://kesehatan.liputan6.com/info-sehat/read/55/uji",
                "title": "Uji Similarity",
                "sentences": [
                    {"article_id": "55", "sentence_id": "55_0", "sentence_index": 0, "original_sentence": "A.", "tfidf_vector": [0.8, 0.6], "vector_norm": 1.0},
                    {"article_id": "55", "sentence_id": "55_1", "sentence_index": 1, "original_sentence": "B.", "tfidf_vector": [0.6, 0.8], "vector_norm": 1.0},
                ],
            }
        ]
    )
    out_file = tmp_path / "similarity_scores.json"
    saved = calc.save_similarity_to_json(batch, output_path=out_file)
    assert saved == out_file

    loaded = json.loads(out_file.read_text(encoding="utf-8"))
    assert loaded["statistics"]["total_pairs"] == 1
    assert loaded["articles"][0]["pairs"][0]["similarity_score"] == pytest.approx(0.96)

    mock_repo = MagicMock()
    mock_repo.insert_similarity_scores.return_value = [801]
    ids = CosineSimilarityCalculator.save_article_similarity_to_database(
        repository=mock_repo,
        run_id=4,
        sentence_id_map={0: 201, 1: 202},
        article_similarity=loaded["articles"][0],
        similarity_threshold=0.2,
    )
    assert ids == [801]
    mock_repo.insert_similarity_scores.assert_called_once_with(
        run_id=4,
        scores=[
            {
                "sentence_a_id": 201,
                "sentence_b_id": 202,
                "cosine_similarity": pytest.approx(0.96),
                "is_retained": True,
            }
        ],
    )


def test_ten_actual_articles_similarity_consistency():
    source_path = Path("data/processed/sentence_vectors.json")
    assert source_path.exists()

    payload = json.loads(source_path.read_text(encoding="utf-8"))
    calc = CosineSimilarityCalculator()
    batch = calc.calculate_batch_similarity(payload["articles"])

    assert batch["statistics"]["articles_processed"] == 10
    assert batch["statistics"]["total_sentences"] == 261
    assert batch["statistics"]["total_pairs"] == 3522

    for art_sim, art_vec in zip(batch["articles"], payload["articles"]):
        n = art_sim["sentence_count"]
        assert art_sim["pair_count"] == n * (n - 1) // 2
        seen_pairs = set()
        for pair in art_sim["pairs"]:
            i1, i2 = pair["sentence_index_1"], pair["sentence_index_2"]
            assert i1 < i2
            assert (i1, i2) not in seen_pairs
            seen_pairs.add((i1, i2))
            assert 0.0 <= pair["similarity_score"] <= 1.0
            assert math.isfinite(pair["similarity_score"])

        sklearn_mat = calc.verify_with_sklearn([s["tfidf_vector"] for s in art_vec["sentences"]])
        assert np.allclose(np.array(art_sim["similarity_matrix"]), sklearn_mat, atol=1e-12)
