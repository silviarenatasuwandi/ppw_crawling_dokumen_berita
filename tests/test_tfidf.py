"""Pengujian unit untuk modul pembobotan vektor TF-IDF (src/vectorization/tfidf.py)."""

import json
import math
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest

from src.vectorization.tfidf import SentenceTfidfVectorizer


def test_calculate_tf_exact_values_and_empty_tokens():
    vec = SentenceTfidfVectorizer()
    vocab = ["diabetes", "obesitas", "sehat"]

    tf = vec.calculate_tf(["obesitas", "diabetes", "obesitas", "gula"], vocabulary=vocab)
    assert tf == pytest.approx([0.25, 0.5, 0.0])

    tf_empty = vec.calculate_tf([], vocabulary=vocab)
    assert tf_empty == [0.0, 0.0, 0.0]


def test_calculate_idf_formula():
    vec = SentenceTfidfVectorizer()
    docs = [
        ["obesitas", "diabetes"],
        ["obesitas", "sehat"],
        ["jantung", "sehat"],
    ]
    vocab, idf_values, df_map = vec.calculate_idf(docs)

    assert vocab == ["diabetes", "jantung", "obesitas", "sehat"]
    assert df_map == {"diabetes": 1, "jantung": 1, "obesitas": 2, "sehat": 2}

    # N=3: IDF(t) = ln((3 + 1) / (DF(t) + 1)) + 1
    expected_df1 = math.log(4 / 2) + 1.0
    expected_df2 = math.log(4 / 3) + 1.0
    assert idf_values == pytest.approx([expected_df1, expected_df1, expected_df2, expected_df2])


def test_calculate_tfidf_and_l2_normalization_matches_sklearn():
    docs = [
        ["obesitas", "diabetes", "obesitas"],
        ["obesitas", "sehat"],
        ["deteksi", "dini", "diabetes"],
    ]
    vec = SentenceTfidfVectorizer(norm="l2")
    results = vec.fit_transform(docs)
    sklearn_mat = SentenceTfidfVectorizer.verify_with_sklearn(docs)

    assert len(results) == 3
    for idx, res in enumerate(results):
        assert math.isclose(res["vector_norm"], 1.0, rel_tol=1e-12)
        assert np.allclose(res["tfidf_vector"], sklearn_mat[idx], atol=1e-12)


def test_unnormalized_tfidf_equals_tf_times_idf():
    docs = [
        ["gula", "darah", "tinggi"],
        ["darah", "normal"],
    ]
    vec = SentenceTfidfVectorizer(norm=None)
    results = vec.fit_transform(docs)
    r0 = results[0]
    expected_raw = [tf * idf for tf, idf in zip(r0["tf_values"], r0["idf_values"])]
    assert r0["tfidf_vector"] == pytest.approx(expected_raw)


def test_empty_sentence_vector_has_zero_norm_not_one():
    docs = [
        ["diabetes", "sehat"],
        [],
        ["obesitas"],
    ]
    vec = SentenceTfidfVectorizer(norm="l2")
    results = vec.fit_transform(docs)

    assert results[0]["vector_norm"] == pytest.approx(1.0)
    assert results[1]["tfidf_vector"] == [0.0, 0.0, 0.0]
    assert results[1]["vector_norm"] == 0.0
    assert results[1]["non_zero_features"] == []
    assert results[2]["vector_norm"] == pytest.approx(1.0)

    # Artikel yang seluruh kalimatnya kosong
    empty_article = SentenceTfidfVectorizer().vectorize_article(
        {
            "article_id": "empty_1",
            "sentences": [{"article_id": "empty_1", "sentence_id": "empty_1_0", "sentence_index": 0, "original_sentence": "...", "tokens": [], "stemmed_tokens": []}],
        }
    )
    assert empty_article["vocabulary_size"] == 0
    assert empty_article["sentences"][0]["tfidf_vector"] == []
    assert empty_article["sentences"][0]["vector_norm"] == 0.0


def test_single_sentence_and_multi_sentence_articles():
    vec = SentenceTfidfVectorizer(norm="l2")

    single = vec.vectorize_article(
        {
            "article_id": "single",
            "sentences": [
                {
                    "article_id": "single",
                    "sentence_id": "single_0",
                    "sentence_index": 0,
                    "original_sentence": "Kesehatan mental penting.",
                    "tokens": ["kesehatan", "mental", "penting"],
                    "stemmed_tokens": ["sehat", "mental", "penting"],
                }
            ],
        }
    )
    assert single["vocabulary_size"] == 3
    assert single["sentences"][0]["idf_values"] == pytest.approx([1.0, 1.0, 1.0])
    assert single["sentences"][0]["vector_norm"] == pytest.approx(1.0)

    multi = vec.vectorize_article(
        {
            "article_id": "multi",
            "sentences": [
                {
                    "article_id": "multi",
                    "sentence_id": "multi_0",
                    "sentence_index": 0,
                    "original_sentence": "Olahraga teratur menjaga jantung.",
                    "tokens": ["olahraga", "teratur", "menjaga", "jantung"],
                    "stemmed_tokens": ["olahraga", "atur", "jaga", "jantung"],
                },
                {
                    "article_id": "multi",
                    "sentence_id": "multi_1",
                    "sentence_index": 1,
                    "original_sentence": "Jantung sehat mendukung aktivitas.",
                    "tokens": ["jantung", "sehat", "mendukung", "aktivitas"],
                    "stemmed_tokens": ["jantung", "sehat", "dukung", "aktivitas"],
                },
            ],
        }
    )
    assert multi["sentence_count"] == 2
    assert multi["vector_dimension"] == multi["vocabulary_size"] == 7
    assert all(len(s["tfidf_vector"]) == 7 for s in multi["sentences"])


def test_vocabulary_isolation_and_identity_preservation_across_articles():
    art_a = {
        "article_id": "A",
        "url": "https://kesehatan.liputan6.com/info-sehat/read/1/a",
        "title": "Artikel A",
        "sentences": [
            {
                "article_id": "A",
                "sentence_id": "A_0",
                "sentence_index": 0,
                "original_sentence": "Diabetes perlu deteksi dini.",
                "tokens": ["diabetes", "perlu", "deteksi", "dini"],
                "stemmed_tokens": ["diabetes", "deteksi", "dini"],
            }
        ],
    }
    art_b = {
        "article_id": "B",
        "url": "https://kesehatan.liputan6.com/psikologi/read/2/b",
        "title": "Artikel B",
        "sentences": [
            {
                "article_id": "B",
                "sentence_id": "B_0",
                "sentence_index": 0,
                "original_sentence": "Gangguan bipolar memengaruhi emosi.",
                "tokens": ["gangguan", "bipolar", "memengaruhi", "emosi"],
                "stemmed_tokens": ["ganggu", "bipolar", "pengaruh", "emosi"],
            }
        ],
    }

    batch = SentenceTfidfVectorizer().vectorize_batch([art_a, art_b])
    res_a, res_b = batch["articles"]

    assert set(res_a["vocabulary"]).isdisjoint(set(res_b["vocabulary"]))
    assert res_a["sentences"][0]["article_id"] == "A"
    assert res_a["sentences"][0]["sentence_id"] == "A_0"
    assert res_b["sentences"][0]["article_id"] == "B"
    assert res_b["sentences"][0]["sentence_id"] == "B_0"


def test_nan_and_infinity_rejected():
    vec = SentenceTfidfVectorizer()
    with pytest.raises(ValueError, match="non-finite"):
        vec.calculate_tfidf([float("nan"), 0.5], [1.0, 1.0])
    with pytest.raises(ValueError, match="non-finite"):
        vec.calculate_tfidf([0.5, 0.5], [float("inf"), 1.0])


def test_save_vectors_to_json_and_database_mapping(tmp_path):
    vec = SentenceTfidfVectorizer(processed_dir=tmp_path)
    batch = vec.vectorize_batch(
        [
            {
                "article_id": "77",
                "url": "https://kesehatan.liputan6.com/info-sehat/read/77/uji",
                "title": "Uji JSON",
                "sentences": [
                    {
                        "article_id": "77",
                        "sentence_id": "77_0",
                        "sentence_index": 0,
                        "original_sentence": "Minum air putih cukup.",
                        "tokens": ["minum", "air", "putih", "cukup"],
                        "stemmed_tokens": ["minum", "air", "putih"],
                    }
                ],
            }
        ]
    )
    out_file = tmp_path / "sentence_vectors.json"
    saved_path = vec.save_vectors_to_json(batch, output_path=out_file)
    assert saved_path == out_file

    loaded = json.loads(out_file.read_text(encoding="utf-8"))
    assert loaded["statistics"]["articles_processed"] == 1
    assert loaded["articles"][0]["sentences"][0]["sentence_id"] == "77_0"

    mock_repo = MagicMock()
    mock_repo.insert_sentence_vectors.return_value = [501]
    ids = SentenceTfidfVectorizer.save_article_vectors_to_database(
        repository=mock_repo,
        run_id=9,
        sentence_id_map={0: 1001},
        vectorized_article=loaded["articles"][0],
    )
    assert ids == [501]
    mock_repo.insert_sentence_vectors.assert_called_once()


def test_vectorize_ten_actual_articles_consistency():
    source_path = Path("data/processed/article_sentences.json")
    assert source_path.exists()

    payload = json.loads(source_path.read_text(encoding="utf-8"))
    vec = SentenceTfidfVectorizer(norm="l2")
    result = vec.vectorize_batch(payload["articles"])

    stats = result["statistics"]
    assert stats["articles_processed"] == 10
    assert stats["total_sentences"] == 261
    assert stats["empty_vectors"] == 2
    assert stats["non_empty_vectors"] == 259

    for art in result["articles"]:
        dim = art["vector_dimension"]
        assert dim == len(art["vocabulary"])
        for idx, sent in enumerate(art["sentences"]):
            assert sent["sentence_index"] == idx
            assert sent["article_id"] == art["article_id"]
            assert len(sent["tfidf_vector"]) == dim
            assert len(sent["tf_values"]) == dim
            assert len(sent["idf_values"]) == dim
            if all(x == 0.0 for x in sent["tfidf_vector"]):
                assert math.isclose(sent["vector_norm"], 0.0, abs_tol=1e-12)
            else:
                assert math.isclose(sent["vector_norm"], 1.0, rel_tol=1e-12)
            assert all(math.isfinite(x) for x in sent["tfidf_vector"])
