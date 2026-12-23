"""Pengujian unit dan integrasi Tahap A — Migrasi Crawler DetikSport."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from bs4 import BeautifulSoup

from app import create_app
from services.pipeline_service import PipelineService
from src.crawler.detiksport_crawler import DetikSportCrawler
from src.crawler.liputan6_crawler import Liputan6Crawler
from src.crawler.url_collector import URLCollector
from src.extraction.article_extractor import ArticleExtractor

SAMPLE_INDEX_HTML = """
<html>
  <body>
    <a href="https://sport.detik.com/raket/d-8792399/asa-pbsi-genjot-ubed-demi-tembus-ke-olimpiade-2028?utm_source=test">Artikel 1</a>
    <a href="/moto-gp/d-8802326/ceo-ducati-akui-sudah-dekat-rekrut-raul-fernandez">Artikel 2</a>
    <a href="https://sport.detik.com/raket/d-8792399/asa-pbsi-genjot-ubed-demi-tembus-ke-olimpiade-2028">Duplikat</a>
    <a href="https://sport.detik.com/foto/d-8800001/galeri-foto">Foto</a>
    <a href="https://sport.detik.com/video/d-8800002/video-cuplikan">Video</a>
    <a href="https://sport.detik.com/indeks">Indeks</a>
    <a href="https://kesehatan.liputan6.com/read/12345/artikel-lama">Liputan6</a>
  </body>
</html>
"""

SAMPLE_ARTICLE_HTML = """
<!doctype html>
<html lang="id">
<head>
  <meta property="og:type" content="article" />
  <meta property="og:title" content="Asa PBSI Genjot Ubed Demi Tembus ke Olimpiade 2028" />
  <meta property="og:url" content="https://sport.detik.com/raket/d-8792399/asa-pbsi-genjot-ubed-demi-tembus-ke-olimpiade-2028" />
  <meta property="article:section" content="Raket" />
  <meta property="article:published_time" content="2026-12-10T19:10:50+07:00" />
  <meta name="author" content="Tim DetikSport" />
</head>
<body>
  <article>
    <h1 class="detail__title">Asa PBSI Genjot Ubed Demi Tembus ke Olimpiade 2028</h1>
    <div class="detail__author">Tim DetikSport - detikSport</div>
    <div class="detail__body-text">
      <p>Keinginan PBSI untuk mendapatkan kuota penuh di Olimpiade 2028 Los Angeles cukup besar.</p>
      <div class="lihat-juga">Lihat juga: Berita terkait lainnya</div>
      <p>Baca juga: Jadwal Turnamen BWF 2027</p>
      <p>Perhitungan kualifikasi Olimpiade akan dimulai 3 Mei 2027 hingga 30 April 2028.</p>
      <div class="detail__body-tag"><a href="/tag/pbsi">pbsi</a></div>
    </div>
  </article>
</body>
</html>
"""


def _mock_response(text: str, url: str = "https://sport.detik.com/", status_code: int = 200) -> MagicMock:
    resp = MagicMock()
    resp.text = text
    resp.url = url
    resp.status_code = status_code
    resp.headers = {"Content-Type": "text/html; charset=utf-8"}
    resp.encoding = "utf-8"
    resp.raise_for_status = MagicMock()
    return resp


class TestURLCollectorDetikSport(unittest.TestCase):
    def test_url_validation_and_normalization(self) -> None:
        valid = "http://sport.detik.com/raket/d-8792399/asa-pbsi-genjot-ubed/?utm_source=x#top"
        normalized = URLCollector.normalize_url(valid)
        self.assertEqual(
            normalized,
            "https://sport.detik.com/raket/d-8792399/asa-pbsi-genjot-ubed",
        )
        self.assertTrue(URLCollector.is_valid_article_url(normalized))
        self.assertTrue(
            URLCollector.is_valid_article_url(
                "https://sport.detik.com/moto-gp/d-8802326/ceo-ducati-akui-sudah-dekat-rekrut-raul-fernandez"
            )
        )
        self.assertFalse(URLCollector.is_valid_article_url("https://kesehatan.liputan6.com/read/123/test"))
        self.assertFalse(URLCollector.is_valid_article_url("https://sport.detik.com/foto/d-8800001/galeri"))
        self.assertFalse(URLCollector.is_valid_article_url("https://sport.detik.com/indeks"))

    def test_extract_article_urls_dedup_and_robots(self) -> None:
        collector = URLCollector(respect_robots=True)
        collector._get_robot_parser = MagicMock(return_value=None)
        urls, stats = collector.extract_article_urls_from_html(
            SAMPLE_INDEX_HTML,
            page_url="https://sport.detik.com/",
        )
        self.assertEqual(len(urls), 2)
        self.assertEqual(stats["duplicates_removed"], 1)
        self.assertGreaterEqual(stats["rejected_non_article"], 4)


class TestDetikSportCrawlerAndExtractor(unittest.TestCase):
    def test_backward_compat_alias(self) -> None:
        self.assertIs(Liputan6Crawler, DetikSportCrawler)

    def test_article_extractor_detiksport_html(self) -> None:
        extractor = ArticleExtractor()
        url = "https://sport.detik.com/raket/d-8792399/asa-pbsi-genjot-ubed-demi-tembus-ke-olimpiade-2028"
        article = extractor.extract_article(SAMPLE_ARTICLE_HTML, url=url)
        self.assertEqual(article["title"], "Asa PBSI Genjot Ubed Demi Tembus ke Olimpiade 2028")
        self.assertEqual(article["category"], "Raket")
        self.assertEqual(article["author"], "Tim DetikSport - detikSport")
        self.assertIn("Keinginan PBSI", article["content"])
        self.assertIn("Perhitungan kualifikasi Olimpiade", article["content"])
        self.assertNotIn("Lihat juga:", article["content"])
        self.assertNotIn("Baca juga:", article["content"])

    def test_crawler_saves_raw_html_without_mysql(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            session = MagicMock()
            session.get.side_effect = [
                _mock_response("User-agent: *\nAllow: /", url="https://sport.detik.com/robots.txt"),
                _mock_response(
                    SAMPLE_ARTICLE_HTML,
                    url="https://sport.detik.com/raket/d-8792399/asa-pbsi-genjot-ubed-demi-tembus-ke-olimpiade-2028",
                ),
            ]
            crawler = DetikSportCrawler(raw_dir=Path(tmpdir) / "raw", session=session, delay=0)
            result = crawler.crawl_article(
                "https://sport.detik.com/raket/d-8792399/asa-pbsi-genjot-ubed-demi-tembus-ke-olimpiade-2028",
                save_to_db=False,
            )
            self.assertEqual(result["status"], "saved")
            self.assertTrue(Path(result["raw_path"]).exists())
            self.assertTrue(crawler.is_detiksport_article_page(BeautifulSoup(SAMPLE_ARTICLE_HTML, "html.parser"), result["article"]["url"]))


class TestFlaskCrawlingIntegration(unittest.TestCase):
    def test_flask_get_and_post_crawling_with_temp_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "data" / "extracted").mkdir(parents=True)
            (root / "data" / "processed").mkdir(parents=True)
            (root / "data" / "output").mkdir(parents=True)
            (root / "data" / "reference").mkdir(parents=True)
            (root / "reports" / "figures").mkdir(parents=True)

            initial_articles = [
                {
                    "article_id": "1",
                    "title": "Artikel Awal",
                    "url": "https://sport.detik.com/raket/d-8792399/asa-pbsi-genjot-ubed-demi-tembus-ke-olimpiade-2028",
                    "category": "Raket",
                    "published_date": "2026-12-10 19:10:50",
                    "content": "Konten awal.",
                    "status": "extracted",
                    "extracted_at": "2026-12-18T13:52:49",
                    "pipeline_status": "completed",
                }
            ]
            (root / "data" / "extracted" / "extracted_articles.json").write_text(
                json.dumps(initial_articles), encoding="utf-8"
            )
            (root / "data" / "processed" / "article_sentences.json").write_text(
                json.dumps({"articles": []}), encoding="utf-8"
            )
            (root / "data" / "output" / "extractive_summaries.json").write_text(
                json.dumps({"summaries": []}), encoding="utf-8"
            )

            app = create_app(base_dir=root, testing=True)
            client = app.test_client()

            get_resp = client.get("/crawling")
            self.assertEqual(get_resp.status_code, 200)
            self.assertEqual(
                len(json.loads((root / "data" / "extracted" / "extracted_articles.json").read_text(encoding="utf-8"))),
                1,
            )

            with patch.object(
                URLCollector,
                "collect_urls",
                return_value=[
                    "https://sport.detik.com/raket/d-8792399/asa-pbsi-genjot-ubed-demi-tembus-ke-olimpiade-2028",
                    "https://sport.detik.com/moto-gp/d-8802326/ceo-ducati-akui-sudah-dekat-rekrut-raul-fernandez",
                ],
            ), patch.object(
                ArticleExtractor,
                "extract_from_url",
                return_value={
                    "status": "extracted",
                    "article": {
                        "title": "CEO Ducati Akui Sudah Dekat Rekrut Raul Fernandez",
                        "url": "https://sport.detik.com/moto-gp/d-8802326/ceo-ducati-akui-sudah-dekat-rekrut-raul-fernandez",
                        "category": "Moto GP",
                        "author": "DetikSport",
                        "published_date": "2026-12-17 15:30:25",
                        "content": "Konten baru hasil ekstraksi nyata.",
                        "status": "extracted",
                        "extracted_at": "2026-12-18T14:35:00",
                    },
                    "db_saved": False,
                    "db_error": None,
                },
            ):
                post_resp = client.post("/crawling", data={"action": "start_crawl"})
                self.assertEqual(post_resp.status_code, 200)

            saved_articles = json.loads(
                (root / "data" / "extracted" / "extracted_articles.json").read_text(encoding="utf-8")
            )
            self.assertEqual(len(saved_articles), 2)
            self.assertEqual(saved_articles[0]["article_id"], "1")
            self.assertEqual(saved_articles[1]["article_id"], "2")
            log_data = json.loads(
                (root / "data" / "output" / "crawl_activity_log.json").read_text(encoding="utf-8")
            )
            self.assertTrue(len(log_data["runs"]) >= 1)

    def test_flask_crawling_skips_when_real_dataset_complete(self) -> None:
        app = create_app(base_dir=".", testing=True)
        client = app.test_client()
        get_resp = client.get("/crawling")
        self.assertEqual(get_resp.status_code, 200)
        post_resp = client.post("/crawling", data={"action": "start_crawl"})
        self.assertEqual(post_resp.status_code, 200)
        self.assertIn("Crawling tidak dijalankan", post_resp.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
