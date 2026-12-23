"""Pengujian end-to-end integrasi pipeline TextRank untuk artikel baru pada workspace terisolasi."""

import hashlib
import json
from pathlib import Path
import shutil

import pytest

from app import create_app
from src.crawler.url_collector import URLCollector
from src.extraction.article_extractor import ArticleExtractor
from src.ranking.pagerank import TextRankScorer


NEW_ARTICLE_URL_1 = (
    "https://kesehatan.liputan6.com/info-sehat/read/8359901/"
    "manfaat-jalan-kaki-rutin-untuk-kesehatan-jantung"
)
NEW_ARTICLE_HTML_1 = """<!DOCTYPE html>
<html lang="id">
<head>
  <meta property="og:type" content="article" />
  <meta property="og:url" content="https://kesehatan.liputan6.com/info-sehat/read/8359901/manfaat-jalan-kaki-rutin-untuk-kesehatan-jantung" />
  <meta name="adx:sections" content="kesehatan/info-sehat" />
  <meta property="article:published_time" content="2026-12-18T09:00:00+07:00" />
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "NewsArticle",
    "headline": "Manfaat Jalan Kaki Rutin untuk Kesehatan Jantung dan Pembuluh Darah",
    "datePublished": "2026-12-18T09:00:00+07:00",
    "author": [{"@type": "Person", "name": "Tim Kesehatan Liputan6"}]
  }
  </script>
</head>
<body>
  <h1 class="read-page--header--title">Manfaat Jalan Kaki Rutin untuk Kesehatan Jantung dan Pembuluh Darah</h1>
  <div class="read-page-box__author__name">Tim Kesehatan Liputan6</div>
  <div class="article-content-body__item-content">
    <p>Olahraga jalan kaki secara rutin membantu menjaga kesehatan jantung dan melancarkan aliran darah dalam tubuh. Aktivitas fisik ringan seperti jalan kaki pagi hari dapat menurunkan risiko penyakit jantung koroner.</p>
    <p>Dokter spesialis jantung menyarankan jalan kaki selama tiga puluh menit setiap hari untuk kebugaran jantung. Kebiasaan jalan kaki teratur juga membantu mengendalikan tekanan darah tinggi dan kadar gula darah.</p>
    <p>Selain menyehatkan jantung, jalan kaki rutin membantu mengurangi stres serta meningkatkan kualitas tidur malam. Peneliti menemukan bahwa jalan kaki cepat memperkuat otot jantung dan memperbaiki sirkulasi pembuluh darah.</p>
    <p>Orang dewasa yang membiasakan jalan kaki setiap pagi memiliki daya tahan jantung yang lebih baik. Konsistensi olahraga jalan kaki memberikan manfaat kesehatan jantung jangka panjang tanpa membebani sendi lutut.</p>
    <p>Pemeriksaan tekanan darah berkala tetap dianjurkan bagi penderita hipertensi sebelum memulai program jalan kaki intensitas sedang. Edukasi masyarakat mengenai olahraga jalan kaki penting untuk pencegahan penyakit jantung sejak dini.</p>
  </div>
</body>
</html>"""

NEW_ARTICLE_URL_2 = (
    "https://kesehatan.liputan6.com/info-sehat/read/8359902/"
    "pentingnya-hidrasi-air-putih-bagi-fungsi-ginjal"
)
NEW_ARTICLE_HTML_2 = """<!DOCTYPE html>
<html lang="id">
<head>
  <meta property="og:type" content="article" />
  <meta property="og:url" content="https://kesehatan.liputan6.com/info-sehat/read/8359902/pentingnya-hidrasi-air-putih-bagi-fungsi-ginjal" />
  <meta name="adx:sections" content="kesehatan/info-sehat" />
  <meta property="article:published_time" content="2026-12-18T10:00:00+07:00" />
</head>
<body>
  <h1 class="read-page--header--title">Pentingnya Hidrasi Air Putih bagi Fungsi Ginjal</h1>
  <div class="article-content-body__item-content">
    <p>Konsumsi air putih yang cukup setiap hari sangat penting untuk menjaga fungsi ginjal agar tetap sehat. Ginjal membutuhkan cairan air putih yang memadai untuk menyaring racun dan limbah metabolisme tubuh.</p>
    <p>Kekurangan cairan atau dehidrasi ringan dapat memicu gangguan fungsi ginjal serta pembentukan batu ginjal. Minum air putih secara teratur membantu menjaga keseimbangan elektrolit dan kelancaran kerja ginjal.</p>
    <p>Kebutuhan air putih harian berbeda pada setiap orang tergantung aktivitas fisik dan suhu lingkungan sekitar. Kebiasaan membawa botol air putih menjadi langkah sederhana menjaga hidrasi tubuh sepanjang hari.</p>
  </div>
</body>
</html>"""


@pytest.fixture
def isolated_workspace(tmp_path):
    project_root = Path(".").resolve()
    for folder in ("data", "reports/figures"):
        src = project_root / folder
        if src.exists():
            shutil.copytree(src, tmp_path / folder)

    app = create_app(base_dir=tmp_path, testing=True)
    with app.test_client() as client:
        yield client, tmp_path


def test_end_to_end_new_article_pipeline_and_duplicate_protection(isolated_workspace, monkeypatch):
    client, tmp_root = isolated_workspace

    # Catat snapshot data artikel lama sebelum artikel baru diproses
    old_summaries = json.loads((tmp_root / "data/output/summaries.json").read_text(encoding="utf-8"))["summaries"]
    old_ref_payload = json.loads(
        (tmp_root / "data/reference/reference_summaries_template.json").read_text(encoding="utf-8")
    )
    old_ref_8355494 = next(r for r in old_ref_payload["references"] if r["article_id"] == "8355494")

    monkeypatch.setattr(URLCollector, "is_allowed_by_robots", lambda self, url: True)
    monkeypatch.setattr(
        ArticleExtractor,
        "fetch_html",
        lambda self, url: (NEW_ARTICLE_HTML_1, NEW_ARTICLE_URL_1),
    )

    # 1. Masukkan URL artikel baru via halaman Crawling (mode auto)
    resp = client.post(
        "/crawling",
        data={"action": "crawl_url", "article_url": NEW_ARTICLE_URL_1, "execution_mode": "auto"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    html_crawl = resp.get_data(as_text=True)
    assert "Seluruh tahapan TextRank untuk artikel 8359901 selesai" in html_crawl
    assert "Progres Tahapan Pipeline TextRank" in html_crawl

    # 2. Verifikasi seluruh artefak JSON memiliki 6 artikel termasuk 8359901
    extracted = json.loads((tmp_root / "data/extracted/extracted_articles.json").read_text(encoding="utf-8"))
    processed = json.loads((tmp_root / "data/processed/processed_articles.json").read_text(encoding="utf-8"))
    sentences = json.loads((tmp_root / "data/processed/article_sentences.json").read_text(encoding="utf-8"))
    vectors = json.loads((tmp_root / "data/processed/sentence_vectors.json").read_text(encoding="utf-8"))
    similarity = json.loads((tmp_root / "data/processed/similarity_scores.json").read_text(encoding="utf-8"))
    graph_data = json.loads((tmp_root / "data/processed/graph_data.json").read_text(encoding="utf-8"))
    pagerank = json.loads((tmp_root / "data/processed/pagerank_scores.json").read_text(encoding="utf-8"))
    summaries_payload = json.loads((tmp_root / "data/output/summaries.json").read_text(encoding="utf-8"))
    references_payload = json.loads(
        (tmp_root / "data/reference/reference_summaries_template.json").read_text(encoding="utf-8")
    )
    rouge_payload = json.loads((tmp_root / "data/output/rouge_evaluation.json").read_text(encoding="utf-8"))

    assert len(extracted) == 6
    assert len(processed) == 6
    assert len(sentences["articles"]) == 6
    assert len(vectors["articles"]) == 6
    assert len(similarity["articles"]) == 6
    assert len(graph_data["articles"]) == 6
    assert len(pagerank["articles"]) == 6
    assert len(summaries_payload["summaries"]) == 6
    assert len(references_payload["references"]) == 6

    # 3. Verifikasi hasil artikel baru 8359901
    new_sum = next(s for s in summaries_payload["summaries"] if s["article_id"] == "8359901")
    assert new_sum["total_sentences"] == 10
    assert new_sum["summary_sentence_count"] == 3
    assert len(new_sum["summary_text"].strip()) > 20
    assert all(new_sum["validation"].values())

    new_graph = next(a for a in graph_data["articles"] if a["article_id"] == "8359901")
    assert new_graph["similarity_threshold"] == 0.2
    assert new_graph["node_count"] == 10
    assert new_graph["edge_count"] > 0

    # 4. Human Reference dibuat otomatis berstatus pending dan kosong; artikel lama approved tidak berubah
    new_ref = next(r for r in references_payload["references"] if r["article_id"] == "8359901")
    assert new_ref["annotation_status"] == "pending"
    assert new_ref["reference_summary"] == ""
    assert new_ref["reference_sentence_count"] == 0

    kept_old_ref_8355494 = next(r for r in references_payload["references"] if r["article_id"] == "8355494")
    assert kept_old_ref_8355494 == old_ref_8355494

    # 5. ROUGE berstatus provisional dan artikel baru dicatat sebagai unannotated
    assert rouge_payload["evaluation_status"] == "provisional"
    assert rouge_payload["is_final"] is False
    assert any(u["article_id"] == "8359901" for u in rouge_payload.get("unannotated_articles", []))

    # 6. Ringkasan 5 artikel lama tetap identik
    for old_sm in old_summaries:
        current_sm = next(s for s in summaries_payload["summaries"] if s["article_id"] == old_sm["article_id"])
        assert current_sm == old_sm

    # 7. Artikel baru & artikel lama muncul pada seluruh halaman Flask
    routes_new = [
        ("/articles", "Manfaat Jalan Kaki Rutin"),
        ("/articles/8359901", "Manfaat Jalan Kaki Rutin"),
        ("/preprocessing?article_id=8359901", "Hasil Sentence Segmentation"),
        ("/tfidf?article_id=8359901", "Top 20 Kata Berdasarkan Akumulasi Bobot TF-IDF"),
        ("/similarity?article_id=8359901", "04_similarity_heatmap_8359901.png"),
        ("/graph?article_id=8359901&min_similarity=0.20", "Filter Aktif: 0.20"),
        ("/graph?article_id=8359901&min_similarity=0.30", "Filter Aktif: 0.30"),
        ("/pagerank?article_id=8359901", "Top 10 Kalimat Skor PageRank Tertinggi"),
        ("/summarization?article_id=8359901", new_sum["selected_sentences"][0]["original_sentence"]),
        ("/references?article_id=8359901", "pending"),
        ("/evaluation", "Artikel Menunggu Human Reference Summary"),
        ("/articles/8355494", "Tantangan Obesitas dan Diabetes"),
        ("/summarization?article_id=8355494", old_summaries[0]["selected_sentences"][0]["original_sentence"]),
    ]
    for url, expected_text in routes_new:
        r = client.get(url)
        assert r.status_code == 200, f"Gagal membuka {url}"
        assert expected_text in r.get_data(as_text=True), f"Teks {expected_text!r} tidak ada pada {url}"

    # Cek endpoint gambar dinamis artikel baru
    for fig_url in (
        "/similarity/figure/04_similarity_heatmap_8359901.png",
        "/graph/figure/05_graph_similarity_8359901.png?min_similarity=0.20",
        "/graph/figure/05_graph_similarity_8359901.png?min_similarity=0.30",
    ):
        fr = client.get(fig_url)
        assert fr.status_code == 200
        assert fr.mimetype == "image/png"
        assert fr.data.startswith(b"\x89PNG")

    # 8. URL duplikat tidak menambah artikel duplikat
    dup_resp = client.post(
        "/crawling",
        data={"action": "crawl_url", "article_url": NEW_ARTICLE_URL_1, "execution_mode": "auto"},
        follow_redirects=True,
    )
    assert dup_resp.status_code == 200
    assert "sudah tersedia" in dup_resp.get_data(as_text=True)
    extracted_after_dup = json.loads((tmp_root / "data/extracted/extracted_articles.json").read_text(encoding="utf-8"))
    assert len(extracted_after_dup) == 6


def test_pipeline_partial_failure_does_not_corrupt_existing_data_and_can_resume(isolated_workspace, monkeypatch):
    client, tmp_root = isolated_workspace

    summaries_before = hashlib.sha256((tmp_root / "data/output/summaries.json").read_bytes()).hexdigest()
    refs_before = hashlib.sha256(
        (tmp_root / "data/reference/reference_summaries_template.json").read_bytes()
    ).hexdigest()

    monkeypatch.setattr(URLCollector, "is_allowed_by_robots", lambda self, url: True)
    monkeypatch.setattr(
        ArticleExtractor,
        "fetch_html",
        lambda self, url: (NEW_ARTICLE_HTML_2, NEW_ARTICLE_URL_2),
    )

    def _fail_pagerank(self, graph_or_data):
        raise RuntimeError("Simulasi kegagalan pada tahap PageRank")

    # Simulasikan kegagalan pada tahap PageRank
    monkeypatch.setattr(TextRankScorer, "calculate_article_pagerank", _fail_pagerank)

    fail_resp = client.post(
        "/crawling",
        data={"action": "crawl_url", "article_url": NEW_ARTICLE_URL_2, "execution_mode": "auto"},
        follow_redirects=True,
    )
    assert fail_resp.status_code == 200
    fail_html = fail_resp.get_data(as_text=True)
    assert "Pipeline berhenti karena tahap" in fail_html
    assert "Simulasi kegagalan pada tahap PageRank" in fail_html
    assert "Seluruh tahapan TextRank untuk artikel 8359902 selesai" not in fail_html

    # Artefak summaries & references lama tidak rusak/berubah saat pipeline gagal sebelum tahap 9-10
    assert hashlib.sha256((tmp_root / "data/output/summaries.json").read_bytes()).hexdigest() == summaries_before
    assert (
        hashlib.sha256((tmp_root / "data/reference/reference_summaries_template.json").read_bytes()).hexdigest()
        == refs_before
    )

    # Pulihkan PageRank lalu jalankan ulang pipeline untuk artikel 8359902
    monkeypatch.undo()
    resume_resp = client.post(
        "/crawling",
        data={"action": "process_article", "article_id": "8359902"},
        follow_redirects=True,
    )
    assert resume_resp.status_code == 200
    assert "Seluruh tahapan TextRank untuk artikel 8359902 selesai" in resume_resp.get_data(as_text=True)

    summaries_after = json.loads((tmp_root / "data/output/summaries.json").read_text(encoding="utf-8"))
    assert len(summaries_after["summaries"]) == 6
    assert any(s["article_id"] == "8359902" for s in summaries_after["summaries"])
