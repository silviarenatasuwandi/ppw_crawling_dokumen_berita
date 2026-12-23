"""Pengujian unit untuk modul segmentasi kalimat bahasa Indonesia (src/preprocessing/sentence_splitter.py)."""

import json
from unittest.mock import MagicMock

from src.preprocessing.preprocessor import TextPreprocessor
from src.preprocessing.sentence_splitter import (
    SentenceSplitter,
    clean_sentence,
    save_sentences_to_json,
    segment_article,
    segment_batch,
    split_sentences,
    validate_sentences,
)


def test_split_two_simple_sentences_and_paragraphs():
    text = (
        "Obesitas masih menjadi persoalan serius. Deteksi dini sangat diperlukan.\n\n"
        "Pemeriksaan rutin membantu pasien memahami kondisi tubuh."
    )
    result = split_sentences(text)
    assert result == [
        "Obesitas masih menjadi persoalan serius.",
        "Deteksi dini sangat diperlukan.",
        "Pemeriksaan rutin membantu pasien memahami kondisi tubuh.",
    ]


def test_abbreviations_titles_decimals_and_dates_not_split():
    text = (
        "Prof. Dr. Budi Santoso, S.Kom., M.Kes. meneliti data pasien pada 17.12.2026 di RS. Harapan. "
        "Prevalensi meningkat 23.4 persen, dkk. melaporkan hasil pada 14 Desember 2026."
    )
    result = split_sentences(text)
    assert len(result) == 2
    assert result[0].startswith("Prof. Dr. Budi Santoso, S.Kom., M.Kes.")
    assert "17.12.2026" in result[0]
    assert "23.4 persen, dkk." in result[1]


def test_question_exclamation_quotes_and_parentheses():
    text = (
        'Apakah Anda sering kurang tidur? Segera perbaiki pola istirahat! '
        '"Tidur cukup menjaga imun," kata dr. Sari (Sp.PD.). '
        'Kondisi ini perlu dipantau secara berkala (lihat pedoman Kemenkes).'
    )
    result = split_sentences(text)
    assert result == [
        "Apakah Anda sering kurang tidur?",
        "Segera perbaiki pola istirahat!",
        '"Tidur cukup menjaga imun," kata dr. Sari (Sp.PD.).',
        "Kondisi ini perlu dipantau secara berkala (lihat pedoman Kemenkes).",
    ]


def test_short_valid_sentences_preserved_and_empty_or_duplicate_handled():
    assert split_sentences("") == []
    assert split_sentences("   \n\n  ") == []
    assert split_sentences(None) == []

    raw = ["Batuk.", "   ", "...", "1. Selena Gomez", "Batuk.", "Hidung tersumbat."]
    validated = validate_sentences(raw, deduplicate=True)
    assert validated == ["Batuk.", "1. Selena Gomez", "Hidung tersumbat."]


def test_segment_article_order_original_preservation_and_token_traceability():
    raw_content = (
        "Liputan6.com, Jakarta - Kadar gula darah tinggi tidak boleh diabaikan. "
        "Pemeriksaan rutin membantu deteksi dini diabetes."
    )
    preprocessor = TextPreprocessor()
    preprocessed = preprocessor.preprocess_article(
        {
            "article_id": 9001,
            "url": "https://kesehatan.liputan6.com/info-sehat/read/9001/uji-kalimat",
            "title": "Uji Segmentasi",
            "content": raw_content,
        }
    )

    segmented = segment_article(preprocessed)
    assert segmented["article_id"] == 9001
    assert segmented["sentence_count"] == 2

    s0, s1 = segmented["sentences"]
    assert s0["sentence_index"] == 0
    assert s1["sentence_index"] == 1
    assert s0["sentence_id"] == "9001_0"
    assert s1["sentence_id"] == "9001_1"

    # Teks asli terjaga utuh
    assert s0["original_sentence"] == "Liputan6.com, Jakarta - Kadar gula darah tinggi tidak boleh diabaikan."
    assert s1["original_sentence"] == "Pemeriksaan rutin membantu deteksi dini diabetes."

    # Kesesuaian token kalimat dengan aturan preprocessing Tahap 5
    assert s0["cleaned_sentence"] == clean_sentence(s0["original_sentence"])
    assert "tinggi" in s0["filtered_tokens"]
    assert "tidak" in s0["filtered_tokens"]
    assert "abai" in s0["stemmed_tokens"]
    assert s0["word_count"] == len(s0["tokens"])


def test_segment_batch_isolates_articles_deduplicates_and_saves_json(tmp_path):
    articles = [
        {
            "article_id": "101",
            "url": "https://kesehatan.liputan6.com/info-sehat/read/101/satu",
            "title": "Artikel 1",
            "original_content": "Kalimat satu artikel A. Kalimat dua artikel A.",
        },
        {
            "article_id": "101",
            "url": "https://kesehatan.liputan6.com/info-sehat/read/101/satu",
            "title": "Artikel 1 Duplikat",
            "original_content": "Seharusnya dilewati karena duplikat.",
        },
        {
            "article_id": "102",
            "url": "https://kesehatan.liputan6.com/psikologi/read/102/dua",
            "title": "Artikel 2",
            "original_content": "Kalimat satu artikel B!",
        },
    ]

    result = segment_batch(articles)
    stats = result["statistics"]
    assert stats["articles_processed"] == 2
    assert stats["duplicate_articles_skipped"] == 1
    assert stats["total_sentences"] == 3
    assert stats["failed_sentences_count"] == 0

    art_a, art_b = result["articles"]
    assert all(s["article_id"] == "101" for s in art_a["sentences"])
    assert all(s["article_id"] == "102" for s in art_b["sentences"])

    out_file = tmp_path / "article_sentences.json"
    save_sentences_to_json(result, output_path=out_file)
    loaded = json.loads(out_file.read_text(encoding="utf-8"))
    assert loaded["statistics"]["total_sentences"] == 3
    assert len(loaded["articles"]) == 2


def test_save_article_to_database_maps_to_repository_schema():
    mock_repo = MagicMock()
    mock_repo.insert_article_sentences.return_value = [11, 12]
    sentences = [
        {
            "sentence_index": 0,
            "original_sentence": "Kalimat pertama.",
            "cleaned_sentence": "kalimat pertama",
            "stemmed_tokens": ["kalimat", "pertama"],
        },
        {
            "sentence_index": 1,
            "original_sentence": "Kalimat kedua.",
            "cleaned_sentence": "kalimat kedua",
            "stemmed_tokens": ["kalimat", "kedua"],
        },
    ]

    ids = SentenceSplitter.save_article_to_database(
        repository=mock_repo,
        run_id=5,
        db_article_id=10,
        sentences=sentences,
    )

    assert ids == [11, 12]
    mock_repo.insert_article_sentences.assert_called_once_with(
        run_id=5,
        article_id=10,
        sentences=[
            {
                "sentence_order": 1,
                "original_sentence": "Kalimat pertama.",
                "cleaned_sentence": "kalimat pertama",
                "tokens": ["kalimat", "pertama"],
            },
            {
                "sentence_order": 2,
                "original_sentence": "Kalimat kedua.",
                "cleaned_sentence": "kalimat kedua",
                "tokens": ["kalimat", "kedua"],
            },
        ],
    )
