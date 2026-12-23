"""Modul crawler utama untuk mengunduh halaman berita dari Liputan6 Kesehatan.

Modul ini mengambil daftar URL dari URLCollector, memverifikasi kelayakan halaman
artikel kesehatan, mengekstrak metadata dan konten awal bila tersedia, menyimpan
HTML mentah opsional ke data/raw/, serta menyimpan hasil ke tabel articles
melalui database/repository.py.
"""

from datetime import datetime
import json
import logging
from pathlib import Path
import re
import time
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup
import requests

from config import (
    BASE_URL,
    MAX_ARTICLES,
    RAW_DATA_DIR,
    REQUEST_DELAY,
    REQUEST_TIMEOUT,
    USER_AGENT,
)
from database.repository import TextRankRepository
from src.crawler.url_collector import URLCollector

logger = logging.getLogger(__name__)

_READ_ID_RE = re.compile(r"/read/(\d+)/([a-z0-9-]+)")


class Liputan6Crawler:
    """Crawler artikel berita kesehatan dari https://kesehatan.liputan6.com/."""

    def __init__(
        self,
        repository: TextRankRepository | None = None,
        url_collector: URLCollector | None = None,
        timeout: int | float = REQUEST_TIMEOUT,
        delay: float = REQUEST_DELAY,
        max_articles: int = MAX_ARTICLES,
        user_agent: str = USER_AGENT,
        raw_dir: str | Path = RAW_DATA_DIR,
        session: requests.Session | None = None,
        save_raw_html: bool = True,
    ) -> None:
        self.session = session or requests.Session()
        self.repository = repository or TextRankRepository()
        self.timeout = timeout
        self.delay = delay
        self.max_articles = max_articles
        self.user_agent = user_agent
        self.raw_dir = Path(raw_dir)
        self.save_raw_html = save_raw_html
        self.url_collector = url_collector or URLCollector(
            base_url=BASE_URL,
            max_urls=max_articles,
            timeout=timeout,
            delay=delay,
            user_agent=user_agent,
            session=self.session,
        )

    @staticmethod
    def _extract_news_article_jsonld(soup: BeautifulSoup) -> dict[str, Any]:
        for script in soup.find_all("script", type="application/ld+json"):
            raw_json = (script.string or "").strip()
            if not raw_json:
                continue
            try:
                parsed = json.loads(raw_json)
            except json.JSONDecodeError:
                continue

            items = parsed if isinstance(parsed, list) else [parsed]
            for item in items:
                if isinstance(item, dict) and item.get("@type") in ("NewsArticle", "Article"):
                    return item
        return {}

    @staticmethod
    def _meta_content(soup: BeautifulSoup, *attrs_list: dict[str, str]) -> str | None:
        for attrs in attrs_list:
            tag = soup.find("meta", attrs=attrs)
            if tag and tag.get("content"):
                value = str(tag["content"]).strip()
                if value:
                    return value
        return None

    @staticmethod
    def _parse_datetime(raw_value: str | None) -> datetime | None:
        if not raw_value:
            return None
        cleaned = raw_value.strip()
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(cleaned)
            return dt.replace(tzinfo=None)
        except ValueError:
            return None

    @staticmethod
    def _fallback_title_from_url(url: str) -> str:
        match = _READ_ID_RE.search(urlparse(url).path.lower())
        if match:
            slug = match.group(2).replace("-", " ").strip()
            if slug:
                return slug.capitalize()[:500]
        return url[:500]

    @staticmethod
    def _build_raw_filename(url: str) -> str:
        match = _READ_ID_RE.search(urlparse(url).path.lower())
        if match:
            return f"{match.group(1)}_{match.group(2)[:60]}.html"
        return f"article_{abs(hash(url))}.html"

    def _save_raw_file(self, url: str, html: str) -> Path | None:
        if not self.save_raw_html:
            return None
        try:
            self.raw_dir.mkdir(parents=True, exist_ok=True)
            file_path = self.raw_dir / self._build_raw_filename(url)
            file_path.write_text(html, encoding="utf-8")
            return file_path
        except OSError as exc:
            logger.warning("Gagal menyimpan HTML mentah untuk %s: %s", url, exc)
            return None

    def is_health_article_page(self, soup: BeautifulSoup, final_url: str) -> bool:
        """Memastikan halaman HTML yang diunduh benar-benar artikel berita kesehatan."""
        if not URLCollector.is_valid_article_url(final_url):
            return False

        og_type = self._meta_content(soup, {"property": "og:type"})
        jsonld = self._extract_news_article_jsonld(soup)
        has_article_signal = (
            (og_type and og_type.lower() == "article")
            or bool(jsonld)
            or bool(soup.select_one(".article-content-body__item-content, [itemprop='articleBody']"))
        )
        if not has_article_signal:
            return False

        section = self._meta_content(soup, {"name": "adx:sections"})
        if section:
            section_lower = section.lower()
            if not section_lower.startswith("kesehatan") and "health" not in section_lower:
                return False

        has_title = bool(soup.find("h1") or self._meta_content(soup, {"property": "og:title"}) or jsonld.get("headline"))
        return has_title

    def parse_article_page(self, html: str, url: str) -> dict[str, Any]:
        """Mengambil metadata dan konten awal artikel tanpa preprocessing mendalam."""
        soup = BeautifulSoup(html, "html.parser")
        jsonld = self._extract_news_article_jsonld(soup)

        h1 = soup.select_one("h1.read-page--header--title") or soup.find("h1")
        title = (
            (h1.get_text(" ", strip=True) if h1 else None)
            or (str(jsonld.get("headline")).strip() if jsonld.get("headline") else None)
            or self._meta_content(soup, {"property": "og:title"}, {"name": "title"})
        )

        og_url = self._meta_content(soup, {"property": "og:url"})
        canonical_url = (
            URLCollector.normalize_url(og_url)
            if og_url and URLCollector.is_valid_article_url(og_url)
            else URLCollector.normalize_url(url)
        )

        category = self._meta_content(soup, {"name": "adx:sections"})
        if not category and jsonld.get("articleSection"):
            section_val = jsonld.get("articleSection")
            category = section_val[0] if isinstance(section_val, list) and section_val else str(section_val)
        if not category:
            path_parts = [p for p in urlparse(canonical_url).path.split("/") if p]
            if path_parts and path_parts[0] != "read":
                category = path_parts[0]

        author_el = soup.select_one(".read-page-box__author__name, .read-page--header--author__name")
        author = author_el.get_text(" ", strip=True) if author_el else None
        if not author and jsonld.get("author"):
            raw_author = jsonld["author"]
            if isinstance(raw_author, list):
                names = [str(a.get("name")).strip() for a in raw_author if isinstance(a, dict) and a.get("name")]
                author = ", ".join(names) if names else None
            elif isinstance(raw_author, dict) and raw_author.get("name"):
                author = str(raw_author["name"]).strip()
        if not author:
            author = self._meta_content(soup, {"name": "author"})

        published_raw = (
            self._meta_content(soup, {"property": "article:published_time"})
            or (str(jsonld.get("datePublished")).strip() if jsonld.get("datePublished") else None)
        )
        published_date = self._parse_datetime(published_raw)

        # Pengambilan konten awal (ekstraksi mendalam dan pembersihan dilakukan pada Tahap 4)
        paragraphs: list[str] = []
        for p in soup.select(".article-content-body__item-content p, [itemprop='articleBody'] p"):
            text = p.get_text(" ", strip=True)
            if text:
                paragraphs.append(text)
        content = "\n\n".join(paragraphs) if paragraphs else None

        return {
            "title": title,
            "url": canonical_url,
            "category": category or None,
            "author": author or None,
            "published_date": published_date,
            "content": content,
            "crawled_at": datetime.now(),
            "status": "crawled",
        }

    def _record_failed_article(self, url: str, error_message: str, save_to_db: bool) -> int | None:
        if not save_to_db:
            return None
        try:
            existing = self.repository.get_article_by_url(url)
            if existing is not None:
                article_id = int(existing["article_id"])
                self.repository.update_article_status(
                    article_id=article_id,
                    status="failed",
                    error_message=error_message,
                )
                return article_id
            return self.repository.insert_article(
                title=self._fallback_title_from_url(url),
                url=url,
                content=None,
                crawled_at=datetime.now(),
                status="failed",
                error_message=error_message,
            )
        except Exception as db_exc:
            logger.error("Gagal mencatat kegagalan artikel ke database (%s): %s", url, db_exc)
            return None

    def crawl_article(self, url: str, save_to_db: bool = True) -> dict[str, Any]:
        """Mengunduh satu URL artikel, memvalidasi, dan menyimpannya ke database."""
        normalized_url = URLCollector.normalize_url(url)
        if not normalized_url or not URLCollector.is_valid_article_url(normalized_url):
            return {"status": "skipped_non_article", "url": url}

        if not self.url_collector.is_allowed_by_robots(normalized_url):
            return {"status": "skipped_robots", "url": normalized_url}

        if save_to_db:
            existing = self.repository.get_article_by_url(normalized_url)
            if existing is not None:
                logger.info(
                    "URL artikel sudah ada di database (article_id=%s), melewati: %s",
                    existing["article_id"],
                    normalized_url,
                )
                return {
                    "status": "duplicate",
                    "url": normalized_url,
                    "article_id": int(existing["article_id"]),
                }

        try:
            response = self.session.get(
                normalized_url,
                headers={"User-Agent": self.user_agent},
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.Timeout as exc:
            err_msg = f"Timeout saat mengunduh artikel: {exc}"
            logger.error("%s (%s)", err_msg, normalized_url)
            article_id = self._record_failed_article(normalized_url, err_msg, save_to_db)
            return {"status": "failed", "url": normalized_url, "error": err_msg, "article_id": article_id}
        except requests.HTTPError as exc:
            err_msg = f"HTTP error saat mengunduh artikel: {exc}"
            logger.error("%s (%s)", err_msg, normalized_url)
            article_id = self._record_failed_article(normalized_url, err_msg, save_to_db)
            return {"status": "failed", "url": normalized_url, "error": err_msg, "article_id": article_id}
        except requests.RequestException as exc:
            err_msg = f"Kesalahan jaringan saat mengunduh artikel: {exc}"
            logger.error("%s (%s)", err_msg, normalized_url)
            article_id = self._record_failed_article(normalized_url, err_msg, save_to_db)
            return {"status": "failed", "url": normalized_url, "error": err_msg, "article_id": article_id}

        content_type = (response.headers.get("Content-Type") or "").lower()
        if content_type and "text/html" not in content_type and "application/xhtml" not in content_type:
            logger.info("Konten bukan HTML (%s), dilewati: %s", content_type, response.url)
            return {"status": "skipped_non_article", "url": response.url}

        try:
            soup = BeautifulSoup(response.text, "html.parser")
            final_url = URLCollector.normalize_url(response.url) or normalized_url
            if not self.is_health_article_page(soup, final_url):
                logger.info("Halaman bukan artikel berita kesehatan yang valid, dilewati: %s", final_url)
                return {"status": "skipped_non_article", "url": final_url}

            article_data = self.parse_article_page(response.text, final_url)
            if not article_data.get("title"):
                raise ValueError("Judul artikel tidak dapat diidentifikasi dari HTML.")
        except Exception as exc:
            err_msg = f"Gagal memparsing halaman artikel: {exc}"
            logger.error("%s (%s)", err_msg, normalized_url)
            article_id = self._record_failed_article(normalized_url, err_msg, save_to_db)
            return {"status": "failed", "url": normalized_url, "error": err_msg, "article_id": article_id}

        raw_path = self._save_raw_file(article_data["url"], response.text)
        article_id: int | None = None
        if save_to_db:
            existing_canonical = self.repository.get_article_by_url(article_data["url"])
            if existing_canonical is not None:
                return {
                    "status": "duplicate",
                    "url": article_data["url"],
                    "article_id": int(existing_canonical["article_id"]),
                }
            article_id = self.repository.insert_article(
                title=article_data["title"],
                url=article_data["url"],
                category=article_data["category"],
                author=article_data["author"],
                published_date=article_data["published_date"],
                content=article_data["content"],
                crawled_at=article_data["crawled_at"],
                status=article_data["status"],
            )

        return {
            "status": "saved",
            "article_id": article_id,
            "raw_path": str(raw_path) if raw_path else None,
            "article": article_data,
        }

    def crawl(
        self,
        max_articles: int | None = None,
        save_to_db: bool = True,
        urls: list[str] | None = None,
    ) -> dict[str, Any]:
        """Menjalankan proses crawling end-to-end dari koleksi URL hingga penyimpanan."""
        target_max = self.max_articles if max_articles is None else max_articles
        collected_urls = urls if urls is not None else self.url_collector.collect_urls(max_urls=target_max)
        collected_urls = collected_urls[:target_max]

        summary: dict[str, Any] = {
            "urls_collected": len(collected_urls),
            "duplicates_in_collection": self.url_collector.last_stats.get("duplicates_removed", 0),
            "saved_count": 0,
            "duplicate_in_db_count": 0,
            "skipped_non_article_count": 0,
            "failed_count": 0,
            "sample_urls": collected_urls[:5],
            "results": [],
        }

        fetched_any = False
        for url in collected_urls:
            if fetched_any and self.delay > 0:
                time.sleep(self.delay)

            result = self.crawl_article(url, save_to_db=save_to_db)
            summary["results"].append(result)

            status = result.get("status")
            if status == "saved":
                summary["saved_count"] += 1
                fetched_any = True
            elif status == "duplicate":
                summary["duplicate_in_db_count"] += 1
            elif status in ("skipped_non_article", "skipped_robots"):
                summary["skipped_non_article_count"] += 1
                fetched_any = True
            elif status == "failed":
                summary["failed_count"] += 1
                fetched_any = True

        logger.info(
            "Crawling selesai: collected=%s, saved=%s, db_dup=%s, skipped=%s, failed=%s",
            summary["urls_collected"],
            summary["saved_count"],
            summary["duplicate_in_db_count"],
            summary["skipped_non_article_count"],
            summary["failed_count"],
        )
        return summary


def crawl_articles(max_articles: int = MAX_ARTICLES, save_to_db: bool = True) -> dict[str, Any]:
    """Fungsi pembantu untuk menjalankan crawler Liputan6 Kesehatan."""
    return Liputan6Crawler(max_articles=max_articles).crawl(
        max_articles=max_articles,
        save_to_db=save_to_db,
    )
