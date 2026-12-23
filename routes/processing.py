"""Blueprint tahapan Preprocessing, TF-IDF, Cosine Similarity, Graph, dan PageRank."""

from io import BytesIO

from flask import Blueprint, abort, current_app, make_response, render_template, request, send_file

from config import SIMILARITY_THRESHOLD
from services.data_service import ArtifactLoadError
from visualization.graph_visualization import (
    DEFAULT_GRAPH_MIN_SIMILARITY,
    filter_article_graph_for_display,
    normalize_similarity_threshold,
    render_article_graph_png_bytes,
)
from visualization.similarity_visualizer import render_similarity_heatmap_png_bytes

processing_bp = Blueprint("processing", __name__)


def _select_article_by_id(articles: list[dict], requested_id: str | None) -> dict | None:
    if not articles:
        return None
    if requested_id:
        match = next((a for a in articles if str(a.get("article_id")) == str(requested_id).strip()), None)
        if match is not None:
            return match
    return articles[0]


@processing_bp.route("/preprocessing")
def preprocessing_view():
    data_service = current_app.extensions["data_service"]
    selected_id = request.args.get("article_id")

    try:
        processed_list = data_service.get_processed_articles()
        sentences_payload = data_service.get_article_sentences()
        error = None
    except ArtifactLoadError as exc:
        return render_template(
            "processing/preprocessing.html",
            articles=[],
            selected_article=None,
            segmented_article=None,
            statistics={},
            error=str(exc),
            page_title="Preprocessing & Segmentasi",
        )

    selected_article = _select_article_by_id(processed_list, selected_id)
    segmented_article = None
    if selected_article is not None:
        aid = str(selected_article["article_id"])
        segmented_article = next(
            (a for a in sentences_payload.get("articles", []) if str(a.get("article_id")) == aid),
            None,
        )

    return render_template(
        "processing/preprocessing.html",
        articles=processed_list,
        selected_article=selected_article,
        segmented_article=segmented_article,
        statistics=sentences_payload.get("statistics", {}),
        error=None,
        page_title="Preprocessing & Segmentasi Kalimat",
    )


@processing_bp.route("/tfidf")
def tfidf_view():
    data_service = current_app.extensions["data_service"]
    selected_id = request.args.get("article_id")

    try:
        vectors_payload = data_service.get_sentence_vectors()
    except ArtifactLoadError as exc:
        return render_template(
            "processing/tfidf.html",
            articles=[],
            selected_article=None,
            top_terms=[],
            config_info={},
            statistics={},
            error=str(exc),
            page_title="Pembobotan TF-IDF",
        )

    articles = vectors_payload.get("articles", [])
    selected_article = _select_article_by_id(articles, selected_id)
    top_terms: list[dict] = []

    if selected_article:
        vocab = selected_article.get("vocabulary", [])
        sentences = selected_article.get("sentences", [])
        idf_values = selected_article.get("idf_values", [])
        if vocab and sentences:
            accum = [0.0] * len(vocab)
            df_counts = [0] * len(vocab)
            for sent in sentences:
                vec = sent.get("tfidf_vector", [])
                for i, val in enumerate(vec):
                    if val > 0.0:
                        accum[i] += float(val)
                        df_counts[i] += 1
            ranked_idx = sorted(range(len(vocab)), key=lambda i: -accum[i])[:20]
            top_terms = [
                {
                    "term": vocab[i],
                    "idf": idf_values[i] if i < len(idf_values) else 0.0,
                    "sentence_freq": df_counts[i],
                    "total_tfidf": accum[i],
                }
                for i in ranked_idx
            ]

    return render_template(
        "processing/tfidf.html",
        articles=articles,
        selected_article=selected_article,
        top_terms=top_terms,
        config_info=vectors_payload.get("vectorizer_config", {}),
        statistics=vectors_payload.get("statistics", {}),
        error=None,
        page_title="Pembobotan Kata TF-IDF",
    )


@processing_bp.route("/similarity")
def similarity_view():
    data_service = current_app.extensions["data_service"]
    selected_id = request.args.get("article_id")

    try:
        sim_payload = data_service.get_similarity_scores()
    except ArtifactLoadError as exc:
        return render_template(
            "processing/similarity.html",
            articles=[],
            selected_article=None,
            top_pairs=[],
            matrix_preview=[],
            statistics={},
            similarity_threshold=SIMILARITY_THRESHOLD,
            error=str(exc),
            page_title="Cosine Similarity",
        )

    articles = sim_payload.get("articles", [])
    selected_article = _select_article_by_id(articles, selected_id)
    top_pairs = []
    matrix_preview = []
    if selected_article:
        pairs = list(selected_article.get("pairs", []))
        top_pairs = sorted(pairs, key=lambda p: -float(p["similarity_score"]))[:30]
        full_matrix = selected_article.get("similarity_matrix", [])
        # Cuplikan 12x12 awal matriks untuk keterbacaan tabel web; matriks penuh divisualisasikan pada heatmap PNG
        matrix_preview = [row[:12] for row in full_matrix[:12]]

    return render_template(
        "processing/similarity.html",
        articles=articles,
        selected_article=selected_article,
        top_pairs=top_pairs,
        matrix_preview=matrix_preview,
        statistics=sim_payload.get("statistics", {}),
        similarity_threshold=SIMILARITY_THRESHOLD,
        error=None,
        page_title="Perhitungan Cosine Similarity",
    )


@processing_bp.route("/similarity/figure/04_similarity_heatmap_<article_id>.png")
def similarity_figure(article_id: str):
    """Menyajikan heatmap PNG Cosine Similarity secara dinamis untuk artikel mana pun."""
    data_service = current_app.extensions["data_service"]
    try:
        sim_payload = data_service.get_similarity_scores()
    except ArtifactLoadError:
        abort(404)

    article_sim = next(
        (a for a in sim_payload.get("articles", []) if str(a.get("article_id")) == str(article_id).strip()),
        None,
    )
    if article_sim is None:
        abort(404)

    png_bytes = render_similarity_heatmap_png_bytes(article_sim)
    response = make_response(send_file(BytesIO(png_bytes), mimetype="image/png"))
    response.headers["Cache-Control"] = "no-store"
    return response


@processing_bp.route("/graph")
def graph_view():
    data_service = current_app.extensions["data_service"]
    selected_id = request.args.get("article_id")
    raw_threshold = request.args.get("min_similarity", request.args.get("threshold"))
    active_threshold, filter_warning = normalize_similarity_threshold(raw_threshold)

    try:
        graph_payload = data_service.get_graph_data()
        stats_payload = data_service.get_graph_statistics()
    except ArtifactLoadError as exc:
        return render_template(
            "processing/graph.html",
            articles=[],
            selected_article=None,
            filtered_edges=[],
            isolated_nodes=[],
            display_stats={},
            active_threshold=DEFAULT_GRAPH_MIN_SIMILARITY,
            filter_warning=filter_warning,
            overall_stats={},
            per_article_stats=[],
            error=str(exc),
            page_title="Graph TextRank",
        )

    articles = graph_payload.get("articles", [])
    selected_article = _select_article_by_id(articles, selected_id)
    filtered_edges = []
    isolated_nodes = []
    display_stats = {}
    if selected_article:
        filtered = filter_article_graph_for_display(selected_article, min_similarity=active_threshold)
        filtered_edges = filtered["filtered_edges"]
        isolated_nodes = filtered["isolated_nodes"]
        display_stats = filtered["display_stats"]

    return render_template(
        "processing/graph.html",
        articles=articles,
        selected_article=selected_article,
        filtered_edges=filtered_edges,
        isolated_nodes=isolated_nodes,
        display_stats=display_stats,
        active_threshold=active_threshold,
        filter_warning=filter_warning,
        overall_stats=stats_payload.get("overall_statistics", {}),
        per_article_stats=stats_payload.get("per_article_statistics", []),
        error=None,
        page_title="Graph Construction & Filtering",
    )


@processing_bp.route("/graph/figure/05_graph_similarity_<article_id>.png")
def graph_figure(article_id: str):
    """Menyajikan gambar PNG graf artikel yang difilter secara dinamis berdasarkan min_similarity."""
    data_service = current_app.extensions["data_service"]
    raw_threshold = request.args.get("min_similarity", request.args.get("threshold"))
    active_threshold, _ = normalize_similarity_threshold(raw_threshold)

    try:
        graph_payload = data_service.get_graph_data()
    except ArtifactLoadError:
        abort(404)

    article_graph = next(
        (a for a in graph_payload.get("articles", []) if str(a.get("article_id")) == str(article_id).strip()),
        None,
    )
    if article_graph is None:
        abort(404)

    pr_article = None
    try:
        pr_payload = data_service.get_pagerank_scores()
        pr_article = next(
            (a for a in pr_payload.get("articles", []) if str(a.get("article_id")) == str(article_id).strip()),
            None,
        )
    except ArtifactLoadError:
        pr_article = None

    png_bytes = render_article_graph_png_bytes(
        article_graph,
        pagerank_article=pr_article,
        decimals=3,
        min_similarity=active_threshold,
    )
    response = make_response(send_file(BytesIO(png_bytes), mimetype="image/png"))
    response.headers["Cache-Control"] = "no-store"
    return response


@processing_bp.route("/pagerank")
def pagerank_view():
    data_service = current_app.extensions["data_service"]
    selected_id = request.args.get("article_id")

    try:
        pr_payload = data_service.get_pagerank_scores()
    except ArtifactLoadError as exc:
        return render_template(
            "processing/pagerank.html",
            articles=[],
            selected_article=None,
            pagerank_config={},
            overall_stats={},
            error=str(exc),
            page_title="Skor PageRank",
        )

    articles = pr_payload.get("articles", [])
    selected_article = _select_article_by_id(articles, selected_id)

    return render_template(
        "processing/pagerank.html",
        articles=articles,
        selected_article=selected_article,
        pagerank_config=pr_payload.get("pagerank_config", {}),
        overall_stats=pr_payload.get("overall_statistics", {}),
        error=None,
        page_title="Skor PageRank / TextRank",
    )
