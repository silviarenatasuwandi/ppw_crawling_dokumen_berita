"""Pengujian unit untuk modul ekstraksi kalimat penting dan ringkasan (src/summarization)."""

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from config import MIN_SUMMARY_SENTENCES, SUMMARY_RATIO
from src.summarization.sentence_extractor import SentenceExtractor


def _sample_pagerank_article(num_sentences=10):
    # Buat skor PageRank menurun terbalik agar urutan seleksi != urutan kemunculan asli
    ranked = []
    for idx in range(num_sentences):
        score = (idx + 1) / (num_sentences * (num_sentences + 1) / 2)
        ranked.append(
            {
                "article_id": "200",
                "sentence_id": f"200_{idx}",
                "sentence_index": idx,
                "original_sentence": f"Kalimat ke-{idx} tentang kesehatan.",
                "pagerank_score": score,
            }
        )
    ranked.sort(key=lambda s: (-s["pagerank_score"], s["sentence_index"]))
    for rpos, item in enumerate(ranked, start=1):
        item["rank"] = rpos

    return {
        "article_id": "200",
        "title": "Artikel Uji Ringkasan",
        "url": "https://kesehatan.liputan6.com/info-sehat/read/200/uji",
        "ranked_sentences": ranked,
    }


def test_calculate_summary_sentence_count_ratio_ceil_and_minimum():
    ext = SentenceExtractor(summary_ratio=SUMMARY_RATIO, min_sentences=MIN_SUMMARY_SENTENCES)

    assert SUMMARY_RATIO == pytest.approx(0.20)
    assert MIN_SUMMARY_SENTENCES == 3

    # Pembulatan ke atas (ceil)
    assert ext.calculate_summary_sentence_count(29) == 6
    assert ext.calculate_summary_sentence_count(55) == 11
    assert ext.calculate_summary_sentence_count(45) == 9
    assert ext.calculate_summary_sentence_count(54) == 11
    assert ext.calculate_summary_sentence_count(44) == 9

    # Penerapan minimum 3 kalimat (10 * 0.20 = 2 -> menjadi 3)
    assert ext.calculate_summary_sentence_count(10) == 3
    assert ext.calculate_summary_sentence_count(5) == 3
    assert ext.calculate_summary_sentence_count(3) == 3

    # Artikel < 3 kalimat -> pakai seluruh kalimat yang ada
    assert ext.calculate_summary_sentence_count(2) == 2
    assert ext.calculate_summary_sentence_count(1) == 1
    assert ext.calculate_summary_sentence_count(0) == 0


def test_select_top_sentences_restores_original_order_and_joins_text():
    source = _sample_pagerank_article(10)
    ext = SentenceExtractor(summary_ratio=0.20, min_sentences=3)

    summary = ext.summarize_article(source)
    # Top 3 skor ada pada sentence_index 9, 8, 7; setelah diurutkan ulang harus menjadi [7, 8, 9]
    assert summary["summary_sentence_count"] == 3
    assert summary["selected_sentence_indices"] == [7, 8, 9]
    assert summary["summary_text"] == (
        "Kalimat ke-7 tentang kesehatan. "
        "Kalimat ke-8 tentang kesehatan. "
        "Kalimat ke-9 tentang kesehatan."
    )
    assert all(summary["validation"].values())


def test_handles_short_article_fewer_than_three_sentences():
    source = _sample_pagerank_article(2)
    ext = SentenceExtractor(summary_ratio=0.20, min_sentences=3)

    summary = ext.summarize_article(source)
    assert summary["total_sentences"] == 2
    assert summary["summary_sentence_count"] == 2
    assert summary["selected_sentence_indices"] == [0, 1]
    assert all(summary["validation"].values())


def test_select_top_sentences_avoids_duplicates_and_empty_sentences():
    ext = SentenceExtractor(summary_ratio=0.5, min_sentences=2)
    ranked = [
        {"article_id": "1", "sentence_id": "1_0", "sentence_index": 0, "original_sentence": "   ", "pagerank_score": 0.5, "rank": 1},
        {"article_id": "1", "sentence_id": "1_1", "sentence_index": 1, "original_sentence": "Kalimat valid satu.", "pagerank_score": 0.3, "rank": 2},
        {"article_id": "1", "sentence_id": "1_1", "sentence_index": 1, "original_sentence": "Kalimat valid satu.", "pagerank_score": 0.2, "rank": 3},
        {"article_id": "1", "sentence_id": "1_2", "sentence_index": 2, "original_sentence": "Kalimat valid dua.", "pagerank_score": 0.1, "rank": 4},
    ]

    selected = ext.select_top_sentences(ranked, count=2)
    assert len(selected) == 2
    assert [s["sentence_id"] for s in selected] == ["1_1", "1_2"]


def test_validate_summary_detects_tampering_or_mismatch():
    source = _sample_pagerank_article(10)
    ext = SentenceExtractor(summary_ratio=0.20, min_sentences=3)
    valid_summary = ext.summarize_article(source)

    # Manipulasi teks kalimat -> harus ditolak
    tampered_text = json.loads(json.dumps(valid_summary))
    tampered_text["selected_sentences"][0]["original_sentence"] = "Kalimat palsu buatan."
    with pytest.raises(ValueError, match="berbeda dari artikel sumber"):
        ext.validate_summary(source, tampered_text)

    # Manipulasi sentence_id -> harus ditolak
    tampered_id = json.loads(json.dumps(valid_summary))
    tampered_id["selected_sentences"][0]["sentence_id"] = "999_0"
    with pytest.raises(ValueError, match="sentence_id tidak valid"):
        ext.validate_summary(source, tampered_id)

    # Manipulasi skor PageRank -> harus ditolak
    tampered_score = json.loads(json.dumps(valid_summary))
    tampered_score["selected_sentences"][0]["pagerank_score"] = 0.999
    with pytest.raises(ValueError, match="Skor PageRank"):
        ext.validate_summary(source, tampered_score)

    # Manipulasi jumlah kalimat -> harus ditolak
    tampered_count = json.loads(json.dumps(valid_summary))
    tampered_count["selected_sentences"] = tampered_count["selected_sentences"][:2]
    with pytest.raises(ValueError, match="Jumlah kalimat ringkasan"):
        ext.validate_summary(source, tampered_count)


def test_save_json_and_database_mock_integration(tmp_path):
    source = _sample_pagerank_article(10)
    ext = SentenceExtractor(summary_ratio=0.20, min_sentences=3, output_dir=tmp_path)
    batch = ext.summarize_all_articles([source])

    out_file = tmp_path / "summaries.json"
    saved = ext.save_summaries(batch, output_path=out_file)
    assert saved == out_file

    loaded = json.loads(out_file.read_text(encoding="utf-8"))
    assert loaded["statistics"]["articles_summarized"] == 1
    assert loaded["statistics"]["all_articles_validated"] is True

    mock_repo = MagicMock()
    mock_repo.insert_summary.return_value = 701
    sentence_id_map = {idx: 1000 + idx for idx in range(10)}
    summary_id = SentenceExtractor.save_article_summary_to_database(
        repository=mock_repo,
        run_id=12,
        db_article_id=55,
        sentence_id_map=sentence_id_map,
        article_summary=loaded["summaries"][0],
    )
    assert summary_id == 701
    mock_repo.insert_summary.assert_called_once()
    kwargs = mock_repo.insert_summary.call_args.kwargs
    assert kwargs["selected_sentence_ids"] == [1007, 1008, 1009]
    assert kwargs["original_sentence_count"] == 10
    assert kwargs["summary_sentence_count"] == 3


def test_ten_actual_articles_summarization_consistency():
    pagerank_path = Path("data/processed/pagerank_scores.json")
    assert pagerank_path.exists()

    payload = json.loads(pagerank_path.read_text(encoding="utf-8"))
    ext = SentenceExtractor(summary_ratio=0.20, min_sentences=3)
    result = ext.summarize_all_articles(payload["articles"])

    stats = result["statistics"]
    assert stats["articles_summarized"] == 10
    assert stats["total_source_sentences"] == 261
    assert stats["total_summary_sentences"] == 55
    assert stats["all_articles_validated"] is True

    expected_counts = {
        "1": 7,
        "2": 5,
        "3": 8,
        "4": 4,
        "5": 5,
        "6": 4,
        "7": 6,
        "8": 4,
        "9": 7,
        "10": 5,
    }
    for src_art, sm in zip(payload["articles"], result["summaries"]):
        aid = str(sm["article_id"])
        assert sm["summary_sentence_count"] == expected_counts[aid]
        assert sm["selected_sentence_indices"] == sorted(sm["selected_sentence_indices"])
        assert all(sm["validation"].values())
        assert ext.validate_summary(src_art, sm)
