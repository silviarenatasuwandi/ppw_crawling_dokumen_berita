"""Paket Blueprint route Flask untuk aplikasi TextRank Summarization."""

from routes.articles import articles_bp
from routes.dashboard import dashboard_bp
from routes.evaluation import evaluation_bp
from routes.processing import processing_bp
from routes.references import references_bp
from routes.summarization import summarization_bp
from routes.visualizations import visualizations_bp


def register_blueprints(app) -> None:
    """Mendaftarkan seluruh Blueprint Flask ke instance aplikasi."""
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(articles_bp)
    app.register_blueprint(processing_bp)
    app.register_blueprint(summarization_bp)
    app.register_blueprint(references_bp)
    app.register_blueprint(evaluation_bp)
    app.register_blueprint(visualizations_bp)
