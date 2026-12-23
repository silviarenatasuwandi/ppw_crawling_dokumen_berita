"""Entry point aplikasi web Flask TextRank DetikSport (Sports News Analytics Dashboard)."""

from datetime import datetime
import logging
from pathlib import Path
import re

from flask import Flask

from config import (
    BASE_URL,
    FLASK_DEBUG,
    FLASK_HOST,
    FLASK_PORT,
    FLASK_SECRET_KEY,
    LOG_FORMAT,
    LOG_LEVEL,
    MAX_ARTICLES,
)
from routes import register_blueprints
from services.data_service import ResearchDataService
from services.pipeline_service import PipelineService
from services.visualization_service import VisualizationService

_BULAN_INDONESIA = (
    "Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
    "Jul", "Agu", "Sep", "Okt", "Nov", "Des",
)


def format_tanggal(value, with_time: bool = True) -> str:
    """Memformat tanggal ISO/string menjadi bentuk ringkas Indonesia untuk tampilan."""
    if value is None:
        return "-"
    text = str(value).strip()
    if not text or text == "-":
        return "-"
    dt = None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(text[:19], pattern)
                break
            except ValueError:
                continue
    if dt is None:
        return text
    tanggal = f"{dt.day} {_BULAN_INDONESIA[dt.month - 1]} {dt.year}"
    if with_time:
        return f"{tanggal}, {dt.strftime('%H:%M')} WIB"
    return tanggal


def format_angka(value) -> str:
    """Memformat angka dengan pemisah ribuan gaya Indonesia."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value) if value is not None else "0"
    if number.is_integer():
        return f"{int(number):,}".replace(",", ".")
    text = f"{number:,.2f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def pecah_paragraf(value) -> list[str]:
    """Memecah teks artikel menjadi paragraf yang aman ditampilkan di HTML."""
    text = str(value or "").replace("\r\n", "\n").strip()
    if not text:
        return []
    parts = re.split(r"\n\s*\n", text)
    if len(parts) == 1:
        parts = [line for line in text.split("\n")]
    paragraphs = []
    for part in parts:
        cleaned = re.sub(r"\s*\n\s*", " ", part).strip()
        if cleaned:
            paragraphs.append(cleaned)
    return paragraphs


def create_app(base_dir: str | Path = ".", testing: bool = False) -> Flask:
    """Application factory Flask untuk TextRank DetikSport."""
    logging.basicConfig(level=LOG_LEVEL, format=LOG_FORMAT)

    root_dir = Path(base_dir).resolve()
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).resolve().parent / "templates"),
        static_folder=str(Path(__file__).resolve().parent / "static"),
    )
    app.config["SECRET_KEY"] = FLASK_SECRET_KEY
    app.config["TESTING"] = testing
    app.config["PROJECT_ROOT"] = str(root_dir)

    app.add_template_filter(format_tanggal, "format_tanggal")
    app.add_template_filter(format_tanggal, "tanggal_id")
    app.add_template_filter(format_angka, "format_angka")
    app.add_template_filter(pecah_paragraf, "paragraphs")

    app.extensions["data_service"] = ResearchDataService(base_dir=root_dir)
    app.extensions["pipeline_service"] = PipelineService(base_dir=root_dir)
    app.extensions["visualization_service"] = VisualizationService(base_dir=root_dir)

    @app.context_processor
    def inject_layout_context():
        return {
            "app_name": "TextRank DetikSport",
            "app_tagline": "Sports News Analytics Dashboard",
            "source_url": BASE_URL,
            "max_articles": MAX_ARTICLES,
            "current_year": datetime.now().year,
        }

    register_blueprints(app)
    return app


app = create_app()


if __name__ == "__main__":
    app.run(host=FLASK_HOST, port=FLASK_PORT, debug=FLASK_DEBUG)
