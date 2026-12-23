"""Konfigurasi terpusat untuk proyek TextRank Summarization."""

import logging

# Parameter TextRank dan peringkasan
SIMILARITY_THRESHOLD = 0.2
DAMPING_FACTOR = 0.85
MAX_ITERATIONS = 100
TOLERANCE = 1e-6
SUMMARY_RATIO = 0.20
MIN_SUMMARY_SENTENCES = 3

# Konfigurasi database MySQL (ubah langsung sesuai kredensial MySQL lokal Anda)
DB_CONFIG = {
    "host": "localhost",
    "port": 3307,  # Port layanan MySQL80 lokal pada mesin ini (standar umum: 3306)
    "user": "root",
    "password": "",  # Isi password user MySQL Anda sebelum menjalankan koneksi live
    "database": "textrank_db",
    "charset": "utf8mb4",
    "collation": "utf8mb4_unicode_ci",
    "autocommit": False,
}

# Konfigurasi logging dasar
LOG_LEVEL = logging.INFO
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"

# Konfigurasi sumber berita DetikSport
BASE_URL = "https://sport.detik.com/"
REQUEST_TIMEOUT = 15
REQUEST_DELAY = 1.5
MAX_ARTICLES = 10
USER_AGENT = "TextRankSummarizationCrawler/1.0 (+academic-research; https://sport.detik.com/)"
RAW_DATA_DIR = "data/raw"
EXTRACTED_DATA_DIR = "data/extracted"
PROCESSED_DATA_DIR = "data/processed"
OUTPUT_DATA_DIR = "data/output"
REFERENCE_DATA_DIR = "data/reference"
FIGURES_DIR = "reports/figures"

# Konfigurasi aplikasi web Flask
FLASK_HOST = "127.0.0.1"
FLASK_PORT = 5000
FLASK_DEBUG = False
FLASK_SECRET_KEY = "textrank-detiksport-dev-key"
