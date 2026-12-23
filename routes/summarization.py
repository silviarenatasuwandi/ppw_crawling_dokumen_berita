"""Blueprint halaman hasil ringkasan otomatis TextRank."""

from flask import Blueprint, current_app, render_template, request

from services.data_service import ArtifactLoadError

summarization_bp = Blueprint("summarization", __name__)


@summarization_bp.route("/summarization")
def summarization_view():
    data_service = current_app.extensions["data_service"]
    selected_id = request.args.get("article_id")

    try:
        summaries_payload = data_service.get_summaries()
        extracted_list = data_service.get_extracted_articles()
    except ArtifactLoadError as exc:
        return render_template(
            "summarization/index.html",
            summaries=[],
            selected_summary=None,
            original_content="",
            config_info={},
            statistics={},
            error=str(exc),
            page_title="Ringkasan TextRank",
        )

    summaries = summaries_payload.get("summaries", [])
    selected_summary = None
    if summaries:
        if selected_id:
            selected_summary = next(
                (s for s in summaries if str(s.get("article_id")) == str(selected_id).strip()),
                None,
            )
        if selected_summary is None:
            selected_summary = summaries[0]

    original_content = ""
    if selected_summary:
        url = str(selected_summary.get("source_url") or "")
        match_ext = next((e for e in extracted_list if str(e.get("url") or "") == url), None)
        if match_ext:
            original_content = str(match_ext.get("content") or "")

    return render_template(
        "summarization/index.html",
        summaries=summaries,
        selected_summary=selected_summary,
        original_content=original_content,
        config_info=summaries_payload.get("summarization_config", {}),
        statistics=summaries_payload.get("statistics", {}),
        error=None,
        page_title="Ringkasan Otomatis TextRank",
    )
