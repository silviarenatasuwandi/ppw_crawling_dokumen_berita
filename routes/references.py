"""Blueprint pengelolaan dan persetujuan eksplisit Human Reference Summary."""

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from services.data_service import ArtifactLoadError
from src.summarization.reference_manager import VALID_ANNOTATION_STATUSES

references_bp = Blueprint("references", __name__)


@references_bp.route("/references", methods=["GET", "POST"])
def references_view():
    data_service = current_app.extensions["data_service"]
    pipeline_service = current_app.extensions["pipeline_service"]

    if request.method == "POST":
        action = (request.form.get("action") or "update").strip()
        article_id = (request.form.get("article_id") or "").strip()
        annotator = (request.form.get("annotator") or "").strip()
        notes = (request.form.get("notes") or "").strip()

        if not article_id:
            flash("ID artikel tidak boleh kosong.", "error")
            return redirect(url_for("references.references_view"))

        if action == "approve":
            confirm_approve = request.form.get("confirm_approve") == "yes"
            if not confirm_approve:
                flash(
                    "Persetujuan ditolak: centang kotak konfirmasi persetujuan eksplisit sebelum mengubah status menjadi approved.",
                    "error",
                )
                return redirect(url_for("references.references_view", article_id=article_id))
            try:
                pipeline_service.approve_reference_annotation(
                    article_id=article_id,
                    annotator=annotator,
                    notes=notes,
                )
                flash(
                    f"Reference summary artikel {article_id} berhasil disetujui (approved) oleh {annotator}.",
                    "success",
                )
            except (ValueError, KeyError, FileNotFoundError) as exc:
                flash(f"Gagal menyetujui referensi: {exc}", "error")
        elif action == "update":
            reference_summary = request.form.get("reference_summary") or ""
            status = (request.form.get("annotation_status") or "pending").strip()
            if status == "approved":
                flash(
                    "Status 'approved' hanya dapat ditetapkan melalui tombol Persetujuan Eksplisit.",
                    "error",
                )
                return redirect(url_for("references.references_view", article_id=article_id))
            try:
                pipeline_service.update_reference_annotation(
                    article_id=article_id,
                    reference_summary=reference_summary,
                    annotator=annotator,
                    annotation_status=status,
                    notes=notes,
                )
                flash(
                    f"Reference summary artikel {article_id} berhasil diperbarui (status: {status}).",
                    "success",
                )
            except (ValueError, KeyError, FileNotFoundError) as exc:
                flash(f"Gagal memperbarui referensi: {exc}", "error")
        else:
            flash("Aksi tidak dikenali.", "error")

        return redirect(url_for("references.references_view", article_id=article_id))

    try:
        ref_payload = data_service.get_references()
        extracted_list = data_service.get_extracted_articles()
        error = None
    except ArtifactLoadError as exc:
        return render_template(
            "references/index.html",
            references=[],
            selected_ref=None,
            original_content="",
            status_counts={},
            editable_statuses=("pending", "reviewed"),
            error=str(exc),
            page_title="Human Reference Summary",
        )

    references = ref_payload.get("references", [])
    selected_id = request.args.get("article_id")
    selected_ref = None
    if references:
        if selected_id:
            selected_ref = next((r for r in references if str(r.get("article_id")) == str(selected_id).strip()), None)
        if selected_ref is None:
            selected_ref = references[0]

    original_content = ""
    if selected_ref:
        url = str(selected_ref.get("source_url") or "")
        match_ext = next((e for e in extracted_list if str(e.get("url") or "") == url), None)
        if match_ext:
            original_content = str(match_ext.get("content") or "")

    return render_template(
        "references/index.html",
        references=references,
        selected_ref=selected_ref,
        original_content=original_content,
        status_counts=ref_payload.get("status_counts", {}),
        guidelines=ref_payload.get("annotation_guidelines", []),
        editable_statuses=tuple(s for s in VALID_ANNOTATION_STATUSES if s != "approved"),
        error=error,
        page_title="Human Reference Summary",
    )
