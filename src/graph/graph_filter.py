"""Modul penyaring edge pada graf TextRank berdasarkan SIMILARITY_THRESHOLD.

Edge dengan bobot similarity < threshold dihapus setelah graf awal dibangun,
sedangkan seluruh node (termasuk node terisolasi berderajat 0) serta bobot edge
yang lolos (>= threshold) tetap dipertahankan secara utuh.
"""

from datetime import datetime
import json
import logging
import math
from pathlib import Path
from typing import Any, Sequence

import networkx as nx

from config import PROCESSED_DATA_DIR, SIMILARITY_THRESHOLD
from src.graph.graph_builder import SentenceGraphBuilder

logger = logging.getLogger(__name__)


def filter_edges_by_threshold(
    graph: nx.Graph,
    threshold: float = SIMILARITY_THRESHOLD,
) -> nx.Graph:
    """Menyaring edge graf berdasarkan ambang batas bobot (pertahankan weight >= threshold).

    Seluruh node beserta atributnya (termasuk node terisolasi) dipertahankan tanpa modifikasi.
    """
    if graph.is_directed():
        raise ValueError("Graf harus bersifat undirected (nx.Graph).")
    if not math.isfinite(float(threshold)) or threshold < 0.0 or threshold > 1.0:
        raise ValueError(f"Threshold similarity tidak valid: {threshold}")

    filtered = nx.Graph(**graph.graph)
    for node_id, attrs in graph.nodes(data=True):
        filtered.add_node(node_id, **dict(attrs))

    for u, v, attrs in graph.edges(data=True):
        if u == v:
            continue
        weight = float(attrs.get("weight", attrs.get("similarity_score", 0.0)))
        if not math.isfinite(weight):
            raise ValueError(f"Bobot edge non-finite pada ({u}, {v}): {weight}")
        if weight >= float(threshold):
            filtered.add_edge(u, v, **dict(attrs))

    return filtered


def validate_filtered_graph(
    filtered_graph: nx.Graph,
    original_graph: nx.Graph | None = None,
    threshold: float = SIMILARITY_THRESHOLD,
) -> dict[str, Any]:
    """Memvalidasi seluruh syarat graf hasil filtering."""
    if filtered_graph.is_directed():
        raise ValueError("Graf hasil filtering harus bersifat undirected.")

    if nx.number_of_selfloops(filtered_graph) > 0:
        raise ValueError("Graf hasil filtering mengandung self-loop.")

    if original_graph is not None:
        if filtered_graph.number_of_nodes() != original_graph.number_of_nodes():
            raise ValueError(
                f"Jumlah node berubah setelah filtering: {filtered_graph.number_of_nodes()} != {original_graph.number_of_nodes()}."
            )
        if set(filtered_graph.nodes()) != set(original_graph.nodes()):
            raise ValueError("Identitas node berubah setelah filtering.")
        for node_id in original_graph.nodes():
            if filtered_graph.nodes[node_id] != original_graph.nodes[node_id]:
                raise ValueError(f"Atribut node {node_id} berubah setelah filtering.")

    article_ids = {
        attrs.get("article_id")
        for _, attrs in filtered_graph.nodes(data=True)
        if attrs.get("article_id") is not None
    }
    if len(article_ids) > 1:
        raise ValueError(f"Graf hasil filtering mencampur artikel: {article_ids}")

    for u, v, attrs in filtered_graph.edges(data=True):
        if u == v:
            raise ValueError(f"Self-loop ditemukan pada {u}.")
        art_u = filtered_graph.nodes[u].get("article_id")
        art_v = filtered_graph.nodes[v].get("article_id")
        if art_u is not None and art_v is not None and art_u != art_v:
            raise ValueError(f"Edge lintas artikel ditemukan: ({u}, {v}).")

        weight = float(attrs.get("weight", float("nan")))
        if not math.isfinite(weight):
            raise ValueError(f"Bobot edge non-finite pada ({u}, {v}).")
        if weight < float(threshold):
            raise ValueError(
                f"Edge ({u}, {v}) memiliki bobot {weight} < threshold {threshold}."
            )
        if original_graph is not None:
            if not original_graph.has_edge(u, v):
                raise ValueError(f"Edge fiktif ({u}, {v}) tidak ada pada graf awal.")
            orig_weight = float(original_graph[u][v]["weight"])
            if weight != orig_weight:
                raise ValueError(
                    f"Bobot edge ({u}, {v}) berubah: {weight} != {orig_weight}."
                )

    isolated_nodes = list(nx.isolates(filtered_graph))
    return {
        "is_undirected": True,
        "nodes_preserved": True,
        "isolated_nodes_preserved": True,
        "isolated_node_count": len(isolated_nodes),
        "no_self_loops": True,
        "no_duplicate_edges": True,
        "no_cross_article_edges": True,
        "all_edges_above_threshold": True,
        "all_finite": True,
    }


def get_graph_statistics(
    filtered_graph: nx.Graph,
    original_graph: nx.Graph | None = None,
    threshold: float = SIMILARITY_THRESHOLD,
    article_id: Any | None = None,
) -> dict[str, Any]:
    """Menghitung metrik statistik graf sebelum dan sesudah filtering."""
    resolved_aid = article_id if article_id is not None else filtered_graph.graph.get("article_id")
    node_count = filtered_graph.number_of_nodes()
    edge_before = original_graph.number_of_edges() if original_graph is not None else filtered_graph.number_of_edges()
    edge_after = filtered_graph.number_of_edges()
    removed_edges = edge_before - edge_after
    isolated_count = len(list(nx.isolates(filtered_graph)))

    degrees = [deg for _, deg in filtered_graph.degree()]
    avg_degree = (sum(degrees) / node_count) if node_count > 0 else 0.0
    density = float(nx.density(filtered_graph)) if node_count > 1 else 0.0

    weights = [float(attrs["weight"]) for _, _, attrs in filtered_graph.edges(data=True)]
    avg_weight = (sum(weights) / len(weights)) if weights else 0.0
    min_weight = min(weights) if weights else 0.0
    max_weight = max(weights) if weights else 0.0

    non_zero_before = (
        sum(1 for _, _, attrs in original_graph.edges(data=True) if float(attrs.get("weight", 0.0)) > 0.0)
        if original_graph is not None
        else sum(1 for w in weights if w > 0.0)
    )

    return {
        "article_id": resolved_aid,
        "node_count": node_count,
        "edge_count_before_filtering": edge_before,
        "non_zero_edge_count_before_filtering": non_zero_before,
        "edge_count_after_filtering": edge_after,
        "removed_edge_count": removed_edges,
        "isolated_node_count": isolated_count,
        "average_degree": avg_degree,
        "density": density,
        "average_edge_weight": avg_weight,
        "minimum_edge_weight": min_weight,
        "maximum_edge_weight": max_weight,
        "similarity_threshold": float(threshold),
    }


def filter_article_graph(
    graph: nx.Graph,
    threshold: float = SIMILARITY_THRESHOLD,
    article_id: Any | None = None,
) -> dict[str, Any]:
    """Menyaring graf satu artikel, memvalidasinya, dan menghitung statistiknya."""
    filtered = filter_edges_by_threshold(graph, threshold=threshold)
    validation = validate_filtered_graph(filtered, original_graph=graph, threshold=threshold)
    stats = get_graph_statistics(
        filtered,
        original_graph=graph,
        threshold=threshold,
        article_id=article_id,
    )
    return {
        "article_id": stats["article_id"],
        "url": filtered.graph.get("url"),
        "title": filtered.graph.get("title"),
        "graph": filtered,
        "validation": validation,
        "statistics": stats,
    }


def filter_all_graphs(
    graphs_by_article: dict[str, nx.Graph] | Sequence[dict[str, Any]],
    threshold: float = SIMILARITY_THRESHOLD,
) -> dict[str, Any]:
    """Menyaring graf seluruh artikel dan menyusun statistik per artikel serta agregat."""
    items: list[tuple[str, nx.Graph]] = []
    if isinstance(graphs_by_article, dict):
        for aid, g in graphs_by_article.items():
            items.append((str(aid), g))
    else:
        for entry in graphs_by_article:
            items.append((str(entry["article_id"]), entry["graph"]))

    article_entries: list[dict[str, Any]] = []
    per_article_stats: list[dict[str, Any]] = []
    filtered_graphs_map: dict[str, nx.Graph] = {}

    all_retained_weights: list[float] = []
    for aid, orig_graph in items:
        res = filter_article_graph(orig_graph, threshold=threshold, article_id=orig_graph.graph.get("article_id", aid))
        filtered_graph = res["graph"]
        filtered_graphs_map[aid] = filtered_graph

        all_retained_weights.extend(
            float(attrs["weight"]) for _, _, attrs in filtered_graph.edges(data=True)
        )
        serialized = SentenceGraphBuilder.serialize_graph(filtered_graph)
        article_entries.append(
            {
                "article_id": res["article_id"],
                "url": res["url"],
                "title": res["title"],
                "similarity_threshold": float(threshold),
                "validation": res["validation"],
                "statistics": res["statistics"],
                **serialized,
            }
        )
        per_article_stats.append(res["statistics"])

    total_nodes = sum(s["node_count"] for s in per_article_stats)
    total_before = sum(s["edge_count_before_filtering"] for s in per_article_stats)
    total_non_zero_before = sum(s["non_zero_edge_count_before_filtering"] for s in per_article_stats)
    total_after = sum(s["edge_count_after_filtering"] for s in per_article_stats)
    total_removed = sum(s["removed_edge_count"] for s in per_article_stats)
    total_isolated = sum(s["isolated_node_count"] for s in per_article_stats)

    overall_stats = {
        "articles_processed": len(per_article_stats),
        "similarity_threshold": float(threshold),
        "total_nodes": total_nodes,
        "total_edges_before_filtering": total_before,
        "total_non_zero_edges_before_filtering": total_non_zero_before,
        "total_edges_after_filtering": total_after,
        "total_removed_edges": total_removed,
        "total_isolated_nodes": total_isolated,
        "average_degree_overall": (2.0 * total_after / total_nodes) if total_nodes else 0.0,
        "average_density_per_article": (
            sum(s["density"] for s in per_article_stats) / len(per_article_stats)
            if per_article_stats
            else 0.0
        ),
        "average_edge_weight_overall": (
            sum(all_retained_weights) / len(all_retained_weights)
            if all_retained_weights
            else 0.0
        ),
        "minimum_edge_weight_overall": min(all_retained_weights) if all_retained_weights else 0.0,
        "maximum_edge_weight_overall": max(all_retained_weights) if all_retained_weights else 0.0,
    }

    return {
        "generated_at": datetime.now().isoformat(),
        "similarity_threshold": float(threshold),
        "overall_statistics": overall_stats,
        "per_article_statistics": per_article_stats,
        "articles": article_entries,
        "filtered_graphs_by_article": filtered_graphs_map,
    }


class SentenceGraphFilter:
    """Wrapper berbasis class untuk filtering graf dan penyimpanan output JSON/database."""

    def __init__(
        self,
        threshold: float = SIMILARITY_THRESHOLD,
        processed_dir: str | Path = PROCESSED_DATA_DIR,
    ) -> None:
        self.threshold = float(threshold)
        self.processed_dir = Path(processed_dir)

    def filter_edges_by_threshold(self, graph: nx.Graph) -> nx.Graph:
        return filter_edges_by_threshold(graph, threshold=self.threshold)

    def filter_article_graph(self, graph: nx.Graph, article_id: Any | None = None) -> dict[str, Any]:
        return filter_article_graph(graph, threshold=self.threshold, article_id=article_id)

    def filter_all_graphs(
        self,
        graphs_by_article: dict[str, nx.Graph] | Sequence[dict[str, Any]],
    ) -> dict[str, Any]:
        return filter_all_graphs(graphs_by_article, threshold=self.threshold)

    @staticmethod
    def validate_filtered_graph(
        filtered_graph: nx.Graph,
        original_graph: nx.Graph | None = None,
        threshold: float = SIMILARITY_THRESHOLD,
    ) -> dict[str, Any]:
        return validate_filtered_graph(filtered_graph, original_graph=original_graph, threshold=threshold)

    @staticmethod
    def get_graph_statistics(
        filtered_graph: nx.Graph,
        original_graph: nx.Graph | None = None,
        threshold: float = SIMILARITY_THRESHOLD,
        article_id: Any | None = None,
    ) -> dict[str, Any]:
        return get_graph_statistics(
            filtered_graph,
            original_graph=original_graph,
            threshold=threshold,
            article_id=article_id,
        )

    def process_and_save(
        self,
        similarity_path: str | Path | None = None,
        sentences_path: str | Path | None = None,
        vectors_path: str | Path | None = None,
        graph_output_path: str | Path | None = None,
        stats_output_path: str | Path | None = None,
        include_zero_weight: bool = True,
    ) -> dict[str, Any]:
        """Membangun graf dari berkas Stage 6-8, memfilter edge, dan menyimpan graph_data.json + graph_statistics.json."""
        builder = SentenceGraphBuilder(processed_dir=self.processed_dir)
        built = builder.build_from_similarity_file(
            similarity_path=similarity_path,
            sentences_path=sentences_path,
            vectors_path=vectors_path,
            save_to_file=False,
            include_zero_weight=include_zero_weight,
        )
        filtered_result = self.filter_all_graphs(built["graphs_by_article"])

        graph_target = (
            Path(graph_output_path)
            if graph_output_path
            else self.processed_dir / "graph_data.json"
        )
        stats_target = (
            Path(stats_output_path)
            if stats_output_path
            else self.processed_dir / "graph_statistics.json"
        )
        graph_target.parent.mkdir(parents=True, exist_ok=True)
        stats_target.parent.mkdir(parents=True, exist_ok=True)

        graph_payload = {
            "generated_at": filtered_result["generated_at"],
            "graph_type": "undirected_weighted_graph",
            "similarity_threshold": self.threshold,
            "overall_statistics": filtered_result["overall_statistics"],
            "articles": filtered_result["articles"],
        }
        stats_payload = {
            "generated_at": filtered_result["generated_at"],
            "similarity_threshold": self.threshold,
            "overall_statistics": filtered_result["overall_statistics"],
            "per_article_statistics": filtered_result["per_article_statistics"],
        }

        graph_target.write_text(
            json.dumps(graph_payload, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        stats_target.write_text(
            json.dumps(stats_payload, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )

        filtered_result["graph_output_file"] = str(graph_target)
        filtered_result["statistics_output_file"] = str(stats_target)
        return filtered_result

    @staticmethod
    def save_filtered_graph_to_database(
        repository: Any,
        run_id: int,
        sentence_id_map: dict[int, int],
        filtered_graph: nx.Graph,
    ) -> dict[str, Any]:
        """Menyimpan node dan edge graf hasil filtering ke tabel graph_nodes dan graph_edges."""
        db_sentence_ids = [
            sentence_id_map[int(attrs["sentence_index"])]
            for _, attrs in sorted(
                filtered_graph.nodes(data=True),
                key=lambda item: int(item[1].get("sentence_index", 0)),
            )
        ]
        node_map = repository.insert_graph_nodes(run_id=run_id, sentence_ids=db_sentence_ids)

        edge_rows = []
        for u, v, attrs in filtered_graph.edges(data=True):
            idx_u = int(filtered_graph.nodes[u]["sentence_index"])
            idx_v = int(filtered_graph.nodes[v]["sentence_index"])
            db_node_u = node_map[sentence_id_map[idx_u]]
            db_node_v = node_map[sentence_id_map[idx_v]]
            edge_rows.append(
                {
                    "source_node_id": db_node_u,
                    "target_node_id": db_node_v,
                    "weight": float(attrs["weight"]),
                }
            )

        edge_ids = repository.insert_graph_edges(run_id=run_id, edges=edge_rows)
        return {"node_map": node_map, "edge_ids": edge_ids}
