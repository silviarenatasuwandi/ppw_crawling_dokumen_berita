"""Pengujian unit (mock) untuk modul crawler Liputan6 Kesehatan (src/crawler)."""

from unittest.mock import MagicMock

import pytest
import requests

from src.crawler.liputan6_crawler import Liputan6Crawler
from src.crawler.url_collector import URLCollector


def _make_response(status_code=200, text="", url="https://kesehatan.liputan6.com/", content_type="text/html; charset=utf-8"):
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text
    resp.url = url
    resp.headers = {"Content-Type": content_type}
    if status_code >= 400:
        http_err = requests.HTTPError(f"{status_code} Error", response=resp)
        resp.raise_for_status.side_effect = http_err
    else:
        resp.raise_for_status.return_value = None
    return resp


def test_url_validation_and_normalization():
    assert URLCollector.is_valid_article_url(
        "https://kesehatan.liputan6.com/info-sehat/read/8355321/black-mold-adalah-jamur-di-dinding-rumah?source=home#top"
    )
    assert URLCollector.is_valid_article_url(
        "https://www.liputan6.com/kesehatan/read/123456/judul-berita-sehat"
    )
    assert URLCollector.normalize_url(
        "http://kesehatan.liputan6.com/info-sehat/read/8355321/judul-artikel/?utm_source=test#section"
    ) == "https://kesehatan.liputan6.com/info-sehat/read/8355321/judul-artikel"

    # URL nonartikel harus ditolak
    invalid_urls = [
        "https://kesehatan.liputan6.com/",
        "https://kesehatan.liputan6.com/info-sehat",
        "https://kesehatan.liputan6.com/indeks",
        "https://kesehatan.liputan6.com/tag/kesehatan-mental",
        "https://www.liputan6.com/cek-fakta/read/8355260/hoaks-link-haji",
        "https://www.liputan6.com/photo/read/123/galeri-foto",
        "https://www.liputan6.com/tv/video/123/video-berita",
        "https://kesehatan.liputan6.com/gallery/123/foto",
        "https://enamplus.liputan6.com/read/123/video",
        "https://example.com/kesehatan/read/123/berita",
    ]
    for url in invalid_urls:
        assert not URLCollector.is_valid_article_url(url), f"Seharusnya ditolak: {url}"


def test_url_collector_deduplication_and_robots_respect():
    robots_txt = "User-agent: *\nDisallow: /gallery/\nDisallow: /tag/*/video$\nAllow: /indeks/*page=\n"
    home_html = """
    <html><body>
      <a href="/info-sehat/read/1001/artikel-pertama">Artikel 1</a>
      <a href="https://kesehatan.liputan6.com/info-sehat/read/1001/artikel-pertama?source=headline">Duplikat</a>
      <a href="/psikologi/read/1002/artikel-kedua#anchor">Artikel 2</a>
      <a href="/tag/diabetes">Tag</a>
      <a href="https://www.liputan6.com/tv">Video</a>
      <a href="https://www.liputan6.com/cek-fakta/read/9999/bukan-kesehatan">Bukan Kesehatan</a>
      <a href="/gallery/123/foto">Galeri</a>
    </body></html>
    """
    session = MagicMock()
    session.get.side_effect = [
        _make_response(200, robots_txt, "https://kesehatan.liputan6.com/robots.txt"),
        _make_response(200, home_html, "https://kesehatan.liputan6.com/"),
    ]

    collector = URLCollector(max_urls=10, delay=0, session=session)
    urls = collector.collect_urls(max_urls=10, include_indeks=False)

    assert urls == [
        "https://kesehatan.liputan6.com/info-sehat/read/1001/artikel-pertama",
        "https://kesehatan.liputan6.com/psikologi/read/1002/artikel-kedua",
    ]
    assert collector.last_stats["duplicates_removed"] == 1
    assert collector.last_stats["rejected_non_article"] == 4


def test_crawler_handles_http_error_and_records_failure():
    article_url = "https://kesehatan.liputan6.com/info-sehat/read/1001/artikel-error"
    session = MagicMock()
    session.get.side_effect = [
        _make_response(404, "Not Found", article_url),
    ]

    repo = MagicMock()
    repo.get_article_by_url.return_value = None
    repo.insert_article.return_value = 99

    collector = URLCollector(delay=0, session=session, respect_robots=False)
    crawler = Liputan6Crawler(repository=repo, url_collector=collector, delay=0, session=session, save_raw_html=False)

    result = crawler.crawl_article(article_url, save_to_db=True)

    assert result["status"] == "failed"
    assert result["article_id"] == 99
    repo.insert_article.assert_called_once()
    kwargs = repo.insert_article.call_args.kwargs
    assert kwargs["status"] == "failed"
    assert kwargs["content"] is None
    assert "HTTP error" in kwargs["error_message"]


def test_crawler_handles_timeout_and_records_failure():
    article_url = "https://kesehatan.liputan6.com/info-sehat/read/1002/artikel-timeout"
    session = MagicMock()
    session.get.side_effect = requests.Timeout("Read timed out")

    repo = MagicMock()
    repo.get_article_by_url.return_value = None
    repo.insert_article.return_value = 100

    collector = URLCollector(delay=0, session=session, respect_robots=False)
    crawler = Liputan6Crawler(repository=repo, url_collector=collector, delay=0, session=session, save_raw_html=False)

    result = crawler.crawl_article(article_url, save_to_db=True)

    assert result["status"] == "failed"
    assert "Timeout" in result["error"]
    kwargs = repo.insert_article.call_args.kwargs
    assert kwargs["status"] == "failed"
    assert kwargs["content"] is None


def test_crawler_skips_non_article_page_without_saving():
    article_url = "https://kesehatan.liputan6.com/info-sehat/read/1003/halaman-nonartikel"
    non_article_html = """
    <html>
      <head>
        <meta property="og:type" content="website" />
        <meta name="adx:sections" content="bisnis/ekonomi" />
      </head>
      <body><h1>Halaman Kanal Bisnis</h1></body>
    </html>
    """
    session = MagicMock()
    session.get.return_value = _make_response(200, non_article_html, article_url)

    repo = MagicMock()
    repo.get_article_by_url.return_value = None

    collector = URLCollector(delay=0, session=session, respect_robots=False)
    crawler = Liputan6Crawler(repository=repo, url_collector=collector, delay=0, session=session, save_raw_html=False)

    result = crawler.crawl_article(article_url, save_to_db=True)

    assert result["status"] == "skipped_non_article"
    repo.insert_article.assert_not_called()


def test_crawler_saves_valid_article_and_avoids_missing_metadata_fabrication(tmp_path):
    article_url = "https://kesehatan.liputan6.com/info-sehat/read/8355321/black-mold-jamur-dinding"
    article_html = """
    <html>
      <head>
        <meta property="og:type" content="article" />
        <meta property="og:url" content="https://kesehatan.liputan6.com/info-sehat/read/8355321/black-mold-jamur-dinding" />
        <meta name="adx:sections" content="kesehatan/info-sehat" />
        <meta property="article:published_time" content="2026-12-17T07:00:00+07:00" />
      </head>
      <body>
        <h1 class="read-page--header--title">Black Mold Jamur Dinding</h1>
        <div class="article-content-body__item-content">
          <p>Paragraf pertama tentang bahaya black mold.</p>
          <p>Paragraf kedua tentang cara pencegahan.</p>
        </div>
      </body>
    </html>
    """
    session = MagicMock()
    session.get.return_value = _make_response(200, article_html, article_url)

    repo = MagicMock()
    repo.get_article_by_url.return_value = None
    repo.insert_article.return_value = 501

    collector = URLCollector(delay=0, session=session, respect_robots=False)
    crawler = Liputan6Crawler(
        repository=repo,
        url_collector=collector,
        delay=0,
        raw_dir=tmp_path,
        session=session,
        save_raw_html=True,
    )

    result = crawler.crawl_article(article_url, save_to_db=True)

    assert result["status"] == "saved"
    assert result["article_id"] == 501
    repo.insert_article.assert_called_once()
    kwargs = repo.insert_article.call_args.kwargs
    assert kwargs["title"] == "Black Mold Jamur Dinding"
    assert kwargs["category"] == "kesehatan/info-sehat"
    assert kwargs["author"] is None  # Tidak mengarang author jika tidak ada di HTML
    assert kwargs["status"] == "crawled"
    assert "Paragraf pertama" in kwargs["content"]
    assert (tmp_path / "8355321_black-mold-jamur-dinding.html").exists()


def test_crawler_skips_duplicate_url_already_in_database():
    article_url = "https://kesehatan.liputan6.com/info-sehat/read/8355321/artikel-lama"
    session = MagicMock()

    repo = MagicMock()
    repo.get_article_by_url.return_value = {"article_id": 15, "url": article_url}

    collector = URLCollector(delay=0, session=session, respect_robots=False)
    crawler = Liputan6Crawler(repository=repo, url_collector=collector, delay=0, session=session, save_raw_html=False)

    result = crawler.crawl_article(article_url, save_to_db=True)

    assert result["status"] == "duplicate"
    assert result["article_id"] == 15
    session.get.assert_not_called()
    repo.insert_article.assert_not_called()
