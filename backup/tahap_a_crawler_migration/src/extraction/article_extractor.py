"""Modul ekstraksi konten artikel berita mendalam dari dokumen HTML Liputan6 Kesehatan.

Modul ini mengekstrak judul, penulis, tanggal publikasi, kategori, dan paragraf
konten utama artikel menggunakan struktur HTML aktual Liputan6 (JSON-LD, Open Graph,
meta tag, dan kontainer .article-content-body__item-content), menyaring elemen
non-artikel (iklan, 'Baca Juga', caption gambar, navigasi, footer), serta
mendukung penyimpanan ke MySQL maupun berkas JSON sementara di data/extracted/.
"""

from datetime import datetime
import json
import logging
from pathlib import Path
import re
import time
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup, Tag
import requests

from config import (
    BASE_URL,
    EXTRACTED_DATA_DIR,
    MAX_ARTICLES,
    REQUEST_DELAY,
    REQUEST_TIMEOUT,
    USER_AGENT,
)
from database.connection import DatabaseConnectionError
from database.repository import RepositoryError, TextRankRepository
from src.crawler.url_collector import URLCollector

logger = logging.getLogger(__name__)

_NOISE_SELECTORS = (
    "script",
    "style",
    "noscript",
    "iframe",
    "svg",
    "nav",
    "header",
    "footer",
    "aside",
    "figure",
    "figcaption",
    ".baca-juga",
    "[class*='baca-juga']",
    ".advertisement-placeholder",
    "[class*='advertisement']",
    ".article-content-body__item-media",
    ".read-page--top-media",
    ".read-page--photo-gallery--item",
    ".read-page--paging",
    "[class*='related']",
    "[class*='comment']",
    "[class*='promo']",
    "[class*='share']",
    "[class*='social']",
)

_PROMO_LINE_RE = re.compile(
    r"^(?:"
    r"baca\s+juga\s*:|"
    r"simak(?:\s+juga)?\s+video\b|"
    r"saksikan(?:\s+juga)?\s+video\b|"
    r"advertisement$|iklan$|perbesar$|"
    r"(?:sumber\s+)?foto\s*:"
    r")",
    re.IGNORECASE,
)

_WHITESPACE_RE = re.compile(r"[ \t\r\f\v]+")


class ArticleExtractionError(RuntimeError):
    """Kesalahan ketika proses pengambilan atau ekstraksi artikel gagal."""


class ArticleExtractor:
    """Ekstraktor konten utama dan metadata artikel Liputan6 Kesehatan."""

    def __init__(
        self,
        repository: TextRankRepository | None = None,
        url_collector: URLCollector | None = None,
        timeout: int | float = REQUEST_TIMEOUT,
        delay: float = REQUEST_DELAY,
        max_articles: int = MAX_ARTICLES,
        user_agent: str = USER_AGENT,
        extracted_dir: str | Path = EXTRACTED_DATA_DIR,
        session: requests.Session | None = None,
    ) -> None:
        self.session = session or requests.Session()
        self.repository = repository or TextRankRepository()
        self.timeout = timeout
        self.delay = delay
        self.max_articles = max_articles
        self.user_agent = user_agent
        self.extracted_dir = Path(extracted_dir)
        self.url_collector = url_collector or URLCollector(
            base_url=BASE_URL,
            max_urls=max_articles,
            timeout=timeout,
            delay=delay,
            user_agent=user_agent,
            session=self.session,
        )

    @staticmethod
    def _ensure_soup(html_or_soup: str | BeautifulSoup) -> BeautifulSoup:
        if isinstance(html_or_soup, BeautifulSoup):
            return html_or_soup
        if not isinstance(html_or_soup, str) or not html_or_soup.strip():
            raise ArticleExtractionError("Dokumen HTML kosong atau tidak valid.")
        soup = BeautifulSoup(html_or_soup, "html.parser")
        if not soup.find():
            raise ArticleExtractionError("Dokumen HTML tidak memiliki struktur tag yang valid.")
        return soup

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
                value = str(tag["content"]).replace("\xa0", " ").strip()
                if value:
                    return value
        return None

    @staticmethod
    def _normalize_text(text: str) -> str:
        cleaned = text.replace("\xa0", " ").replace("\u200b", "").replace("\ufeff", "")
        return _WHITESPACE_RE.sub(" ", cleaned).strip()

    @staticmethod
    def _parse_datetime(raw_value: str | None) -> datetime | None:
        if not raw_value:
            return None
        cleaned = raw_value.strip()
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        try:
            return datetime.fromisoformat(cleaned).replace(tzinfo=None)
        except ValueError:
            return None

    def extract_title(
        self,
        html_or_soup: str | BeautifulSoup,
        jsonld: dict[str, Any] | None = None,
    ) -> str | None:
        """Mengekstrak judul utama artikel tanpa mengarang jika tidak ditemukan."""
        soup = self._ensure_soup(html_or_soup)
        ld = jsonld if jsonld is not None else self._extract_news_article_jsonld(soup)

        h1 = soup.select_one("h1.read-page--header--title, h1.entry-title") or soup.find("h1")
        raw_title = (
            (h1.get_text(" ", strip=True) if h1 else None)
            or (str(ld.get("headline")).strip() if ld.get("headline") else None)
            or self._meta_content(soup, {"property": "og:title"}, {"name": "title"})
        )
        if not raw_title:
            return None
        normalized = self._normalize_text(raw_title)
        return normalized or None

    def extract_author(
        self,
        html_or_soup: str | BeautifulSoup,
        jsonld: dict[str, Any] | None = None,
    ) -> str | None:
        """Mengekstrak nama penulis artikel dari DOM, JSON-LD, atau meta author."""
        soup = self._ensure_soup(html_or_soup)
        ld = jsonld if jsonld is not None else self._extract_news_article_jsonld(soup)

        author_el = soup.select_one(
            ".read-page-box__author__name, .read-page--header--author__name, [rel='author']"
        )
        if author_el:
            text = self._normalize_text(author_el.get_text(" ", strip=True))
            if text:
                return text

        raw_author = ld.get("author")
        if isinstance(raw_author, list):
            names = [
                self._normalize_text(str(item["name"]))
                for item in raw_author
                if isinstance(item, dict) and item.get("name")
            ]
            names = [n for n in names if n]
            if names:
                return ", ".join(dict.fromkeys(names))
        elif isinstance(raw_author, dict) and raw_author.get("name"):
            text = self._normalize_text(str(raw_author["name"]))
            if text:
                return text
        elif isinstance(raw_author, str) and raw_author.strip():
            return self._normalize_text(raw_author)

        meta_author = self._meta_content(soup, {"name": "author"})
        return self._normalize_text(meta_author) if meta_author else None

    def extract_published_date(
        self,
        html_or_soup: str | BeautifulSoup,
        jsonld: dict[str, Any] | None = None,
    ) -> datetime | None:
        """Mengekstrak tanggal publikasi artikel dari meta tag, JSON-LD, atau tag time."""
        soup = self._ensure_soup(html_or_soup)
        ld = jsonld if jsonld is not None else self._extract_news_article_jsonld(soup)

        candidates = [
            self._meta_content(soup, {"property": "article:published_time"}),
            str(ld.get("datePublished")).strip() if ld.get("datePublished") else None,
        ]
        time_el = soup.find("time", attrs={"datetime": True})
        if time_el and time_el.get("datetime"):
            candidates.append(str(time_el["datetime"]).strip())

        for candidate in candidates:
            parsed = self._parse_datetime(candidate)
            if parsed is not None:
                return parsed
        return None

    def extract_category(
        self,
        html_or_soup: str | BeautifulSoup,
        url: str = "",
        jsonld: dict[str, Any] | None = None,
    ) -> str | None:
        """Mengekstrak kategori/subkanal berita kesehatan dari metadata atau URL."""
        soup = self._ensure_soup(html_or_soup)
        ld = jsonld if jsonld is not None else self._extract_news_article_jsonld(soup)

        section = self._meta_content(soup, {"name": "adx:sections"}, {"property": "article:section"})
        if section:
            return self._normalize_text(section)

        raw_section = ld.get("articleSection")
        if isinstance(raw_section, list) and raw_section:
            first = self._normalize_text(str(raw_section[0]))
            if first:
                return first
        elif isinstance(raw_section, str) and raw_section.strip():
            return self._normalize_text(raw_section)

        if url:
            parts = [p for p in urlparse(url).path.split("/") if p]
            if parts and parts[0] != "read":
                if parts[0] == "kesehatan" and len(parts) > 1 and parts[1] != "read":
                    return f"kesehatan/{parts[1]}"
                return parts[0]
        return None

    def clean_article_content(self, raw_paragraphs: list[str] | str) -> str | None:
        """Membersihkan paragraf artikel dari promo/iklan/duplikat sambil menjaga struktur kalimat."""
        if isinstance(raw_paragraphs, str):
            candidates = raw_paragraphs.splitlines()
        else:
            candidates = list(raw_paragraphs)

        cleaned_paragraphs: list[str] = []
        seen_keys: set[str] = set()

        for raw in candidates:
            text = self._normalize_text(raw)
            if not text:
                continue
            if _PROMO_LINE_RE.match(text):
                continue

            dedup_key = text.casefold()
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)
            cleaned_paragraphs.append(text)

        return "\n\n".join(cleaned_paragraphs) if cleaned_paragraphs else None

    def _collect_content_containers(self, soup: BeautifulSoup) -> list[Tag]:
        containers = soup.select(".article-content-body__item-content")
        if containers:
            return list(containers)
        body = soup.select_one("[itemprop='articleBody']")
        if body:
            return [body]
        article_tag = soup.find("article")
        if article_tag:
            return [article_tag]
        return []

    def extract_article_content(self, html_or_soup: str | BeautifulSoup) -> str | None:
        """Mengekstrak konten utama artikel tanpa navigasi, iklan, caption, atau elemen nonartikel."""
        soup = self._ensure_soup(html_or_soup)
        containers = self._collect_content_containers(soup)
        if not containers:
            return None

        raw_paragraphs: list[str] = []
        for container in containers:
            # Klon kontainer agar mutasi decompose tidak memengaruhi soup asli pemanggil
            cloned = BeautifulSoup(str(container), "html.parser")
            for selector in _NOISE_SELECTORS:
                for noise in cloned.select(selector):
                    noise.decompose()

            blocks = cloned.find_all(["p", "h2", "h3", "li"])
            if blocks:
                for block in blocks:
                    text = block.get_text(" ", strip=True)
                    if text:
                        raw_paragraphs.append(text)
            else:
                fallback_text = cloned.get_text("\n", strip=True)
                if fallback_text:
                    raw_paragraphs.extend(fallback_text.splitlines())

        return self.clean_article_content(raw_paragraphs)

    def extract_metadata(
        self,
        html_or_soup: str | BeautifulSoup,
        url: str = "",
    ) -> dict[str, Any]:
        """Mengekstrak seluruh metadata artikel yang tersedia pada HTML."""
        soup = self._ensure_soup(html_or_soup)
        jsonld = self._extract_news_article_jsonld(soup)

        og_url = self._meta_content(soup, {"property": "og:url"})
        canonical_url = (
            URLCollector.normalize_url(og_url)
            if og_url and URLCollector.is_valid_article_url(og_url)
            else (URLCollector.normalize_url(url) or url)
        )

        return {
            "title": self.extract_title(soup, jsonld=jsonld),
            "url": canonical_url,
            "category": self.extract_category(soup, url=canonical_url, jsonld=jsonld),
            "author": self.extract_author(soup, jsonld=jsonld),
            "published_date": self.extract_published_date(soup, jsonld=jsonld),
        }

    def is_valid_article_html(self, soup: BeautifulSoup, url: str = "") -> bool:
        """Memvalidasi apakah dokumen HTML merupakan halaman artikel berita kesehatan."""
        if url and not URLCollector.is_valid_article_url(url):
            return False

        og_type = self._meta_content(soup, {"property": "og:type"})
        jsonld = self._extract_news_article_jsonld(soup)
        has_article_signal = (
            (og_type and og_type.lower() == "article")
            or bool(jsonld)
            or bool(self._collect_content_containers(soup))
        )
        if not has_article_signal:
            return False

        section = self._meta_content(soup, {"name": "adx:sections"})
        if section:
            section_lower = section.lower()
            if not section_lower.startswith("kesehatan") and "health" not in section_lower:
                return False

        return True

    def extract_article(self, html: str, url: str = "") -> dict[str, Any]:
        """Mengekstrak metadata dan konten bersih dari HTML satu halaman artikel."""
        soup = self._ensure_soup(html)
        if not self.is_valid_article_html(soup, url=url):
            raise ArticleExtractionError("Halaman HTML bukan artikel berita kesehatan yang valid.")

        metadata = self.extract_metadata(soup, url=url)
        if not metadata.get("title"):
            raise ArticleExtractionError("Judul artikel tidak ditemukan pada halaman HTML.")

        content = self.extract_article_content(soup)
        if not content:
            raise ArticleExtractionError("Konten utama artikel tidak ditemukan atau kosong.")

        return {
            **metadata,
            "content": content,
            "status": "extracted",
            "extracted_at": datetime.now(),
        }

    def fetch_html(self, url: str) -> tuple[str, str]:
        """Mengambil HTML halaman artikel dengan pemeriksaan URL, robots.txt, dan timeout."""
        normalized_url = URLCollector.normalize_url(url)
        if not normalized_url or not URLCollector.is_valid_article_url(normalized_url):
            raise ArticleExtractionError(f"URL bukan artikel kesehatan yang valid: {url}")
        if not self.url_collector.is_allowed_by_robots(normalized_url):
            raise ArticleExtractionError(f"URL dibatasi oleh robots.txt: {normalized_url}")

        try:
            response = self.session.get(
                normalized_url,
                headers={"User-Agent": self.user_agent},
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.Timeout as exc:
            raise ArticleExtractionError(f"Timeout saat mengakses {normalized_url}: {exc}") from exc
        except requests.HTTPError as exc:
            raise ArticleExtractionError(f"HTTP error saat mengakses {normalized_url}: {exc}") from exc
        except requests.RequestException as exc:
            raise ArticleExtractionError(f"Kesalahan jaringan saat mengakses {normalized_url}: {exc}") from exc

        content_type = (response.headers.get("Content-Type") or "").lower()
        if content_type and "text/html" not in content_type and "application/xhtml" not in content_type:
            raise ArticleExtractionError(f"Tipe konten bukan HTML ({content_type}) pada {response.url}")

        if not response.encoding or response.encoding.lower() == "iso-8859-1":
            response.encoding = response.apparent_encoding or "utf-8"

        final_url = URLCollector.normalize_url(response.url) or normalized_url
        return response.text, final_url

    def _persist_to_database(
        self,
        url: str,
        title: str | None = None,
        category: str | None = None,
        author: str | None = None,
        published_date: datetime | None = None,
        content: str | None = None,
        status: str = "extracted",
        error_message: str | None = None,
    ) -> tuple[int | None, str | None]:
        try:
            if status == "failed":
                existing = self.repository.get_article_by_url(url)
                if existing is not None:
                    article_id = int(existing["article_id"])
                    self.repository.update_article_status(
                        article_id=article_id,
                        status="failed",
                        error_message=error_message,
                    )
                    return article_id, None
                return None, None

            article_id = self.repository.upsert_extracted_article(
                url=url,
                title=title,
                category=category,
                author=author,
                published_date=published_date,
                content=content,
                status=status,
                error_message=error_message,
            )
            return article_id, None
        except (DatabaseConnectionError, RepositoryError) as exc:
            logger.warning("Penyimpanan ke MySQL tidak berhasil (%s): %s", url, exc)
            return None, str(exc)

    def save_extracted_to_json(
        self,
        articles: list[dict[str, Any]],
        output_path: str | Path | None = None,
    ) -> Path:
        """Menyimpan daftar artikel hasil ekstraksi ke berkas JSON tanpa duplikasi URL."""
        target_path = Path(output_path) if output_path else self.extracted_dir / "extracted_articles.json"
        target_path.parent.mkdir(parents=True, exist_ok=True)

        deduped: dict[str, dict[str, Any]] = {}
        if target_path.exists():
            try:
                existing_data = json.loads(target_path.read_text(encoding="utf-8"))
                if isinstance(existing_data, list):
                    for item in existing_data:
                        if isinstance(item, dict) and item.get("url"):
                            deduped[str(item["url"])] = item
            except (OSError, json.JSONDecodeError):
                pass

        for article in articles:
            url_key = str(article.get("url") or "").strip()
            if not url_key:
                continue
            serializable = {}
            for key, value in article.items():
                serializable[key] = value.isoformat() if isinstance(value, datetime) else value
            deduped[url_key] = serializable

        target_path.write_text(
            json.dumps(list(deduped.values()), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info("Menyimpan %s artikel ke %s.", len(deduped), target_path)
        return target_path

    def extract_from_url(self, url: str, save_to_db: bool = True) -> dict[str, Any]:
        """Mengambil HTML dari URL, mengekstrak artikel, dan menyimpannya ke database jika tersedia."""
        normalized_url = URLCollector.normalize_url(url) or url
        try:
            html, final_url = self.fetch_html(normalized_url)
            article = self.extract_article(html, url=final_url)
        except ArticleExtractionError as exc:
            logger.error("Ekstraksi gagal untuk %s: %s", normalized_url, exc)
            db_error = None
            if save_to_db:
                _, db_error = self._persist_to_database(
                    url=normalized_url,
                    status="failed",
                    error_message=str(exc),
                )
            return {
                "status": "failed",
                "url": normalized_url,
                "error": str(exc),
                "db_saved": False,
                "db_error": db_error,
            }

        article_id = None
        db_error = None
        if save_to_db:
            article_id, db_error = self._persist_to_database(
                url=article["url"],
                title=article["title"],
                category=article["category"],
                author=article["author"],
                published_date=article["published_date"],
                content=article["content"],
                status="extracted",
            )
            if article_id is not None:
                article["article_id"] = article_id

        return {
            "status": "extracted",
            "article": article,
            "db_saved": article_id is not None,
            "db_error": db_error,
        }

    def extract_batch(
        self,
        urls: list[str] | None = None,
        max_articles: int | None = None,
        save_to_db: bool = True,
        save_to_file: bool = True,
        output_filename: str = "extracted_articles.json",
    ) -> dict[str, Any]:
        """Menjalankan ekstraksi beberapa artikel sekaligus dengan penyimpanan JSON dan/atau MySQL."""
        limit = self.max_articles if max_articles is None else max_articles
        target_urls = urls if urls is not None else self.url_collector.collect_urls(max_urls=limit)

        unique_urls: list[str] = []
        seen: set[str] = set()
        for raw_url in target_urls:
            norm = URLCollector.normalize_url(raw_url)
            if norm and norm not in seen:
                seen.add(norm)
                unique_urls.append(norm)
        unique_urls = unique_urls[:limit]

        extracted_articles: list[dict[str, Any]] = []
        failed_results: list[dict[str, Any]] = []
        db_saved_count = 0
        db_errors: list[str] = []

        for idx, url in enumerate(unique_urls):
            if idx > 0 and self.delay > 0:
                time.sleep(self.delay)

            result = self.extract_from_url(url, save_to_db=save_to_db)
            if result["status"] == "extracted":
                extracted_articles.append(result["article"])
                if result.get("db_saved"):
                    db_saved_count += 1
            else:
                failed_results.append(result)

            if result.get("db_error"):
                db_errors.append(result["db_error"])

        output_path: Path | None = None
        if save_to_file and extracted_articles:
            output_path = self.save_extracted_to_json(
                extracted_articles,
                output_path=self.extracted_dir / output_filename,
            )

        return {
            "total_urls": len(unique_urls),
            "extracted_count": len(extracted_articles),
            "failed_count": len(failed_results),
            "db_saved_count": db_saved_count,
            "db_errors": list(dict.fromkeys(db_errors)),
            "output_file": str(output_path) if output_path else None,
            "articles": extracted_articles,
            "failures": failed_results,
        }
