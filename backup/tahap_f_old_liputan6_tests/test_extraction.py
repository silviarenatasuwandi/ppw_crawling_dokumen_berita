"""Pengujian unit untuk modul ekstraksi artikel berita (src/extraction)."""

from datetime import datetime
import json
from unittest.mock import MagicMock

import pytest
import requests

from database.connection import DatabaseConnectionError
from src.crawler.url_collector import URLCollector
from src.extraction.article_extractor import ArticleExtractionError, ArticleExtractor


FULL_ARTICLE_HTML = """
<!DOCTYPE html>
<html lang="id">
<head>
  <meta property="og:type" content="article" />
  <meta property="og:url" content="https://kesehatan.liputan6.com/info-sehat/read/8355494/obesitas-dan-diabetes" />
  <meta name="adx:sections" content="kesehatan/info-sehat" />
  <meta property="article:published_time" content="2026-12-17T11:00:00+07:00" />
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "NewsArticle",
    "headline": "Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan",
    "datePublished": "2026-12-17T11:00:00+07:00",
    "author": [{"@type": "Person", "name": "Aditya Eka Prawira"}]
  }
  </script>
</head>
<body>
  <nav>Menu Navigasi Utama</nav>
  <header>Header Portal</header>
  <h1 class="read-page--header--title">Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan</h1>
  <div class="read-page-box__author__name">Aditya Eka Prawira</div>
  <figure class="read-page--top-media">
    <figcaption>Perbesar Ilustrasi pemeriksaan kesehatan rutin. (Foto: Liputan6)</figcaption>
  </figure>
  <div class="article-content-body__item-content">
    <p>Obesitas dan diabetes masih menjadi persoalan kesehatan masyarakat di Indonesia.</p>
    <div class="baca-juga-collections">
      <div class="baca-juga-collections__detail"><p>BACA JUGA: Berita Terkait Lainnya</p></div>
    </div>
    <p>Survei mencatat peningkatan risiko akibat pola makan tinggi gula dan kurang aktivitas fisik.</p>
    <div class="advertisement-placeholder">
      <div class="advertisement-text"><p>Advertisement</p></div>
    </div>
    <p>Obesitas dan diabetes masih menjadi persoalan kesehatan masyarakat di Indonesia.</p>
    <p>BACA JUGA: Promo Artikel Lain</p>
    <p>Simak Video Pilihan Berikut Ini</p>
  </div>
  <div class="article-content-body__item-media">
    <figure class="read-page--photo-gallery--item">
      <figcaption>Perbesar Keterangan foto yang tidak boleh masuk konten.</figcaption>
    </figure>
  </div>
  <div class="article-content-body__item-content">
    <p>Pencegahan berkelanjutan membutuhkan edukasi serta pemeriksaan kesehatan secara berkala.</p>
    <script>console.log("tracking script");</script>
  </div>
  <footer>Copyright 2026 Liputan6.com</footer>
</body>
</html>
"""


def _make_response(status_code=200, text="", url="https://kesehatan.liputan6.com/info-sehat/read/8355494/obesitas-dan-diabetes"):
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text
    resp.url = url
    resp.encoding = "utf-8"
    resp.headers = {"Content-Type": "text/html; charset=utf-8"}
    if status_code >= 400:
        resp.raise_for_status.side_effect = requests.HTTPError(f"{status_code} Error", response=resp)
    else:
        resp.raise_for_status.return_value = None
    return resp


def test_extract_title_author_date_category_and_content():
    extractor = ArticleExtractor(repository=MagicMock())
    article = extractor.extract_article(
        FULL_ARTICLE_HTML,
        url="https://kesehatan.liputan6.com/info-sehat/read/8355494/obesitas-dan-diabetes",
    )

    assert article["title"] == "Tantangan Obesitas dan Diabetes Membutuhkan Perubahan Berkelanjutan"
    assert article["author"] == "Aditya Eka Prawira"
    assert article["published_date"] == datetime(2026, 12, 17, 11, 0, 0)
    assert article["category"] == "kesehatan/info-sehat"
    assert article["status"] == "extracted"

    paragraphs = article["content"].split("\n\n")
    assert paragraphs == [
        "Obesitas dan diabetes masih menjadi persoalan kesehatan masyarakat di Indonesia.",
        "Survei mencatat peningkatan risiko akibat pola makan tinggi gula dan kurang aktivitas fisik.",
        "Pencegahan berkelanjutan membutuhkan edukasi serta pemeriksaan kesehatan secara berkala.",
    ]


def test_noise_navigation_ads_captions_and_duplicate_paragraphs_removed():
    extractor = ArticleExtractor(repository=MagicMock())
    content = extractor.extract_article_content(FULL_ARTICLE_HTML)

    assert content is not None
    assert "Menu Navigasi Utama" not in content
    assert "Copyright 2026" not in content
    assert "Advertisement" not in content
    assert "BACA JUGA" not in content
    assert "Simak Video" not in content
    assert "Keterangan foto yang tidak boleh masuk" not in content
    assert "tracking script" not in content
    assert content.count("Obesitas dan diabetes masih menjadi persoalan kesehatan masyarakat di Indonesia.") == 1


def test_missing_metadata_returns_none_without_fabrication():
    minimal_html = """
    <html>
      <head><meta property="og:type" content="article" /></head>
      <body>
        <h1>Artikel Tanpa Metadata Lengkap</h1>
        <div class="article-content-body__item-content">
          <p>Paragraf utama artikel kesehatan tanpa penulis dan tanggal.</p>
        </div>
      </body>
    </html>
    """
    extractor = ArticleExtractor(repository=MagicMock())
    article = extractor.extract_article(minimal_html)

    assert article["title"] == "Artikel Tanpa Metadata Lengkap"
    assert article["author"] is None
    assert article["published_date"] is None
    assert article["category"] is None
    assert article["content"] == "Paragraf utama artikel kesehatan tanpa penulis dan tanggal."


def test_invalid_html_and_non_article_page_raise_extraction_error():
    extractor = ArticleExtractor(repository=MagicMock())

    with pytest.raises(ArticleExtractionError):
        extractor.extract_article("")

    with pytest.raises(ArticleExtractionError):
        extractor.extract_article("hanya teks biasa tanpa tag html")

    non_article_html = """
    <html>
      <head>
        <meta property="og:type" content="website" />
        <meta name="adx:sections" content="otomotif/mobil" />
      </head>
      <body><h1>Berita Otomotif</h1><p>Isi non kesehatan.</p></body>
    </html>
    """
    with pytest.raises(ArticleExtractionError, match="bukan artikel berita kesehatan"):
        extractor.extract_article(
            non_article_html,
            url="https://kesehatan.liputan6.com/info-sehat/read/1111/bukan-kesehatan",
        )


def test_fetch_http_error_and_timeout_handling():
    url_http_err = "https://kesehatan.liputan6.com/info-sehat/read/1001/http-error"
    url_timeout = "https://kesehatan.liputan6.com/info-sehat/read/1002/timeout"

    session = MagicMock()
    session.get.side_effect = [
        _make_response(500, "Server Error", url_http_err),
        requests.Timeout("Request timed out"),
    ]
    repo = MagicMock()
    repo.get_article_by_url.return_value = {"article_id": 88}

    collector = URLCollector(delay=0, session=session, respect_robots=False)
    extractor = ArticleExtractor(repository=repo, url_collector=collector, delay=0, session=session)

    res_err = extractor.extract_from_url(url_http_err, save_to_db=True)
    assert res_err["status"] == "failed"
    assert "HTTP error" in res_err["error"]
    repo.update_article_status.assert_called_once()

    res_timeout = extractor.extract_from_url(url_timeout, save_to_db=True)
    assert res_timeout["status"] == "failed"
    assert "Timeout" in res_timeout["error"]


def test_extract_batch_saves_to_repository_and_prevents_duplicates(tmp_path):
    url1 = "https://kesehatan.liputan6.com/info-sehat/read/8355494/obesitas-dan-diabetes"
    dup_url1 = "https://kesehatan.liputan6.com/info-sehat/read/8355494/obesitas-dan-diabetes?source=home"

    session = MagicMock()
    session.get.return_value = _make_response(200, FULL_ARTICLE_HTML, url1)

    repo = MagicMock()
    repo.upsert_extracted_article.return_value = 12

    collector = URLCollector(delay=0, session=session, respect_robots=False)
    extractor = ArticleExtractor(
        repository=repo,
        url_collector=collector,
        delay=0,
        extracted_dir=tmp_path,
        session=session,
    )

    summary = extractor.extract_batch(
        urls=[url1, dup_url1],
        save_to_db=True,
        save_to_file=True,
    )

    assert summary["total_urls"] == 1
    assert summary["extracted_count"] == 1
    assert summary["db_saved_count"] == 1
    assert summary["failed_count"] == 0
    assert session.get.call_count == 1
    repo.upsert_extracted_article.assert_called_once()

    saved_json = json.loads((tmp_path / "extracted_articles.json").read_text(encoding="utf-8"))
    assert len(saved_json) == 1
    assert saved_json[0]["url"] == url1

    # Panggil ulang penyimpanan JSON dengan URL sama -> tidak boleh menggandakan entri
    extractor.save_extracted_to_json(summary["articles"], output_path=tmp_path / "extracted_articles.json")
    saved_json_after = json.loads((tmp_path / "extracted_articles.json").read_text(encoding="utf-8"))
    assert len(saved_json_after) == 1


def test_extract_batch_falls_back_to_json_when_database_unavailable(tmp_path):
    url1 = "https://kesehatan.liputan6.com/info-sehat/read/8355494/obesitas-dan-diabetes"
    session = MagicMock()
    session.get.return_value = _make_response(200, FULL_ARTICLE_HTML, url1)

    repo = MagicMock()
    repo.upsert_extracted_article.side_effect = DatabaseConnectionError("Password MySQL belum diisi")

    collector = URLCollector(delay=0, session=session, respect_robots=False)
    extractor = ArticleExtractor(
        repository=repo,
        url_collector=collector,
        delay=0,
        extracted_dir=tmp_path,
        session=session,
    )

    summary = extractor.extract_batch(urls=[url1], save_to_db=True, save_to_file=True)

    assert summary["extracted_count"] == 1
    assert summary["db_saved_count"] == 0
    assert len(summary["db_errors"]) == 1
    assert (tmp_path / "extracted_articles.json").exists()
