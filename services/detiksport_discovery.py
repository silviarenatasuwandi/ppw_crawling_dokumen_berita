"""Penemuan URL artikel DetikSport untuk aksi crawling manual di halaman web."""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
import requests

from config import BASE_URL, MAX_ARTICLES, REQUEST_TIMEOUT, USER_AGENT

_ARTICLE_PATH_RE = re.compile(r"/d-\d+(?:/|$)")


def discover_article_urls(
    max_urls: int = MAX_ARTICLES,
    base_url: str = BASE_URL,
    timeout: int | float = REQUEST_TIMEOUT,
) -> list[str]:
    """Mengumpulkan URL artikel dari halaman depan DetikSport tanpa mengubah dataset."""
    limit = max(1, min(int(max_urls), MAX_ARTICLES))
    response = requests.get(
        base_url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
        },
        timeout=timeout,
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    collected: list[str] = []
    seen: set[str] = set()
    for anchor in soup.find_all("a", href=True):
        absolute = urljoin(base_url, str(anchor["href"]).strip())
        parsed = urlparse(absolute)
        host = (parsed.hostname or "").lower()
        if host != "sport.detik.com" and not host.endswith(".sport.detik.com"):
            continue
        if not _ARTICLE_PATH_RE.search(parsed.path):
            continue
        normalized = f"https://sport.detik.com{parsed.path.rstrip('/')}"
        if normalized in seen:
            continue
        seen.add(normalized)
        collected.append(normalized)
        if len(collected) >= limit:
            break
    return collected
