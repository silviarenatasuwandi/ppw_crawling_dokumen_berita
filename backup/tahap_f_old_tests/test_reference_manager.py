"""Pengujian unit untuk modul pengelolaan Human Reference Summary (src/summarization/reference_manager.py)."""

import json
from pathlib import Path

import pytest

from src.summarization.reference_manager import ReferenceSummaryManager


def _sample_sources():
    return [
        {
            "article_id": "101",
            "title": "Artikel Kesehatan 1",
            "url": "https://kesehatan.liputan6.com/info-sehat/read/101/satu",
            "content": "Paragraf pertama artikel satu. Paragraf kedua artikel satu.",
        },
        {
            "article_id": "102",
            "title": "Artikel Kesehatan 2",
            "url": "https://kesehatan.liputan6.com/psikologi/read/102/dua",
            "content": "Isi artikel dua.",
        },
        {
            "article_id": "103",
            "title": "Artikel Kesehatan 3",
            "url": "https://kesehatan.liputan6.com/info-sehat/read/103/tiga",
            "content": "Isi artikel tiga.",
        },
        {
            "article_id": "104",
            "title": "Artikel Kesehatan 4",
            "url": "https://kesehatan.liputan6.com/info-sehat/read/104/empat",
            "content": "Isi artikel empat.",
        },
        {
            "article_id": "105",
            "title": "Artikel Kesehatan 5",
            "url": "https://kesehatan.liputan6.com/relationship/read/105/lima",
            "content": "Isi artikel lima.",
        },
    ]


def test_create_template_and_save_json_defaults(tmp_path):
    mgr = ReferenceSummaryManager(extracted_dir=tmp_path, reference_dir=tmp_path)
    sources = _sample_sources()
    payload = mgr.create_template_payload(sources)

    assert len(payload["references"]) == 5
    for entry in payload["references"]:
        assert entry["reference_summary"] == ""
        assert entry["reference_sentence_count"] == 0
        assert entry["annotator"] == ""
        assert entry["annotation_status"] == "pending"
        assert entry["notes"] == ""

    out_path = mgr.save_template(payload, output_path=tmp_path / "ref.json")
    loaded = json.loads(out_path.read_text(encoding="utf-8"))
    validation = mgr.validate_references(loaded, source_articles=sources, expected_count=5)
    assert validation["total_articles"] == 5
    assert validation["status_counts"] == {"pending": 5, "reviewed": 0, "approved": 0}
    assert validation["ready_for_rouge"] is False


def test_actual_generated_template_has_five_pending_articles():
    template_path = Path("data/reference/reference_summaries_template.json")
    extracted_path = Path("data/extracted/extracted_articles.json")
    md_path = Path("reports/TEMPLATE_REFERENCE_SUMMARY.md")

    assert template_path.exists()
    assert extracted_path.exists()
    assert md_path.exists()

    mgr = ReferenceSummaryManager()
    sources = mgr.load_source_articles(extracted_path)
    payload = json.loads(template_path.read_text(encoding="utf-8"))

    validation = mgr.validate_references(
        payload,
        source_articles=sources,
        expected_count=5,
        require_non_empty=True,
    )
    assert validation["total_articles"] == 5
    assert validation["filled_count"] == 5
    assert validation["status_counts"] == {"pending": 5, "reviewed": 0, "approved": 0}
    assert validation["ready_for_rouge"] is False

    # Pastikan seluruh 5 artikel terisi tepat 5 kalimat, annotator kosong, dan terpisah dari summaries.json
    summaries_data = json.loads(Path("data/output/summaries.json").read_text(encoding="utf-8"))
    system_summaries = {str(s["article_id"]): s["summary_text"] for s in summaries_data["summaries"]}

    for entry in payload["references"]:
        assert entry["reference_summary"].strip() != ""
        assert entry["reference_sentence_count"] == 5
        assert entry["annotator"] == ""
        assert entry["annotation_status"] == "pending"
        assert entry["reference_summary"] != system_summaries[entry["article_id"]]

    # Belum ada reference yang disetujui -> harus ditolak jika diminta sebagai gold reference final
    with pytest.raises(ValueError, match="belum disetujui"):
        mgr.get_approved_references(payload, require_all=True)


def test_validation_rejects_invalid_id_duplicates_status_and_empty_reviewed():
    mgr = ReferenceSummaryManager()
    sources = _sample_sources()
    base = mgr.create_template_payload(sources)

    # 1. ID duplikat
    dup_payload = json.loads(json.dumps(base))
    dup_payload["references"][1]["article_id"] = "101"
    with pytest.raises(ValueError, match="Duplikasi article_id"):
        mgr.validate_references(dup_payload, source_articles=sources, expected_count=5)

    # 2. ID tidak cocok dengan sumber
    bad_id = json.loads(json.dumps(base))
    bad_id["references"][0]["article_id"] = "999"
    with pytest.raises(ValueError, match="tidak ditemukan pada artikel sumber"):
        mgr.validate_references(bad_id, source_articles=sources, expected_count=5)

    # 3. Status anotasi tidak valid
    bad_status = json.loads(json.dumps(base))
    bad_status["references"][0]["annotation_status"] = "draft"
    with pytest.raises(ValueError, match="annotation_status tidak valid"):
        mgr.validate_references(bad_status, source_articles=sources, expected_count=5)

    # 4. Status reviewed/approved dengan reference_summary kosong
    empty_reviewed = json.loads(json.dumps(base))
    empty_reviewed["references"][0]["annotation_status"] = "approved"
    empty_reviewed["references"][0]["reference_summary"] = "   "
    with pytest.raises(ValueError, match="masih kosong"):
        mgr.validate_references(empty_reviewed, source_articles=sources, expected_count=5)

    # 5. Jumlah kalimat tidak sesuai isi
    wrong_count = json.loads(json.dumps(base))
    wrong_count["references"][0]["annotation_status"] = "reviewed"
    wrong_count["references"][0]["reference_summary"] = "Kalimat satu. Kalimat dua."
    wrong_count["references"][0]["reference_sentence_count"] = 1
    with pytest.raises(ValueError, match="Jumlah kalimat tidak sesuai"):
        mgr.validate_references(wrong_count, source_articles=sources, expected_count=5)


    # 6. require_non_empty=True menolak reference kosong walau berstatus pending
    with pytest.raises(ValueError, match="masih kosong"):
        mgr.validate_references(base, source_articles=sources, expected_count=5, require_non_empty=True)


def test_update_annotation_preserves_other_articles_and_enforces_approval(tmp_path):
    mgr = ReferenceSummaryManager(extracted_dir=tmp_path, reference_dir=tmp_path)
    sources = _sample_sources()
    payload = mgr.create_template_payload(sources)
    ref_file = mgr.save_template(payload, output_path=tmp_path / "ref.json")

    updated = mgr.update_annotation(
        template_path=ref_file,
        article_id="102",
        reference_summary="Ringkasan manusia kalimat pertama. Ringkasan manusia kalimat kedua.",
        annotator="Peneliti A",
        annotation_status="reviewed",
        notes="Sudah mencakup topik utama.",
    )
    assert updated["reference_sentence_count"] == 2
    assert updated["annotation_status"] == "reviewed"

    loaded = json.loads(ref_file.read_text(encoding="utf-8"))
    assert len(loaded["references"]) == 5
    assert loaded["status_counts"] == {"total": 5, "pending": 4, "reviewed": 1, "approved": 0}
    assert loaded["references"][0]["annotation_status"] == "pending"
    assert loaded["references"][1]["annotator"] == "Peneliti A"

    # Status 'reviewed' belum boleh dianggap final apabila require_all=True
    assert mgr.get_approved_references(loaded, require_all=False) == []
    with pytest.raises(ValueError, match="belum disetujui"):
        mgr.get_approved_references(loaded, require_all=True)

    # Kosong saat status approved -> harus ditolak
    with pytest.raises(ValueError, match="tidak boleh kosong"):
        mgr.update_annotation(
            template_path=ref_file,
            article_id="102",
            reference_summary="",
            annotator="Peneliti A",
            annotation_status="approved",
        )
