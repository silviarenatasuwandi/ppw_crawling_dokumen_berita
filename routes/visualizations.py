"""Blueprint halaman galeri dan penyajian berkas visualisasi penelitian."""

from flask import Blueprint, abort, current_app, render_template, request, send_file

visualizations_bp = Blueprint("visualizations", __name__)


@visualizations_bp.route("/visualizations")
def gallery_view():
    vis_service = current_app.extensions["visualization_service"]
    category = request.args.get("category")
    all_figures = vis_service.get_figures()
    categories = sorted({fig["category"] for fig in all_figures})
    figures = vis_service.get_figures(category=category) if category else all_figures

    return render_template(
        "visualizations/index.html",
        figures=figures,
        categories=categories,
        selected_category=category,
        page_title="Visualisasi Penelitian",
    )


@visualizations_bp.route("/figures/<path:filename>")
def serve_figure(filename: str):
    vis_service = current_app.extensions["visualization_service"]
    try:
        file_path = vis_service.get_figure_path(filename)
    except (ValueError, FileNotFoundError):
        abort(404)
    return send_file(file_path.resolve(), mimetype="image/png")
