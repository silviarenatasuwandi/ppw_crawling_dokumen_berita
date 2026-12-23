"""Subpaket crawler untuk pengambilan URL dan halaman berita DetikSport."""

from src.crawler.detiksport_crawler import DetikSportCrawler, crawl_articles
from src.crawler.url_collector import URLCollector, collect_urls

__all__ = ["DetikSportCrawler", "URLCollector", "collect_urls", "crawl_articles"]
