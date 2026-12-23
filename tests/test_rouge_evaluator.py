"""Pengujian unit untuk modul evaluasi ROUGE-1, ROUGE-2, dan ROUGE-L (src/evaluation)."""

import csv
import hashlib
import json
from pathlib import Path

import pytest

from src.evaluation.rouge_evaluator import RougeEvaluator


def test_pairing_by_article_id_and_missing_cases():
    ev = RougeEvaluator()
    preds = [
        {"article_id": "2", "title": "Dua", "summary_text": "Kalimat dua.", "summary_sentence_count": 1},
        {"article_id": "1", "title": "Satu", "summary_text": "Kalimat satu.", "summary_sentence_count": 1},
    ]
    refs = [
        {"article_id": "1", "title": "Satu", "reference_summary": "Kalimat satu.", "reference_sentence_count": 1, "annotation_status": "approved"},
        {"article_id": "2", "title": "Dua", "reference_summary": "Kalimat dua.", "reference_sentence_count": 1, "annotation_status": "approved"},
    ]

    paired = ev.pair_articles(preds, refs)
    assert [p["article_id"] for p in paired] == ["1", "2"]

    # Artikel tanpa prediksi
    with pytest.raises(ValueError, match="tanpa ringkasan prediksi"):
        ev.pair_articles(preds[:1], refs)

    # Artikel tanpa referensi
    with pytest.raises(ValueError, match="tanpa human reference"):
        ev.pair_articles(preds, refs[:1])


def test_rouge_1_rouge_2_rouge_l_exact_synthetic_and_bounds():
    ev = RougeEvaluator()
    # Ref: "kesehatan mental itu penting" (4 unigram, 3 bigram)
    # Pred: "kesehatan mental sangat penting" (4 unigram, 3 bigram)
    # Unigram match: kesehatan, mental, penting -> 3/4 = 0.75 P, R, F1
    # Bigram match: (kesehatan, mental) -> 1/3 P, R, F1
    # LCS: kesehatan mental penting -> 3/4 = 0.75 P, R, F1
    scores = ev.score_pair("kesehatan mental itu penting", "kesehatan mental sangat penting")

    assert scores["rouge1"]["precision"] == pytest.approx(0.75)
    assert scores["rouge1"]["recall"] == pytest.approx(0.75)
    assert scores["rouge1"]["f1"] == pytest.approx(0.75)

    assert scores["rouge2"]["precision"] == pytest.approx(1 / 3)
    assert scores["rouge2"]["recall"] == pytest.approx(1 / 3)
    assert scores["rouge2"]["f1"] == pytest.approx(1 / 3)

    assert scores["rougeL"]["precision"] == pytest.approx(0.75)
    assert scores["rougeL"]["recall"] == pytest.approx(0.75)
    assert scores["rougeL"]["f1"] == pytest.approx(0.75)

    for metric_vals in scores.values():
        for val in metric_vals.values():
            assert 0.0 <= val <= 1.0


def test_empty_text_handling():
    ev = RougeEvaluator()
    for ref, pred in [("", "teks isi"), ("teks isi", ""), (None, "teks"), ("", None)]:
        scores = ev.score_pair(ref, pred)
        for metric in ("rouge1", "rouge2", "rougeL"):
            assert scores[metric] == {"precision": 0.0, "recall": 0.0, "f1": 0.0}


def test_macro_average_and_provisional_vs_final_status():
    ev = RougeEvaluator()
    preds = [
        {"article_id": "A", "title": "A", "summary_text": "kesehatan mental penting", "summary_sentence_count": 1},
        {"article_id": "B", "title": "B", "summary_text": "olahraga rutin sehat", "summary_sentence_count": 1},
    ]
    refs_pending = [
        {"article_id": "A", "title": "A", "reference_summary": "kesehatan mental penting", "reference_sentence_count": 1, "annotation_status": "pending"},
        {"article_id": "B", "title": "B", "reference_summary": "makan sayur sehat", "reference_sentence_count": 1, "annotation_status": "approved"},
    ]

    # Pending tidak boleh menghasilkan status final dan ditolak jika allow_provisional=False
    with pytest.raises(ValueError, match="belum 'approved'"):
        ev.evaluate(preds, refs_pending, allow_provisional=False)

    res_prov = ev.evaluate(preds, refs_pending, allow_provisional=True)
    assert res_prov["evaluation_status"] == "provisional"
    assert res_prov["is_final"] is False

    # A: exact match (1.0), B: 1/3 match (1/3) -> macro avg rouge1 F1 = (1.0 + 1/3) / 2 = 2/3
    assert res_prov["macro_average"]["rouge1"]["f1"] == pytest.approx((1.0 + 1 / 3) / 2)

    # Semua approved -> status final
    refs_approved = [dict(r, annotation_status="approved") for r in refs_pending]
    res_final = ev.evaluate(preds, refs_approved, allow_provisional=False)
    assert res_final["evaluation_status"] == "final"
    assert res_final["is_final"] is True

    # Deterministik saat diulang
    res_final_2 = ev.evaluate(preds, refs_approved, allow_provisional=False)
    assert res_final["macro_average"] == res_final_2["macro_average"]


def test_save_evaluation_outputs_json_and_csv(tmp_path):
    ev = RougeEvaluator(output_dir=tmp_path)
    res = ev.evaluate(
        system_summaries=[
            {"article_id": "1", "title": "Uji", "summary_text": "gula darah tinggi", "summary_sentence_count": 1}
        ],
        reference_summaries=[
            {"article_id": "1", "title": "Uji", "reference_summary": "gula darah normal", "reference_sentence_count": 1, "annotation_status": "pending"}
        ],
        allow_provisional=True,
    )
    files = ev.save_evaluation_outputs(res)
    assert Path(files["json_file"]).exists()
    assert Path(files["per_article_csv_file"]).exists()
    assert Path(files["summary_csv_file"]).exists()

    with open(files["per_article_csv_file"], encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
        assert len(rows) == 1
        assert rows[0]["evaluation_status"] == "provisional"

    with open(files["summary_csv_file"], encoding="utf-8", newline="") as fh:
        srows = list(csv.DictReader(fh))
        assert [r["metric"] for r in srows] == ["rouge1", "rouge2", "rougeL"]


def test_actual_ten_articles_evaluation_provisional_and_artifact_integrity():
    summaries_path = Path("data/output/summaries.json")
    ref_path = Path("data/reference/reference_summaries_template.json")
    eval_json = Path("data/output/rouge_evaluation.json")
    eval_article_csv = Path("data/output/rouge_evaluation_per_article.csv")
    eval_summary_csv = Path("data/output/rouge_evaluation_summary.csv")

    assert summaries_path.exists() and ref_path.exists()
    assert eval_json.exists() and eval_article_csv.exists() and eval_summary_csv.exists()

    # Pastikan artefak tidak berubah saat dievaluasi ulang
    before_sum_hash = hashlib.sha256(summaries_path.read_bytes()).hexdigest()
    before_ref_hash = hashlib.sha256(ref_path.read_bytes()).hexdigest()

    ev = RougeEvaluator()
    with pytest.raises(ValueError, match="kosong"):
        ev.evaluate_from_files(allow_provisional=True, save_outputs=False)

    after_sum_hash = hashlib.sha256(summaries_path.read_bytes()).hexdigest()
    after_ref_hash = hashlib.sha256(ref_path.read_bytes()).hexdigest()
    assert before_sum_hash == after_sum_hash
    assert before_ref_hash == after_ref_hash

    stored = json.loads(eval_json.read_text(encoding="utf-8"))
    assert stored["evaluation_status"] == "provisional"
    assert stored["is_final"] is False
    assert stored["article_count"] == 0
    assert stored["reference_status_summary"]["total"] == 10
