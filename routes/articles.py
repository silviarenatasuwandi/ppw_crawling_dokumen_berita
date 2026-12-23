"""Blueprint halaman Crawling dan Data Artikel DetikSport."""

from datetime import datetime

from flask import Blueprint, current_app, flash, render_template, request

from config import BASE_URL, MAX_ARTICLES, REQUEST_DELAY, REQUEST_TIMEOUT
from services.data_service import ArtifactLoadError

articles_bp = Blueprint("articles", __name__)


@articles_bp.route("/articles")
def list_articles():
    data_service = current_app.extensions["data_service"]
    try:
        articles = data_service.get_articles_overview()
        error = None
    except ArtifactLoadError as exc:
        articles = []
        error = str(exc)

    return render_template(
        "articles/list.html",
        articles=articles,
        error=error,
        page_title="Data Artikel",
    )


@articles_bp.route("/articles/<article_id>")
def article_detail(article_id: str):
    data_service = current_app.extensions["data_service"]
    try:
        article = data_service.get_article_detail(article_id)
        error = None
    except ArtifactLoadError as exc:
        article = None
        error = str(exc)

    if article is None and error is None:
        return (
            render_template(
                "articles/detail.html",
                article=None,
                error=f"Artikel dengan ID {article_id} tidak ditemukan.",
                page_title="Detail Artikel",
            ),
            404,
        )

    return render_template(
        "articles/detail.html",
        article=article,
        error=error,
        page_title=(article.get("title") if article else f"Detail Artikel {article_id}"),
    )


@articles_bp.route("/crawling", methods=["GET", "POST"])
def crawling_page():
    data_service = current_app.extensions["data_service"]
    pipeline_service = current_app.extensions["pipeline_service"]
    crawl_result = None
    errors: list[str] = []

    try:
        articles = data_service.get_articles_overview()
    except ArtifactLoadError as exc:
        articles = []
        errors.append(str(exc))

    dataset_complete = len(articles) >= MAX_ARTICLES

    if request.method == "POST":
        action = (request.form.get("action") or "").strip()
        if action != "start_crawl":
            flash("Aksi crawling tidak dikenali. Gunakan tombol Mulai Crawling.", "error")
        elif dataset_complete:
            crawl_result = {
                "status": "skipped",
                "action": "start_crawl",
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "collected_urls": [],
                "results": [],
                "urls_found": 0,
                "saved_count": 0,
                "duplicate_count": 0,
                "failed_count": 0,
                "message": (
                    f"Crawling tidak dijalankan karena dataset sudah berisi "
                    f"{len(articles)}/{MAX_ARTICLES} artikel DetikSport. Data penelitian yang ada tidak diubah."
                ),
            }
            flash(crawl_result["message"], "warning")
        else:
            try:
                crawl_result = pipeline_service.crawl_detiksport_batch(max_articles=MAX_ARTICLES)
                articles = data_service.get_articles_overview()
                dataset_complete = len(articles) >= MAX_ARTICLES
                flash_category = "success" if crawl_result.get("saved_count", 0) > 0 else "warning"
                if crawl_result.get("status") == "failed":
                    flash_category = "error"
                flash(crawl_result["message"], flash_category)
            except Exception as exc:
                crawl_result = {
                    "status": "failed",
                    "action": "start_crawl",
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "collected_urls": [],
                    "results": [],
                    "urls_found": 0,
                    "saved_count": 0,
                    "duplicate_count": 0,
                    "failed_count": 0,
                    "message": f"Gagal menjalankan crawling DetikSport: {exc}",
                }
                flash(crawl_result["message"], "error")

    try:
        extracted_articles = data_service.get_extracted_articles()
    except ArtifactLoadError:
        extracted_articles = []

    latest_extracted = None
    for item in extracted_articles:
        timestamp = str(item.get("extracted_at") or "").strip()
        if timestamp and (latest_extracted is None or timestamp > latest_extracted["timestamp"]):
            latest_extracted = {
                "timestamp": timestamp,
                "title": str(item.get("title") or "-"),
                "article_id": str(item.get("article_id") or "-"),
            }

    activity = pipeline_service.get_crawl_activity().get("runs", [])

    return render_template(
        "articles/crawling.html",
        base_url=BASE_URL,
        max_articles=MAX_ARTICLES,
        request_timeout=REQUEST_TIMEOUT,
        request_delay=REQUEST_DELAY,
        articles=articles,
        activity=activity,
        latest_extracted=latest_extracted,
        dataset_complete=dataset_complete,
        crawl_result=crawl_result,
        errors=errors,
        page_title="Crawling Berita",
    )
