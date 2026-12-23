"""Pengujian unit deterministik untuk modul preprocessing bahasa Indonesia (src/preprocessing)."""

import json
from unittest.mock import MagicMock

from src.preprocessing.cleaning import (
    clean_text,
    normalize_whitespace,
    remove_html_and_entities,
    remove_urls,
)
from src.preprocessing.preprocessor import TextPreprocessor
from src.preprocessing.stopwords import (
    HEALTH_PRESERVED_WORDS,
    get_indonesian_stopwords,
    remove_stopwords,
)
from src.preprocessing.tokenization import (
    stem_token,
    stem_tokens,
    stem_tokens_with_trace,
    tokenize_words,
)


def test_cleaning_case_folding_url_html_and_whitespace():
    raw = (
        "  <p>Obesitas &amp; Diabetes</p>   MENINGKAT di Indonesia! "
        "Info: https://kesehatan.liputan6.com/read/123 dan www.contoh.id \n\n\n"
        "Cek   angka   23,4% pada   2024? ★  "
    )
    assert remove_html_and_entities("<p>Obesitas &amp; Diabetes</p>").strip() == "Obesitas & Diabetes"
    assert "https://" not in remove_urls(raw)
    assert "www." not in remove_urls(raw)
    assert normalize_whitespace("kata   satu\n\n\n\nkata  dua") == "kata satu\n\nkata dua"

    cleaned = clean_text(raw, lowercase=True)
    assert cleaned == "obesitas diabetes meningkat di indonesia! info: dan\n\ncek angka 23,4% pada 2024?"
    # Tanda baca pemisah kalimat tetap dipertahankan untuk tahap sentence segmentation
    assert "!" in cleaned
    assert "?" in cleaned
    assert "23,4%" in cleaned


def test_tokenization_consistency_and_numbers():
    text = "prevalensi obesitas mencapai 23,4 persen pada 2024, dan risiko diabetes meningkat!"
    tokens = tokenize_words(text)

    assert tokens == [
        "prevalensi",
        "obesitas",
        "mencapai",
        "23,4",
        "persen",
        "pada",
        "2024",
        "dan",
        "risiko",
        "diabetes",
        "meningkat",
    ]
    assert all(tok != "" for tok in tokens)
    assert tokenize_words("") == []
    assert tokenize_words(None) == []


def test_stopword_removal_preserves_health_terms():
    stopwords = get_indonesian_stopwords()
    for preserved in ("tidak", "tinggi", "kurang", "belum"):
        assert preserved in HEALTH_PRESERVED_WORDS
        assert preserved not in stopwords

    tokens = ["gula", "darah", "yang", "tinggi", "tidak", "boleh", "diabaikan", "oleh", "pasien"]
    filtered = remove_stopwords(tokens, stopwords=stopwords)

    assert "yang" not in filtered
    assert "oleh" not in filtered
    assert "tinggi" in filtered
    assert "tidak" in filtered
    assert "pasien" in filtered


def test_stemming_sastrawi_and_error_resilience():
    stemmed = stem_tokens(["meningkatkan", "pemeriksaan", "berkelanjutan", "2024"])
    assert stemmed == ["tingkat", "periksa", "lanjut", "2024"]

    stems, trace = stem_tokens_with_trace(["meningkatkan", "kesehatan"])
    assert stems == ["tingkat", "sehat"]
    assert trace == [
        {"original": "meningkatkan", "stemmed": "tingkat"},
        {"original": "kesehatan", "stemmed": "sehat"},
    ]

    failing_stemmer = MagicMock()
    failing_stemmer.stem.side_effect = RuntimeError("Stemmer error")
    assert stem_token("pemeriksaan", stemmer=failing_stemmer) == "pemeriksaan"


def test_pipeline_order_preserves_original_and_handles_health_terms():
    article = {
        "article_id": 8355494,
        "url": "https://kesehatan.liputan6.com/info-sehat/read/8355494/uji",
        "title": "Uji Kesehatan",
        "content": (
            "<p>Tekanan darah tinggi dan kadar gula darah 23,4 mg/dL tidak boleh diabaikan.</p>\n\n"
            "Pemeriksaan rutin membantu deteksi dini diabetes! Info: https://contoh.id"
        ),
    }
    original_snapshot = dict(article)

    preprocessor = TextPreprocessor()
    result = preprocessor.preprocess_article(article)

    # Konten dan kamus asli tidak dimutasi
    assert article == original_snapshot
    assert result["original_content"] == original_snapshot["content"]
    assert result["article_id"] == 8355494
    assert result["url"] == article["url"]
    assert result["title"] == article["title"]

    # Tanda baca pemisah kalimat terjaga di cleaned_content
    assert "." in result["cleaned_content"]
    assert "!" in result["cleaned_content"]
    assert "https://" not in result["cleaned_content"]

    # Urutan pipeline: tokens -> filtered_tokens -> stemmed_tokens -> processed_text
    assert result["word_count_before"] == len(result["tokens"])
    assert result["word_count_after"] == len(result["stemmed_tokens"])
    assert result["word_count_after"] <= result["word_count_before"]
    assert "tinggi" in result["filtered_tokens"]
    assert "tidak" in result["filtered_tokens"]
    assert "23,4" in result["stemmed_tokens"]
    assert "diabetes" in result["stemmed_tokens"]
    assert result["processed_text"] == " ".join(result["stemmed_tokens"])


def test_empty_content_article_handled_gracefully():
    preprocessor = TextPreprocessor()
    for empty_val in ("", "   ", None):
        res = preprocessor.preprocess_article(
            {"url": "https://kesehatan.liputan6.com/read/1/kosong", "title": "Kosong", "content": empty_val}
        )
        assert res["status"] == "empty_content"
        assert res["cleaned_content"] == ""
        assert res["tokens"] == []
        assert res["filtered_tokens"] == []
        assert res["stemmed_tokens"] == []
        assert res["processed_text"] == ""
        assert res["word_count_before"] == 0
        assert res["word_count_after"] == 0


def test_batch_deduplication_and_non_destructive_json_save(tmp_path):
    preprocessor = TextPreprocessor(processed_dir=tmp_path)
    out_file = tmp_path / "processed_articles.json"

    batch1 = preprocessor.preprocess_batch(
        [
            {
                "url": "https://kesehatan.liputan6.com/info-sehat/read/1/satu",
                "title": "Artikel Satu",
                "content": "Pemeriksaan kesehatan rutin sangat penting.",
            },
            {
                "url": "https://kesehatan.liputan6.com/info-sehat/read/1/satu",
                "title": "Artikel Satu Duplikat",
                "content": "Duplikat yang harus dilewati.",
            },
        ]
    )
    assert batch1["processed_count"] == 1
    assert batch1["duplicate_skipped"] == 1
    preprocessor.save_processed_to_json(batch1["articles"], output_path=out_file)

    batch2 = preprocessor.preprocess_batch(
        [
            {
                "url": "https://kesehatan.liputan6.com/psikologi/read/2/dua",
                "title": "Artikel Dua",
                "content": "Kesehatan mental perlu dijaga setiap hari.",
            }
        ]
    )
    preprocessor.save_processed_to_json(batch2["articles"], output_path=out_file)

    saved = json.loads(out_file.read_text(encoding="utf-8"))
    assert len(saved) == 2
    assert {item["url"] for item in saved} == {
        "https://kesehatan.liputan6.com/info-sehat/read/1/satu",
        "https://kesehatan.liputan6.com/psikologi/read/2/dua",
    }
