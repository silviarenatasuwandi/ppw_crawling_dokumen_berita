"""Blueprint halaman utama Dashboard Sports News Analytics TextRank DetikSport."""

from flask import Blueprint, current_app, render_template

from services.data_service import ArtifactLoadError

dashboard_bp = Blueprint("dashboard", __name__)


def _build_article_chart(rows: list[dict]) -> dict:
    """Menyusun koordinat SVG grafik statistik artikel dari data ringkasan aktual."""
    if not rows:
        return {"bars": [], "max_value": 1, "baseline": 184, "top_y": 26}

    max_value = max(int(row.get("total_sentences", 0)) for row in rows) or 1
    left, usable_width, baseline, max_height = 34, 566, 184, 132
    slot = usable_width / len(rows)
    bars = []
    for index, row in enumerate(rows):
        total = int(row.get("total_sentences", 0))
        summary = int(row.get("summary_sentence_count", 0))
        h_total = max(4, round(total / max_value * max_height))
        h_summary = max(3, round(summary / max_value * max_height))
        x_total = left + index * slot + (slot - 28) / 2
        bars.append(
            {
                "article_id": row.get("article_id", ""),
                "title": row.get("title", ""),
                "total": total,
                "summary": summary,
                "ratio_pct": row.get("summary_ratio_pct", 0.0),
                "x_total": round(x_total, 2),
                "y_total": baseline - h_total,
                "h_total": h_total,
                "x_summary": round(x_total + 16, 2),
                "y_summary": baseline - h_summary,
                "h_summary": h_summary,
                "center_x": round(x_total + 14, 2),
            }
        )
    return {"bars": bars, "max_value": max_value, "baseline": baseline, "top_y": 26}


def _sort_latest(article: dict) -> tuple[str, int]:
    date_text = str(article.get("published_date") or "")
    article_id = str(article.get("article_id") or "0")
    id_number = int(article_id) if article_id.isdigit() else 0
    return (date_text, id_number)


@dashboard_bp.route("/")
def index():
    data_service = current_app.extensions["data_service"]
    errors: list[str] = []

    summary = data_service.get_dashboard_summary()
    errors.extend(summary.get("errors") or [])

    articles: list[dict] = []
    try:
        articles = data_service.get_articles_overview()
    except ArtifactLoadError as exc:
        errors.append(str(exc))

    summaries_payload: dict = {}
    try:
        summaries_payload = data_service.get_summaries()
    except ArtifactLoadError as exc:
        errors.append(str(exc))

    summaries = summaries_payload.get("summaries", []) if isinstance(summaries_payload, dict) else []
    summary_by_id = {str(item.get("article_id")): item for item in summaries if isinstance(item, dict)}

    latest_articles = sorted(articles, key=_sort_latest, reverse=True)
    for item in latest_articles:
        item["summary_excerpt"] = summary_by_id.get(str(item.get("article_id")))
    latest_articles = latest_articles[:5]

    featured_summary = None
    if latest_articles:
        featured_summary = summary_by_id.get(str(latest_articles[0].get("article_id")))
    if featured_summary is None and summaries:
        featured_summary = summaries[0]

    chart = _build_article_chart(summary.get("per_article_chart_rows", []))

    return render_template(
        "dashboard.html",
        summary=summary,
        errors=errors,
        latest_articles=latest_articles,
        featured_summary=featured_summary,
        article_chart=chart,
        chart=chart,
        page_title="Dashboard",
    )
