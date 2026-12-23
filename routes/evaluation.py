"""Blueprint halaman Evaluasi ROUGE-1, ROUGE-2, dan ROUGE-L."""

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from services.data_service import ArtifactLoadError

evaluation_bp = Blueprint("evaluation", __name__)


@evaluation_bp.route("/evaluation", methods=["GET", "POST"])
def evaluation_view():
    data_service = current_app.extensions["data_service"]
    pipeline_service = current_app.extensions["pipeline_service"]

    if request.method == "POST":
        mode = (request.form.get("mode") or "provisional").strip()
        if mode not in ("provisional", "final"):
            flash("Mode evaluasi tidak valid.", "error")
            return redirect(url_for("evaluation.evaluation_view"))

        try:
            result = pipeline_service.run_rouge_evaluation(mode=mode)
            flash(
                f"Evaluasi ROUGE berhasil dijalankan dengan status: {result['evaluation_status'].upper()}.",
                "success",
            )
        except ValueError as exc:
            flash(f"Evaluasi {mode.upper()} ditolak: {exc}", "error")
        except Exception as exc:
            flash(f"Gagal menjalankan evaluasi ROUGE: {exc}", "error")

        return redirect(url_for("evaluation.evaluation_view"))

    try:
        eval_data = data_service.get_rouge_evaluation()
        ref_data = data_service.get_references()
        error = None
    except ArtifactLoadError as exc:
        eval_data = None
        ref_data = None
        error = str(exc)

    all_approved = False
    if isinstance(ref_data, dict):
        refs = ref_data.get("references", [])
        all_approved = len(refs) > 0 and all(r.get("annotation_status") == "approved" for r in refs)

    return render_template(
        "evaluation/index.html",
        eval_data=eval_data,
        all_approved=all_approved,
        error=error,
        page_title="Evaluasi ROUGE",
    )
