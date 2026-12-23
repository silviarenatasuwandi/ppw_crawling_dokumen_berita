"""Modul visualisasi struktur graf kalimat TextRank menggunakan Matplotlib dan NetworkX.

Menampilkan seluruh node kalimat (termasuk node terisolasi berderajat 0), edge
hasil filtering (weight >= 0.2) dengan ketebalan proporsional bobot similarity,
label nilai Cosine Similarity pada setiap edge, serta pewarnaan dan ukuran node
berdasarkan skor PageRank aktual.
"""

from io import BytesIO
import json
import logging
import math
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.cm as cm
import matplotlib.colors as mcolors
from matplotlib.lines import Line2D
import matplotlib.pyplot as plt
import networkx as nx

logger = logging.getLogger(__name__)

DEFAULT_GRAPH_MIN_SIMILARITY = 0.20


def normalize_similarity_threshold(
    raw_value: Any,
    default: float = DEFAULT_GRAPH_MIN_SIMILARITY,
) -> tuple[float, str | None]:
    """Memvalidasi parameter threshold Cosine Similarity pada rentang 0.00 sampai 1.00."""
    if raw_value is None or str(raw_value).strip() == "":
        return float(default), None
    try:
        parsed = float(str(raw_value).strip())
    except (TypeError, ValueError):
        return float(default), (
            f"Nilai Minimum Cosine Similarity '{raw_value}' tidak valid; dikembalikan ke default {default:.2f}."
        )
    if math.isnan(parsed) or math.isinf(parsed) or parsed < 0.0 or parsed > 1.0:
        return float(default), (
            f"Nilai Minimum Cosine Similarity harus berada pada rentang 0.00–1.00; "
            f"dikembalikan ke default {default:.2f}."
        )
    return round(parsed, 2), None


def filter_article_graph_for_display(
    article_graph: dict[str, Any],
    min_similarity: float = DEFAULT_GRAPH_MIN_SIMILARITY,
) -> dict[str, Any]:
    """Menyaring edge visualisasi graph berdasarkan threshold tanpa mengubah artefak asli."""
    threshold, _ = normalize_similarity_threshold(min_similarity)
    nodes = list(article_graph.get("nodes", []))
    original_edges = list(article_graph.get("edges", []))
    filtered_edges = [edge for edge in original_edges if float(edge["weight"]) >= threshold]

    degree_map: dict[str, int] = {str(node["sentence_id"]): 0 for node in nodes}
    for edge in filtered_edges:
        src = str(edge["source"])
        tgt = str(edge["target"])
        degree_map[src] = degree_map.get(src, 0) + 1
        degree_map[tgt] = degree_map.get(tgt, 0) + 1

    isolated_nodes = [
        node for node in nodes if degree_map.get(str(node["sentence_id"]), 0) == 0
    ]
    research_threshold = float(article_graph.get("similarity_threshold", DEFAULT_GRAPH_MIN_SIMILARITY))
    orig_stats = article_graph.get("statistics", {})
    orig_isolated = int(
        orig_stats.get(
            "isolated_node_count",
            sum(1 for node in nodes if int(node.get("degree", 0)) == 0),
        )
    )

    filtered_article_graph = {
        **article_graph,
        "edges": filtered_edges,
    }
    return {
        "article_graph": filtered_article_graph,
        "nodes": nodes,
        "filtered_edges": filtered_edges,
        "isolated_nodes": isolated_nodes,
        "display_stats": {
            "total_nodes": len(nodes),
            "original_edge_count": len(original_edges),
            "filtered_edge_count": len(filtered_edges),
            "hidden_edge_count": len(original_edges) - len(filtered_edges),
            "filtered_isolated_node_count": len(isolated_nodes),
            "original_isolated_node_count": orig_isolated,
            "connected_node_count": len(nodes) - len(isolated_nodes),
            "research_threshold": research_threshold,
            "active_threshold": threshold,
        },
    }


def format_similarity_label(weight: float, decimals: int = 3) -> str:
    """Memformat bobot Cosine Similarity edge secara konsisten (2-3 desimal)."""
    if decimals not in (2, 3):
        raise ValueError("Jumlah angka desimal harus 2 atau 3.")
    return f"{float(weight):.{decimals}f}"


def build_edge_labels(graph: nx.Graph, decimals: int = 3) -> dict[tuple[str, str], str]:
    """Membangun mapping label nilai Cosine Similarity langsung dari atribut weight edge."""
    return {
        (u, v): format_similarity_label(float(attrs["weight"]), decimals=decimals)
        for u, v, attrs in graph.edges(data=True)
    }


def _build_nx_graph_with_pagerank(
    article_graph: dict[str, Any],
    pagerank_article: dict[str, Any] | None = None,
) -> nx.Graph:
    pr_map: dict[str, float] = {}
    if pagerank_article:
        for item in pagerank_article.get("ranked_sentences", []):
            pr_map[str(item["sentence_id"])] = float(item["pagerank_score"])

    g = nx.Graph(article_id=article_graph.get("article_id"), title=article_graph.get("title"))
    for node in article_graph.get("nodes", []):
        sid = str(node["sentence_id"])
        g.add_node(
            sid,
            sentence_index=int(node["sentence_index"]),
            pagerank_score=pr_map.get(sid, 0.0),
        )
    for edge in article_graph.get("edges", []):
        g.add_edge(str(edge["source"]), str(edge["target"]), weight=float(edge["weight"]))
    return g


def _separate_close_nodes(
    pos: dict[str, tuple[float, float]],
    node_list: list[str],
    min_dist: float,
    iterations: int = 40,
) -> dict[str, tuple[float, float]]:
    """Mendorong node yang terlalu berdekatan agar label node dan edge lebih terbaca."""
    coords = {n: [pos[n][0], pos[n][1]] for n in node_list}
    for _ in range(iterations):
        moved = False
        for i, u in enumerate(node_list):
            for v in node_list[i + 1 :]:
                dx = coords[v][0] - coords[u][0]
                dy = coords[v][1] - coords[u][1]
                dist = math.hypot(dx, dy)
                if dist < min_dist:
                    if dist < 1e-6:
                        dx, dy, dist = 0.01, 0.01, math.hypot(0.01, 0.01)
                    push = 0.5 * (min_dist - dist) / dist
                    coords[u][0] -= dx * push
                    coords[u][1] -= dy * push
                    coords[v][0] += dx * push
                    coords[v][1] += dy * push
                    moved = True
        if not moved:
            break
    return {n: (coords[n][0], coords[n][1]) for n in node_list}


def _compute_clean_layout(graph: nx.Graph, seed: int = 42) -> dict[str, tuple[float, float]]:
    """Menempatkan komponen terhubung dengan jarak aman dan isolated nodes di baris bawah."""
    isolated = sorted(
        [n for n in graph.nodes() if graph.degree(n) == 0],
        key=lambda n: graph.nodes[n]["sentence_index"],
    )
    connected = [n for n in graph.nodes() if graph.degree(n) > 0]

    pos: dict[str, tuple[float, float]] = {}
    if connected:
        sub = graph.subgraph(connected)
        k_val = 2.0 / math.sqrt(max(len(connected), 1))
        sub_pos = nx.spring_layout(sub, weight="weight", k=k_val, iterations=220, seed=seed)
        raw_pos = {n: (float(coords[0]), float(coords[1])) for n, coords in sub_pos.items()}
        min_node_dist = 0.28 if len(connected) <= 25 else 0.22
        pos.update(_separate_close_nodes(raw_pos, connected, min_dist=min_node_dist))

    if isolated:
        xs = [p[0] for p in pos.values()] if pos else [0.0]
        ys = [p[1] for p in pos.values()] if pos else [0.0]
        min_x, max_x = min(xs) - 0.15, max(xs) + 0.15
        span = max(max_x - min_x, 1.8)
        per_row = 14 if len(isolated) > 16 else len(isolated)
        row_count = math.ceil(len(isolated) / max(per_row, 1))
        for i, nid in enumerate(isolated):
            row_idx = i // max(per_row, 1)
            col_idx = i % max(per_row, 1)
            row_len = per_row if row_idx < row_count - 1 else (len(isolated) - row_idx * per_row)
            frac = (col_idx + 0.5) / max(row_len, 1)
            row_y = min(ys) - 0.35 - row_idx * 0.22
            pos[nid] = (min_x + frac * span, row_y)

    return pos


def _compute_edge_label_positions(
    graph: nx.Graph,
    pos: dict[str, tuple[float, float]],
) -> dict[tuple[str, str], tuple[float, float]]:
    """Menentukan posisi label di sekitar tengah garis sambil meminimalkan tabrakan."""
    node_coords = list(pos.values())
    placed_labels: list[tuple[float, float]] = []
    label_positions: dict[tuple[str, str], tuple[float, float]] = {}

    edges_sorted = sorted(
        graph.edges(data=True),
        key=lambda e: (
            -float(e[2]["weight"]),
            int(graph.nodes[e[0]]["sentence_index"]),
            int(graph.nodes[e[1]]["sentence_index"]),
        ),
    )

    candidate_params = [
        (0.50, 0.00),
        (0.42, 0.03),
        (0.58, -0.03),
        (0.46, -0.045),
        (0.54, 0.045),
        (0.36, 0.04),
        (0.64, -0.04),
    ]

    for u, v, _ in edges_sorted:
        x1, y1 = pos[u]
        x2, y2 = pos[v]
        dx, dy = x2 - x1, y2 - y1
        seg_len = math.hypot(dx, dy) or 1.0
        nx_perp, ny_perp = -dy / seg_len, dx / seg_len

        best_pt = ((x1 + x2) / 2.0, (y1 + y2) / 2.0)
        best_score = -1.0

        for t, perp_shift in candidate_params:
            cx = x1 + t * dx + perp_shift * nx_perp
            cy = y1 + t * dy + perp_shift * ny_perp

            min_node_gap = min(
                (math.hypot(cx - px, cy - py) for px, py in node_coords),
                default=1.0,
            )
            min_label_gap = min(
                (math.hypot(cx - lx, cy - ly) for lx, ly in placed_labels),
                default=1.0,
            )
            # Utamakan jarak aman dari label lain dan node, dengan penalti kecil jika menjauh dari tengah
            score = min(min_label_gap * 1.35, min_node_gap) - 0.15 * abs(t - 0.50) - 0.25 * abs(perp_shift)
            if score > best_score:
                best_score = score
                best_pt = (cx, cy)

        label_positions[(u, v)] = best_pt
        placed_labels.append(best_pt)

    return label_positions


def _build_article_graph_figure(
    article_graph: dict[str, Any],
    pagerank_article: dict[str, Any] | None = None,
    decimals: int = 3,
    min_similarity: float | None = None,
) -> tuple[matplotlib.figure.Figure, str]:
    """Membangun Figure Matplotlib untuk graf kalimat berbobot beserta label nilai edge."""
    aid = str(article_graph["article_id"])
    title = str(article_graph.get("title") or "")
    research_threshold = float(article_graph.get("similarity_threshold", DEFAULT_GRAPH_MIN_SIMILARITY))
    orig_edge_count = len(article_graph.get("edges", []))

    active_filter: float | None = None
    graph_input = article_graph
    if min_similarity is not None:
        filtered = filter_article_graph_for_display(article_graph, min_similarity=min_similarity)
        graph_input = filtered["article_graph"]
        active_filter = float(filtered["display_stats"]["active_threshold"])

    g = _build_nx_graph_with_pagerank(graph_input, pagerank_article)
    pos = _compute_clean_layout(g)

    scores = [g.nodes[n]["pagerank_score"] for n in g.nodes()]
    min_s = min(scores) if scores else 0.0
    max_s = max(scores) if scores else 1.0
    if max_s <= min_s:
        max_s = min_s + 1e-6

    norm = mcolors.Normalize(vmin=min_s, vmax=max_s)
    cmap = cm.YlOrRd

    connected_nodes = [n for n in g.nodes() if g.degree(n) > 0]
    isolated_nodes = [n for n in g.nodes() if g.degree(n) == 0]

    fig_size = (12.5, 8.8) if g.number_of_edges() <= 20 else (15.0, 10.6)
    fig, ax = plt.subplots(figsize=fig_size, dpi=200)

    # 1. Gambar edge dengan ketebalan proporsional terhadap bobot Cosine Similarity
    if g.number_of_edges() > 0:
        weights = [g[u][v]["weight"] for u, v in g.edges()]
        widths = [
            1.0 + 6.0 * (w - research_threshold) / max(1.0 - research_threshold, 0.1)
            for w in weights
        ]
        edge_collection = nx.draw_networkx_edges(
            g,
            pos,
            ax=ax,
            width=widths,
            edge_color="#64748B",
            alpha=0.65,
        )
        if edge_collection is not None:
            edge_collection.set_zorder(1)

    # 2. Gambar node terhubung dan isolated node
    if connected_nodes:
        c_scores = [g.nodes[n]["pagerank_score"] for n in connected_nodes]
        c_sizes = [280 + 1800 * ((s - min_s) / (max_s - min_s)) for s in c_scores]
        nodes_coll = nx.draw_networkx_nodes(
            g,
            pos,
            nodelist=connected_nodes,
            node_size=c_sizes,
            node_color=[cmap(norm(s)) for s in c_scores],
            edgecolors="#1E293B",
            linewidths=1.2,
            ax=ax,
        )
        if nodes_coll is not None:
            nodes_coll.set_zorder(2)

    if isolated_nodes:
        i_scores = [g.nodes[n]["pagerank_score"] for n in isolated_nodes]
        iso_coll = nx.draw_networkx_nodes(
            g,
            pos,
            nodelist=isolated_nodes,
            node_size=260,
            node_shape="D",
            node_color=[cmap(norm(s)) for s in i_scores],
            edgecolors="#0F172A",
            linewidths=1.2,
            ax=ax,
        )
        if iso_coll is not None:
            iso_coll.set_zorder(2)

    # 3. Label identitas node (S0, S1, ...)
    labels = {n: f"S{g.nodes[n]['sentence_index']}" for n in g.nodes()}
    node_label_texts = nx.draw_networkx_labels(
        g,
        pos,
        labels=labels,
        font_size=7.8,
        font_weight="bold",
        ax=ax,
    )
    for txt in node_label_texts.values():
        txt.set_zorder(3)

    # 4. Label nilai Cosine Similarity pada setiap garis penghubung (edge)
    if g.number_of_edges() > 0:
        edge_labels = build_edge_labels(g, decimals=decimals)
        edge_label_pos = _compute_edge_label_positions(g, pos)
        font_sz = 7.4 if g.number_of_edges() <= 20 else 6.4
        for (u, v), text_val in edge_labels.items():
            lx, ly = edge_label_pos[(u, v)]
            ax.text(
                lx,
                ly,
                text_val,
                fontsize=font_sz,
                fontweight="semibold",
                color="#0F172A",
                ha="center",
                va="center",
                zorder=4,
                bbox=dict(
                    boxstyle="round,pad=0.16",
                    facecolor="#FFFFFF",
                    edgecolor="#CBD5E1",
                    linewidth=0.6,
                    alpha=0.92,
                ),
            )

    sm = cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.02)
    cbar.set_label("Skor PageRank / TextRank", fontsize=9.5)

    edge_legend = (
        f"Edge Filter >= {active_filter:.2f} ({g.number_of_edges()}/{orig_edge_count} edge) — Tebal garis = bobot"
        if active_filter is not None
        else f"Edge Similarity >= {research_threshold} ({g.number_of_edges()} edge) — Tebal garis = bobot"
    )
    legend_handles = [
        Line2D(
            [0],
            [0],
            marker="o",
            color="w",
            label=f"Node Terhubung ({len(connected_nodes)}) — Ukuran & warna sesuai skor PageRank",
            markerfacecolor="#F97316",
            markeredgecolor="#1E293B",
            markersize=10,
        ),
        Line2D(
            [0],
            [0],
            marker="D",
            color="w",
            label=f"Isolated Node ({len(isolated_nodes)}) — Tetap dipertahankan tanpa edge",
            markerfacecolor="#FEF08A",
            markeredgecolor="#0F172A",
            markersize=9,
        ),
        Line2D(
            [0],
            [0],
            color="#64748B",
            lw=2.5,
            label=edge_legend,
        ),
        Line2D(
            [0],
            [0],
            marker="s",
            color="w",
            label="Angka pada garis (0.xxx) = Nilai Cosine Similarity pasangan kalimat",
            markerfacecolor="#FFFFFF",
            markeredgecolor="#94A3B8",
            markersize=9,
        ),
    ]
    if pos:
        xs = [float(coord[0]) for coord in pos.values()]
        ys = [float(coord[1]) for coord in pos.values()]
        x_span = max(max(xs) - min(xs), 1.0)
        y_span = max(max(ys) - min(ys), 1.0)
        ax.set_xlim(min(xs) - 0.10 * x_span, max(xs) + 0.10 * x_span)
        ax.set_ylim(min(ys) - 0.14 * y_span, max(ys) + 0.34 * y_span)

    ax.legend(handles=legend_handles, loc="upper left", frameon=True, fontsize=8.3)
    if active_filter is not None:
        subtitle = (
            f"(Node={g.number_of_nodes()} | Edge Ditampilkan={g.number_of_edges()}/{orig_edge_count} | "
            f"Isolated={len(isolated_nodes)} | Filter Min={active_filter:.2f} | "
            f"Threshold Penelitian={research_threshold})"
        )
    else:
        subtitle = (
            f"(Node={g.number_of_nodes()} | Edge={g.number_of_edges()} | Isolated={len(isolated_nodes)} | "
            f"Threshold={research_threshold} | Edge terbentuk saat Cosine Similarity >= {research_threshold})"
        )
    ax.set_title(
        f"Graf Kalimat TextRank — Artikel {aid}\n{title}\n{subtitle}",
        fontsize=10.5,
        fontweight="bold",
        pad=10,
    )
    ax.axis("off")

    fig.tight_layout()
    return fig, aid


def render_article_graph_png_bytes(
    article_graph: dict[str, Any],
    pagerank_article: dict[str, Any] | None = None,
    decimals: int = 3,
    min_similarity: float | None = DEFAULT_GRAPH_MIN_SIMILARITY,
) -> bytes:
    """Merender graf artikel terfilter ke bytes PNG di memori tanpa menulis ke disk."""
    fig, _ = _build_article_graph_figure(
        article_graph,
        pagerank_article=pagerank_article,
        decimals=decimals,
        min_similarity=min_similarity,
    )
    buf = BytesIO()
    try:
        fig.savefig(buf, format="png", dpi=200)
        return buf.getvalue()
    finally:
        plt.close(fig)


def plot_article_graph(
    article_graph: dict[str, Any],
    pagerank_article: dict[str, Any] | None = None,
    output_dir: str | Path = "reports/figures",
    decimals: int = 3,
    min_similarity: float | None = None,
) -> Path:
    """Membuat visualisasi graf kalimat berbobot beserta label nilai Cosine Similarity tiap edge."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    fig, aid = _build_article_graph_figure(
        article_graph,
        pagerank_article=pagerank_article,
        decimals=decimals,
        min_similarity=min_similarity,
    )
    target_path = out_dir / f"05_graph_similarity_{aid}.png"
    try:
        fig.savefig(target_path, dpi=200)
    finally:
        plt.close(fig)
    logger.info("Menyimpan visualisasi graph artikel %s ke %s.", aid, target_path)
    return target_path


def generate_graph_visualizations(
    graph_path: str | Path = "data/processed/graph_data.json",
    pagerank_path: str | Path = "data/processed/pagerank_scores.json",
    output_dir: str | Path = "reports/figures",
) -> list[Path]:
    """Menghasilkan visualisasi graf kalimat untuk seluruh artikel."""
    graph_file = Path(graph_path)
    if not graph_file.exists():
        raise FileNotFoundError(f"Berkas graph_data.json tidak ditemukan: {graph_file}")
    graph_data = json.loads(graph_file.read_text(encoding="utf-8"))

    pr_by_article: dict[str, dict[str, Any]] = {}
    pr_file = Path(pagerank_path)
    if pr_file.exists():
        pr_data = json.loads(pr_file.read_text(encoding="utf-8"))
        pr_by_article = {str(a["article_id"]): a for a in pr_data.get("articles", [])}

    return [
        plot_article_graph(
            art_graph,
            pagerank_article=pr_by_article.get(str(art_graph["article_id"])),
            output_dir=output_dir,
        )
        for art_graph in graph_data.get("articles", [])
    ]
