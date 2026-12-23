"""Modul perhitungan skor PageRank / TextRank pada graf kalimat berbobot.

Perhitungan dilakukan secara terpisah untuk setiap artikel menggunakan
NetworkX pagerank() pada graf tidak berarah berbobot hasil tahap Graph Filtering.
Node terisolasi (dangling nodes) tetap dipertahankan dan didistribusikan secara
uniform ke seluruh node dalam artikel agar jumlah skor per artikel bernilai 1.
"""

from datetime import datetime
import json
import logging
import math
from pathlib import Path
from typing import Any, Sequence

import networkx as nx

from config import DAMPING_FACTOR, MAX_ITERATIONS, PROCESSED_DATA_DIR, TOLERANCE

logger = logging.getLogger(__name__)


class PageRankConvergenceError(RuntimeError):
    """Kesalahan ketika iterasi PageRank gagal konvergen dalam batas max_iterations."""


class TextRankScorer:
    """Penghitung skor PageRank / TextRank per artikel pada graf kalimat berbobot."""

    def __init__(
        self,
        damping_factor: float = DAMPING_FACTOR,
        max_iterations: int = MAX_ITERATIONS,
        tolerance: float = TOLERANCE,
        processed_dir: str | Path = PROCESSED_DATA_DIR,
    ) -> None:
        if not (0.0 < float(damping_factor) < 1.0):
            raise ValueError(f"damping_factor harus di rentang (0, 1), ditemukan: {damping_factor}")
        if int(max_iterations) <= 0:
            raise ValueError(f"max_iterations harus > 0, ditemukan: {max_iterations}")
        if float(tolerance) <= 0.0:
            raise ValueError(f"tolerance harus > 0, ditemukan: {tolerance}")

        self.damping_factor = float(damping_factor)
        self.max_iterations = int(max_iterations)
        self.tolerance = float(tolerance)
        self.processed_dir = Path(processed_dir)

    @staticmethod
    def graph_from_serialized_article(article_graph_data: dict[str, Any]) -> nx.Graph:
        """Merekonstruksi objek nx.Graph tidak berarah berbobot dari entri graph_data.json."""
        if article_graph_data.get("is_directed"):
            raise ValueError("Graf artikel harus bersifat undirected.")

        graph = nx.Graph(
            article_id=article_graph_data.get("article_id"),
            url=article_graph_data.get("url"),
            title=article_graph_data.get("title"),
        )
        for node in article_graph_data.get("nodes", []):
            node_id = str(node.get("node_id") or node.get("sentence_id"))
            graph.add_node(
                node_id,
                article_id=node.get("article_id", article_graph_data.get("article_id")),
                sentence_id=node.get("sentence_id", node_id),
                sentence_index=int(node.get("sentence_index", 0)),
                original_sentence=node.get("original_sentence", ""),
                tokens=list(node.get("tokens") or []),
                stemmed_tokens=list(node.get("stemmed_tokens") or []),
                tfidf_vector_ref=dict(node.get("tfidf_vector_ref") or {}),
            )

        for edge in article_graph_data.get("edges", []):
            src = str(edge["source"])
            tgt = str(edge["target"])
            if src == tgt:
                raise ValueError(f"Self-loop terdeteksi pada serialized graph: {src}")
            weight = float(edge["weight"])
            if not math.isfinite(weight) or weight < 0.0:
                raise ValueError(f"Bobot edge tidak valid pada ({src}, {tgt}): {weight}")
            graph.add_edge(src, tgt, weight=weight, similarity_score=float(edge.get("similarity_score", weight)))

        return graph

    def _ensure_graph(self, graph_or_data: nx.Graph | dict[str, Any]) -> nx.Graph:
        if isinstance(graph_or_data, nx.Graph):
            return graph_or_data
        if isinstance(graph_or_data, dict):
            return self.graph_from_serialized_article(graph_or_data)
        raise TypeError("Input graf harus berupa nx.Graph atau dict dari graph_data.json.")

    def rank_sentences(
        self,
        graph: nx.Graph,
        scores: dict[Any, float],
    ) -> list[dict[str, Any]]:
        """Menggabungkan skor PageRank dengan metadata kalimat dan mengurutkan secara deterministik."""
        records: list[dict[str, Any]] = []
        default_aid = graph.graph.get("article_id")

        for node_id, attrs in graph.nodes(data=True):
            if node_id not in scores:
                raise KeyError(f"Node {node_id} tidak memiliki skor PageRank.")
            score = float(scores[node_id])
            degree = int(graph.degree(node_id))
            records.append(
                {
                    "article_id": attrs.get("article_id", default_aid),
                    "sentence_id": attrs.get("sentence_id", str(node_id)),
                    "sentence_index": int(attrs.get("sentence_index", 0)),
                    "original_sentence": attrs.get("original_sentence", ""),
                    "degree": degree,
                    "is_isolated": degree == 0,
                    "pagerank_score": score,
                }
            )

        # Urutkan descending berdasarkan pagerank_score, lalu ascending berdasarkan sentence_index
        records.sort(key=lambda item: (-item["pagerank_score"], item["sentence_index"]))
        for rank_pos, item in enumerate(records, start=1):
            item["rank"] = rank_pos

        return records

    @staticmethod
    def validate_pagerank_scores(
        graph: nx.Graph,
        ranked_sentences: Sequence[dict[str, Any]],
        sum_tolerance: float = 1e-5,
    ) -> dict[str, Any]:
        """Memvalidasi integritas jumlah skor, tidak negatif, urutan ranking, dan isolated nodes."""
        n = graph.number_of_nodes()
        if len(ranked_sentences) != n:
            raise ValueError(
                f"Jumlah skor ({len(ranked_sentences)}) != jumlah node graf ({n})."
            )

        if n == 0:
            return {
                "node_count": 0,
                "score_sum": 0.0,
                "all_finite": True,
                "all_non_negative": True,
                "sum_close_to_one": True,
                "ranks_unique": True,
                "sorted_correctly": True,
                "isolated_nodes_scored": True,
            }

        seen_sentence_ids: set[str] = set()
        seen_ranks: set[int] = set()
        scores: list[float] = []
        isolated_positive = True

        for idx, item in enumerate(ranked_sentences):
            sid = str(item.get("sentence_id"))
            if sid in seen_sentence_ids:
                raise ValueError(f"Duplikasi sentence_id pada hasil ranking: {sid}")
            seen_sentence_ids.add(sid)

            rank = int(item["rank"])
            if rank in seen_ranks or rank < 1 or rank > n:
                raise ValueError(f"Peringkat tidak valid atau duplikat: {rank}")
            seen_ranks.add(rank)

            score = float(item["pagerank_score"])
            if not math.isfinite(score):
                raise ValueError(f"Skor PageRank non-finite pada {sid}: {score}")
            if score < 0.0:
                raise ValueError(f"Skor PageRank negatif pada {sid}: {score}")
            if item.get("is_isolated") and score <= 0.0:
                isolated_positive = False
            scores.append(score)

            if idx > 0:
                prev = ranked_sentences[idx - 1]
                prev_score = float(prev["pagerank_score"])
                if score > prev_score:
                    raise ValueError("Urutan skor PageRank descending tidak konsisten.")
                if score == prev_score and int(item["sentence_index"]) < int(prev["sentence_index"]):
                    raise ValueError("Tie-breaking sentence_index ascending tidak konsisten.")

        if not isolated_positive:
            raise ValueError("Ditemukan isolated node yang tidak memperoleh skor positif.")

        expected_sids = {str(graph.nodes[nid].get("sentence_id", nid)) for nid in graph.nodes()}
        if seen_sentence_ids != expected_sids:
            raise ValueError("Set sentence_id hasil PageRank tidak cocok dengan node graf.")

        score_sum = sum(scores)
        if abs(score_sum - 1.0) > sum_tolerance:
            raise ValueError(f"Total skor PageRank ({score_sum}) tidak mendekati 1.0.")

        return {
            "node_count": n,
            "score_sum": score_sum,
            "all_finite": True,
            "all_non_negative": True,
            "sum_close_to_one": True,
            "ranks_unique": True,
            "sorted_correctly": True,
            "isolated_nodes_scored": True,
        }

    def calculate_article_pagerank(
        self,
        graph_or_data: nx.Graph | dict[str, Any],
    ) -> dict[str, Any]:
        """Menghitung skor PageRank berbobot dan peringkat kalimat untuk satu artikel."""
        graph = self._ensure_graph(graph_or_data)
        if graph.is_directed():
            raise ValueError("PageRank TextRank harus dijalankan pada graf tidak berarah (nx.Graph).")

        article_id = graph.graph.get("article_id")
        n = graph.number_of_nodes()
        edge_count = graph.number_of_edges()

        if n == 0:
            ranked: list[dict[str, Any]] = []
            validation = self.validate_pagerank_scores(graph, ranked)
            return {
                "article_id": article_id,
                "url": graph.graph.get("url"),
                "title": graph.graph.get("title"),
                "node_count": 0,
                "edge_count": 0,
                "isolated_node_count": 0,
                "total_score": 0.0,
                "min_score": 0.0,
                "max_score": 0.0,
                "mean_score": 0.0,
                "valid_score_count": 0,
                "validation": validation,
                "scores": {},
                "ranked_sentences": [],
            }

        for u, v, attrs in graph.edges(data=True):
            w = float(attrs.get("weight", float("nan")))
            if not math.isfinite(w) or w < 0.0:
                raise ValueError(f"Bobot edge tidak valid pada ({u}, {v}): {w}")

        # Redistribusi uniform eksplisit untuk dangling / isolated nodes
        uniform_dist = {node_id: 1.0 / n for node_id in graph.nodes()}

        try:
            if n == 1:
                only_node = next(iter(graph.nodes()))
                raw_scores = {only_node: 1.0}
            else:
                raw_scores = nx.pagerank(
                    graph,
                    alpha=self.damping_factor,
                    personalization=uniform_dist,
                    max_iter=self.max_iterations,
                    tol=self.tolerance,
                    weight="weight",
                    dangling=uniform_dist,
                )
        except nx.PowerIterationFailedConvergence as exc:
            msg = (
                f"PageRank gagal konvergen untuk article_id={article_id} "
                f"dalam {self.max_iterations} iterasi (tol={self.tolerance}): {exc}"
            )
            logger.error(msg)
            raise PageRankConvergenceError(msg) from exc

        ranked = self.rank_sentences(graph, raw_scores)
        validation = self.validate_pagerank_scores(graph, ranked)

        score_values = [item["pagerank_score"] for item in ranked]
        isolated_count = sum(1 for item in ranked if item["is_isolated"])

        return {
            "article_id": article_id,
            "url": graph.graph.get("url"),
            "title": graph.graph.get("title"),
            "node_count": n,
            "edge_count": edge_count,
            "isolated_node_count": isolated_count,
            "total_score": sum(score_values),
            "min_score": min(score_values),
            "max_score": max(score_values),
            "mean_score": sum(score_values) / n,
            "valid_score_count": len(score_values),
            "validation": validation,
            "scores": {item["sentence_id"]: item["pagerank_score"] for item in ranked},
            "ranked_sentences": ranked,
        }

    def calculate_all_pagerank(
        self,
        graphs_or_articles: dict[str, nx.Graph] | Sequence[dict[str, Any]],
    ) -> dict[str, Any]:
        """Menghitung PageRank secara terpisah untuk seluruh artikel."""
        items: list[nx.Graph | dict[str, Any]]
        if isinstance(graphs_or_articles, dict):
            items = list(graphs_or_articles.values())
        else:
            items = list(graphs_or_articles)

        article_results: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for item in items:
            aid = str(item.graph.get("article_id") if isinstance(item, nx.Graph) else item.get("article_id"))
            if aid in seen_ids:
                continue
            seen_ids.add(aid)
            article_results.append(self.calculate_article_pagerank(item))

        all_scores = [
            sent["pagerank_score"]
            for art in article_results
            for sent in art["ranked_sentences"]
        ]
        total_nodes = sum(art["node_count"] for art in article_results)
        total_edges = sum(art["edge_count"] for art in article_results)
        total_isolated = sum(art["isolated_node_count"] for art in article_results)
        total_valid = sum(art["valid_score_count"] for art in article_results)

        overall_stats = {
            "articles_processed": len(article_results),
            "total_nodes_scored": total_nodes,
            "total_valid_scores": total_valid,
            "total_edges": total_edges,
            "total_isolated_nodes": total_isolated,
            "min_score_overall": min(all_scores) if all_scores else 0.0,
            "max_score_overall": max(all_scores) if all_scores else 0.0,
            "mean_score_overall": (sum(all_scores) / len(all_scores)) if all_scores else 0.0,
        }

        return {
            "generated_at": datetime.now().isoformat(),
            "pagerank_config": {
                "algorithm": "NetworkX PageRank (TextRank)",
                "damping_factor": self.damping_factor,
                "max_iterations": self.max_iterations,
                "tolerance": self.tolerance,
                "weight_attribute": "weight",
                "graph_type": "undirected_weighted_graph",
                "dangling_node_handling": "uniform redistribution over all nodes in the same article",
                "per_article_isolation": True,
            },
            "overall_statistics": overall_stats,
            "articles": article_results,
        }

    @staticmethod
    def serialize_pagerank_scores(pagerank_results: dict[str, Any]) -> dict[str, Any]:
        """Menyiapkan struktur JSON hasil PageRank tanpa objek internal non-JSON."""
        serialized_articles = []
        for art in pagerank_results.get("articles", []):
            serialized_articles.append(
                {
                    "article_id": art["article_id"],
                    "url": art.get("url"),
                    "title": art.get("title"),
                    "node_count": art["node_count"],
                    "edge_count": art["edge_count"],
                    "isolated_node_count": art["isolated_node_count"],
                    "total_score": art["total_score"],
                    "min_score": art["min_score"],
                    "max_score": art["max_score"],
                    "mean_score": art["mean_score"],
                    "valid_score_count": art["valid_score_count"],
                    "validation": art["validation"],
                    "ranked_sentences": art["ranked_sentences"],
                }
            )
        return {
            "generated_at": pagerank_results.get("generated_at", datetime.now().isoformat()),
            "pagerank_config": pagerank_results.get("pagerank_config", {}),
            "overall_statistics": pagerank_results.get("overall_statistics", {}),
            "articles": serialized_articles,
        }

    def save_pagerank_scores(
        self,
        pagerank_payload: dict[str, Any],
        output_path: str | Path | None = None,
    ) -> Path:
        """Menyimpan hasil skor dan peringkat PageRank ke JSON."""
        target_path = (
            Path(output_path)
            if output_path
            else self.processed_dir / "pagerank_scores.json"
        )
        target_path.parent.mkdir(parents=True, exist_ok=True)
        serializable = self.serialize_pagerank_scores(pagerank_payload)
        target_path.write_text(
            json.dumps(serializable, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        logger.info(
            "Menyimpan skor PageRank untuk %s node dari %s artikel ke %s.",
            serializable.get("overall_statistics", {}).get("total_nodes_scored", 0),
            serializable.get("overall_statistics", {}).get("articles_processed", 0),
            target_path,
        )
        return target_path

    def calculate_from_graph_file(
        self,
        input_path: str | Path | None = None,
        output_path: str | Path | None = None,
    ) -> dict[str, Any]:
        """Membaca data/processed/graph_data.json, menghitung PageRank, dan menyimpan JSON."""
        source_path = (
            Path(input_path)
            if input_path
            else self.processed_dir / "graph_data.json"
        )
        if not source_path.exists():
            raise FileNotFoundError(f"Berkas graf hasil Tahap 9 tidak ditemukan: {source_path}")

        payload = json.loads(source_path.read_text(encoding="utf-8"))
        articles = payload.get("articles") if isinstance(payload, dict) else payload
        if not isinstance(articles, list):
            raise ValueError(f"Format JSON graph_data tidak valid: {source_path}")

        results = self.calculate_all_pagerank(articles)
        saved_path = self.save_pagerank_scores(results, output_path=output_path)
        results["output_file"] = str(saved_path)
        return results

    @staticmethod
    def save_article_pagerank_to_database(
        repository: Any,
        run_id: int,
        sentence_id_map: dict[int, int],
        node_id_map: dict[int, int],
        ranked_sentences: Sequence[dict[str, Any]],
    ) -> list[int]:
        """Menyimpan skor dan peringkat PageRank satu artikel ke tabel pagerank_scores."""
        db_rows = []
        for item in ranked_sentences:
            sent_idx = int(item["sentence_index"])
            if sent_idx not in sentence_id_map:
                raise KeyError(f"sentence_index {sent_idx} tidak ditemukan di sentence_id_map.")
            db_sentence_id = sentence_id_map[sent_idx]
            if db_sentence_id not in node_id_map:
                raise KeyError(f"db_sentence_id {db_sentence_id} tidak ditemukan di node_id_map.")

            db_rows.append(
                {
                    "node_id": node_id_map[db_sentence_id],
                    "sentence_id": db_sentence_id,
                    "pagerank_score": float(item["pagerank_score"]),
                    "rank_position": int(item["rank"]),
                }
            )
        return repository.insert_pagerank_scores(run_id=run_id, scores=db_rows)
