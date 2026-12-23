"""Alias kompatibilitas sementara untuk modul crawler lama.

Modul utama telah dimigrasikan ke `src/crawler/detiksport_crawler.py` (`DetikSportCrawler`).
Berkas ini dipertahankan sementara agar impor lama tidak langsung rusak sebelum
seluruh pengujian diperbarui.
"""

from src.crawler.detiksport_crawler import DetikSportCrawler, crawl_articles

Liputan6Crawler = DetikSportCrawler

__all__ = ["DetikSportCrawler", "Liputan6Crawler", "crawl_articles"]
