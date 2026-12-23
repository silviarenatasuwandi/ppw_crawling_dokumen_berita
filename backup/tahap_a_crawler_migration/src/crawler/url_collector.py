"""Modul pengumpul URL artikel berita dari portal Liputan6 Kesehatan.

Modul ini bertugas mengakses halaman utama/indeks https://kesehatan.liputan6.com/,
memvalidasi format tautan artikel kesehatan, mematuhi robots.txt, menghindari
tautan nonartikel (kategori, video, galeri, iklan, tag), dan menghapus duplikasi URL.
"""

import logging
import re
import time
from typing import Any
from urllib.parse import urljoin, urlparse, urlunparse
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup
import requests

from config import (
    BASE_URL,
    MAX_ARTICLES,
    REQUEST_DELAY,
    REQUEST_TIMEOUT,
    USER_AGENT,
)

logger = logging.getLogger(__name__)

_KESEHATAN_ARTICLE_PATH_RE = re.compile(r"^/(?:[a-z0-9-]+/)?read/\d+/[a-z0-9-]+$")
_WWW_KESEHATAN_ARTICLE_PATH_RE = re.compile(r"^/kesehatan/(?:[a-z0-9-]+/)?read/\d+/[a-z0-9-]+$")
_EXCLUDED_PATH_FRAGMENTS = (
    "/photo/",
    "/foto/",
    "/video/",
    "/tv/",
    "/gallery/",
    "/tag/",
    "/indeks",
    "/search",
    "/livestreaming/",
    "/author/",
    "/login",
    "/dashboard/",
    "/admin/",
    "/api/",
    "/widgets-nocache/",
    "/articles/preview",
    "/comment/",
    "houseads",
)


class URLCollector:
    """Pengumpul dan validator URL artikel berita Liputan6 Kesehatan."""

    def __init__(
        self,
        base_url: str = BASE_URL,
        max_urls: int = MAX_ARTICLES,
        timeout: int | float = REQUEST_TIMEOUT,
        delay: float = REQUEST_DELAY,
        user_agent: str = USER_AGENT,
        session: requests.Session | None = None,
        respect_robots: bool = True,
    ) -> None:
        self.base_url = base_url.rstrip("/") + "/"
        self.max_urls = max_urls
        self.timeout = timeout
        self.delay = delay
        self.user_agent = user_agent
        self.session = session or requests.Session()
        self.respect_robots = respect_robots
        self._robot_parsers: dict[str, RobotFileParser | None] = {}
        self.last_stats: dict[str, int] = {
            "pages_fetched": 0,
            "total_links_seen": 0,
            "duplicates_removed": 0,
            "rejected_non_article": 0,
            "blocked_by_robots": 0,
            "collected_count": 0,
        }

    @staticmethod
    def normalize_url(url: str) -> str:
        """Menormalisasi URL artikel (menghapus fragment, query pelacakan, dan trailing slash)."""
        if not url or not isinstance(url, str):
            return ""
        parsed = urlparse(url.strip())
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return ""
        scheme = "https"
        netloc = parsed.netloc.lower()
        path = parsed.path.rstrip("/") or "/"
        # Artikel Liputan6 diidentifikasi oleh path /read/<id>/<slug>; buang query pelacakan/halaman
        query = "" if "/read/" in path else parsed.query
        return urlunparse((scheme, netloc, path, "", query, ""))

    @classmethod
    def is_valid_article_url(cls, url: str) -> bool:
        """Memeriksa apakah URL merupakan artikel berita Liputan6 Kesehatan yang valid."""
        normalized = cls.normalize_url(url)
        if not normalized:
            return False

        parsed = urlparse(normalized)
        path_lower = parsed.path.lower()
        if any(fragment in path_lower for fragment in _EXCLUDED_PATH_FRAGMENTS):
            return False

        if parsed.netloc == "kesehatan.liputan6.com":
            return bool(_KESEHATAN_ARTICLE_PATH_RE.match(path_lower))
        if parsed.netloc == "www.liputan6.com":
            return bool(_WWW_KESEHATAN_ARTICLE_PATH_RE.match(path_lower))
        return False

    def _get_robot_parser(self, url: str) -> RobotFileParser | None:
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin in self._robot_parsers:
            return self._robot_parsers[origin]

        robots_url = f"{origin}/robots.txt"
        parser = RobotFileParser()
        parser.set_url(robots_url)
        try:
            response = self.session.get(
                robots_url,
                headers={"User-Agent": self.user_agent},
                timeout=self.timeout,
            )
            if response.status_code == 200:
                parser.parse(response.text.splitlines())
                self._robot_parsers[origin] = parser
                return parser
            if response.status_code in (401, 403):
                logger.warning("Akses robots.txt ditolak (%s): %s", response.status_code, robots_url)
                parser.parse(["User-agent: *", "Disallow: /"])
                self._robot_parsers[origin] = parser
                return parser
            # 404 atau tidak tersedia -> anggap tidak ada pembatasan khusus
            self._robot_parsers[origin] = None
            return None
        except requests.RequestException as exc:
            logger.warning("Gagal mengambil robots.txt (%s): %s", robots_url, exc)
            self._robot_parsers[origin] = None
            return None

    def is_allowed_by_robots(self, url: str) -> bool:
        """Memeriksa izin akses URL berdasarkan robots.txt situs sumber."""
        if not self.respect_robots:
            return True
        normalized = self.normalize_url(url)
        if not normalized:
            return False
        parser = self._get_robot_parser(normalized)
        if parser is None:
            return True
        return parser.can_fetch(self.user_agent, normalized)

    def _fetch_html(self, url: str) -> str | None:
        try:
            response = self.session.get(
                url,
                headers={"User-Agent": self.user_agent},
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.text
        except requests.Timeout as exc:
            logger.error("Timeout saat mengakses halaman daftar URL (%s): %s", url, exc)
            return None
        except requests.HTTPError as exc:
            logger.error("HTTP error saat mengakses %s: %s", url, exc)
            return None
        except requests.RequestException as exc:
            logger.error("Kesalahan jaringan saat mengakses %s: %s", url, exc)
            return None

    def extract_article_urls_from_html(
        self,
        html: str,
        page_url: str,
        seen_urls: set[str] | None = None,
    ) -> tuple[list[str], dict[str, int]]:
        """Mengekstrak, memvalidasi, dan mendeduplikasi URL artikel dari HTML halaman."""
        soup = BeautifulSoup(html, "html.parser")
        seen = seen_urls if seen_urls is not None else set()
        collected: list[str] = []
        stats = {
            "total_links_seen": 0,
            "duplicates_removed": 0,
            "rejected_non_article": 0,
            "blocked_by_robots": 0,
        }

        for anchor in soup.find_all("a", href=True):
            raw_href = anchor["href"].strip()
            if not raw_href or raw_href.startswith(("#", "javascript:", "mailto:")):
                continue

            stats["total_links_seen"] += 1
            absolute_url = urljoin(page_url, raw_href)
            normalized = self.normalize_url(absolute_url)

            if not normalized or not self.is_valid_article_url(normalized):
                stats["rejected_non_article"] += 1
                continue

            if normalized in seen:
                stats["duplicates_removed"] += 1
                continue

            if not self.is_allowed_by_robots(normalized):
                stats["blocked_by_robots"] += 1
                logger.info("URL dilewati karena dibatasi robots.txt: %s", normalized)
                continue

            seen.add(normalized)
            collected.append(normalized)

        return collected, stats

    def collect_urls(
        self,
        max_urls: int | None = None,
        include_indeks: bool = True,
        max_indeks_pages: int = 3,
    ) -> list[str]:
        """Mengumpulkan daftar URL artikel unik dari Liputan6 Kesehatan."""
        limit = self.max_urls if max_urls is None else max_urls
        if limit <= 0:
            return []

        candidate_pages = [self.base_url]
        if include_indeks:
            indeks_base = urljoin(self.base_url, "indeks")
            candidate_pages.append(indeks_base)
            for page_num in range(2, max_indeks_pages + 1):
                candidate_pages.append(f"{indeks_base}?page={page_num}")

        seen_urls: set[str] = set()
        collected_urls: list[str] = []
        aggregate_stats = {
            "pages_fetched": 0,
            "total_links_seen": 0,
            "duplicates_removed": 0,
            "rejected_non_article": 0,
            "blocked_by_robots": 0,
            "collected_count": 0,
        }

        for idx, page_url in enumerate(candidate_pages):
            if len(collected_urls) >= limit:
                break
            if not self.is_allowed_by_robots(page_url):
                logger.info("Halaman sumber dilewati sesuai robots.txt: %s", page_url)
                continue
            if idx > 0 and self.delay > 0:
                time.sleep(self.delay)

            html = self._fetch_html(page_url)
            if not html:
                continue

            aggregate_stats["pages_fetched"] += 1
            page_urls, page_stats = self.extract_article_urls_from_html(
                html=html,
                page_url=page_url,
                seen_urls=seen_urls,
            )
            for key in ("total_links_seen", "duplicates_removed", "rejected_non_article", "blocked_by_robots"):
                aggregate_stats[key] += page_stats[key]

            remaining = limit - len(collected_urls)
            collected_urls.extend(page_urls[:remaining])

        aggregate_stats["collected_count"] = len(collected_urls)
        self.last_stats = aggregate_stats
        logger.info(
            "Pengumpulan URL selesai: %s URL unik terkumpul (%s duplikat dihapus).",
            aggregate_stats["collected_count"],
            aggregate_stats["duplicates_removed"],
        )
        return collected_urls


def collect_urls(max_urls: int = MAX_ARTICLES) -> list[str]:
    """Fungsi pembantu untuk mengumpulkan URL artikel Liputan6 Kesehatan."""
    return URLCollector(max_urls=max_urls).collect_urls(max_urls=max_urls)
