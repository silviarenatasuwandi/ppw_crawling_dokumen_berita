"""Modul pembentuk graf kalimat berbobot menggunakan NetworkX.

Setiap artikel direpresentasikan sebagai graf tidak berarah (undirected graph)
terpisah dengan node berupa kalimat dan edge berbobot nilai Cosine Similarity.
"""

from datetime import datetime
import json
import logging
import math
from pathlib import Path
from typing import Any, Sequence

import networkx as nx

from config import PROCESSED_DATA_DIR

logger = logging.getLogger(__name__)


class SentenceGraphBuilder:
    """Pembangun graf kalimat TextRank berbasis NetworkX untuk setiap artikel."""

    def __init__(self, processed_dir: str | Path = PROCESSED_DATA_DIR) -> None:
        self.processed_dir = Path(processed_dir)

    @staticmethod
    def _resolve_node_id(sentence: dict[str, Any]) -> str:
        sid = sentence.get("sentence_id")
        if sid is not None and str(sid).strip():
            return str(sid).strip()
        aid = sentence.get("article_id", "unknown")
        idx = sentence.get("sentence_index", 0)
        return f"{aid}_{idx}"

    def create_nodes(
        self,
        graph: nx.Graph,
        sentences: Sequence[dict[str, Any]],
        vectors_by_sentence: dict[str, dict[str, Any]] | None = None,
    ) -> nx.Graph:
        """Menambahkan setiap kalimat artikel sebagai satu node dengan atribut lengkap."""
        vectors_lookup = vectors_by_sentence or {}
        for sent in sentences:
            node_id = self._resolve_node_id(sent)
            if graph.has_node(node_id):
                raise ValueError(f"Duplikasi node kalimat terdeteksi: {node_id}")

            vec_entry = vectors_lookup.get(node_id, {})
            tfidf_vec = sent.get("tfidf_vector") or vec_entry.get("tfidf_vector") or []
            vector_norm = sent.get("vector_norm")
            if vector_norm is None:
                vector_norm = vec_entry.get("vector_norm", 0.0)
            non_zero = sent.get("non_zero_features") or vec_entry.get("non_zero_features") or []

            tfidf_ref = {
                "sentence_id": node_id,
                "vector_dimension": len(tfidf_vec),
                "vector_norm": float(vector_norm) if vector_norm is not None else 0.0,
                "non_zero_count": len(non_zero),
            }

            graph.add_node(
                node_id,
                article_id=sent.get("article_id"),
                sentence_id=node_id,
                sentence_index=int(sent.get("sentence_index", 0)),
                original_sentence=sent.get("original_sentence", ""),
                tokens=list(sent.get("tokens") or vec_entry.get("tokens") or []),
                stemmed_tokens=list(sent.get("stemmed_tokens") or vec_entry.get("stemmed_tokens") or []),
                tfidf_vector_ref=tfidf_ref,
            )
        return graph

    def create_edges(
        self,
        graph: nx.Graph,
        pairs: Sequence[dict[str, Any]],
        include_zero_weight: bool = True,
    ) -> nx.Graph:
        """Menambahkan edge berbobot Cosine Similarity antar node kalimat dalam artikel sama."""
        seen_edges: set[tuple[str, str]] = set()
        for pair in pairs:
            src = str(pair.get("sentence_id_1") or "").strip()
            tgt = str(pair.get("sentence_id_2") or "").strip()
            if not src or not tgt:
                raise ValueError("Pasangan edge harus memiliki sentence_id_1 dan sentence_id_2.")
            if src == tgt:
                raise ValueError(f"Self-loop tidak diperbolehkan pada node: {src}")
            if not graph.has_node(src) or not graph.has_node(tgt):
                raise ValueError(f"Node edge tidak ditemukan di graph artikel: ({src}, {tgt})")

            art_src = graph.nodes[src].get("article_id")
            art_tgt = graph.nodes[tgt].get("article_id")
            if art_src is not None and art_tgt is not None and art_src != art_tgt:
                raise ValueError(f"Tidak boleh menghubungkan node lintas artikel: {art_src} != {art_tgt}")

            edge_key = (src, tgt) if src < tgt else (tgt, src)
            if edge_key in seen_edges:
                raise ValueError(f"Edge duplikat terdeteksi: {edge_key}")
            seen_edges.add(edge_key)

            weight = float(pair.get("similarity_score", 0.0))
            if not math.isfinite(weight):
                raise ValueError(f"Bobot similarity tidak valid (non-finite): {weight}")
            if weight < 0.0 or weight > 1.0:
                raise ValueError(f"Bobot edge di luar rentang [0, 1]: {weight}")

            if not include_zero_weight and weight == 0.0:
                continue

            graph.add_edge(src, tgt, weight=weight, similarity_score=weight)
        return graph

    @staticmethod
    def validate_graph(
        graph: nx.Graph,
        expected_node_count: int | None = None,
        expected_article_id: Any | None = None,
    ) -> dict[str, Any]:
        """Memvalidasi properti struktur graf awal sebelum filtering."""
        if graph.is_directed():
            raise ValueError("Graf harus bersifat undirected (nx.Graph).")

        if nx.number_of_selfloops(graph) > 0:
            raise ValueError("Graf tidak boleh mengandung self-loop.")

        if expected_node_count is not None and graph.number_of_nodes() != expected_node_count:
            raise ValueError(
                f"Jumlah node ({graph.number_of_nodes()}) != jumlah kalimat ({expected_node_count})."
            )

        article_ids = set()
        for node_id, attrs in graph.nodes(data=True):
            aid = attrs.get("article_id")
            if aid is not None:
                article_ids.add(aid)
            if expected_article_id is not None and aid != expected_article_id:
                raise ValueError(f"Node {node_id} berasal dari artikel berbeda: {aid} != {expected_article_id}")

        if len(article_ids) > 1:
            raise ValueError(f"Graf mencampur lebih dari satu artikel: {article_ids}")

        for u, v, attrs in graph.edges(data=True):
            if u == v:
                raise ValueError(f"Self-loop terdeteksi pada {u}.")
            weight = float(attrs.get("weight", float("nan")))
            sim = float(attrs.get("similarity_score", float("nan")))
            if not (math.isfinite(weight) and math.isfinite(sim)):
                raise ValueError(f"Bobot edge non-finite pada ({u}, {v}).")
            if weight < 0.0 or weight > 1.0:
                raise ValueError(f"Bobot edge ({u}, {v}) di luar [0, 1]: {weight}")
            if weight != sim:
                raise ValueError(f"Bobot edge ({u}, {v}) tidak konsisten dengan similarity_score.")

        return {
            "is_undirected": True,
            "node_count": graph.number_of_nodes(),
            "edge_count": graph.number_of_edges(),
            "self_loop_count": 0,
            "cross_article_edges": 0,
            "all_finite": True,
        }

    def build_article_graph(
        self,
        article_sentences: dict[str, Any],
        article_similarity: dict[str, Any],
        article_vectors: dict[str, Any] | None = None,
        include_zero_weight: bool = True,
    ) -> tuple[nx.Graph, dict[str, Any]]:
        """Membangun graf awal berbobot untuk satu artikel dari kalimat, vektor, dan similarity."""
        article_id = article_sentences.get("article_id") or article_similarity.get("article_id")
        sentences = sorted(
            list(article_sentences.get("sentences") or []),
            key=lambda s: int(s.get("sentence_index", 0)),
        )

        vectors_by_sentence: dict[str, dict[str, Any]] = {}
        if article_vectors:
            for vec_sent in article_vectors.get("sentences", []):
                vectors_by_sentence[self._resolve_node_id(vec_sent)] = vec_sent

        graph = nx.Graph(
            article_id=article_id,
            title=article_sentences.get("title") or article_similarity.get("title"),
            url=article_sentences.get("url") or article_similarity.get("url"),
        )
        self.create_nodes(graph, sentences, vectors_by_sentence=vectors_by_sentence)

        pairs = list(article_similarity.get("pairs") or [])
        self.create_edges(graph, pairs, include_zero_weight=include_zero_weight)

        validation = self.validate_graph(
            graph,
            expected_node_count=len(sentences),
            expected_article_id=article_id,
        )
        return graph, validation

    def build_all_graphs(
        self,
        sentences_articles: Sequence[dict[str, Any]],
        similarity_articles: Sequence[dict[str, Any]],
        vectors_articles: Sequence[dict[str, Any]] | None = None,
        include_zero_weight: bool = True,
    ) -> dict[str, dict[str, Any]]:
        """Membangun graf terpisah untuk setiap artikel yang tersedia."""
        sim_by_article = {str(a.get("article_id")): a for a in similarity_articles}
        vec_by_article = {str(a.get("article_id")): a for a in (vectors_articles or [])}

        built_graphs: dict[str, dict[str, Any]] = {}
        for sent_art in sentences_articles:
            aid = str(sent_art.get("article_id"))
            if aid not in sim_by_article:
                raise KeyError(f"Data similarity untuk article_id={aid} tidak ditemukan.")

            graph, validation = self.build_article_graph(
                article_sentences=sent_art,
                article_similarity=sim_by_article[aid],
                article_vectors=vec_by_article.get(aid),
                include_zero_weight=include_zero_weight,
            )
            built_graphs[aid] = {
                "article_id": sent_art.get("article_id"),
                "url": sent_art.get("url"),
                "title": sent_art.get("title"),
                "graph": graph,
                "validation": validation,
            }
        return built_graphs

    @staticmethod
    def serialize_graph(graph: nx.Graph) -> dict[str, Any]:
        """Mengonversi objek nx.Graph menjadi representasi kamus siap JSON."""
        nodes = [
            {
                "node_id": str(node_id),
                "article_id": attrs.get("article_id"),
                "sentence_id": attrs.get("sentence_id"),
                "sentence_index": int(attrs.get("sentence_index", 0)),
                "original_sentence": attrs.get("original_sentence", ""),
                "tokens": list(attrs.get("tokens") or []),
                "stemmed_tokens": list(attrs.get("stemmed_tokens") or []),
                "tfidf_vector_ref": dict(attrs.get("tfidf_vector_ref") or {}),
                "degree": int(graph.degree(node_id)),
            }
            for node_id, attrs in sorted(
                graph.nodes(data=True),
                key=lambda item: int(item[1].get("sentence_index", 0)),
            )
        ]

        edges = [
            {
                "source": str(u),
                "target": str(v),
                "source_index": int(graph.nodes[u].get("sentence_index", 0)),
                "target_index": int(graph.nodes[v].get("sentence_index", 0)),
                "weight": float(attrs["weight"]),
                "similarity_score": float(attrs["similarity_score"]),
            }
            for u, v, attrs in sorted(
                graph.edges(data=True),
                key=lambda e: (
                    int(graph.nodes[e[0]].get("sentence_index", 0)),
                    int(graph.nodes[e[1]].get("sentence_index", 0)),
                ),
            )
        ]

        return {
            "is_directed": graph.is_directed(),
            "node_count": len(nodes),
            "edge_count": len(edges),
            "nodes": nodes,
            "edges": edges,
        }

    def save_graph_to_json(
        self,
        graph_payload: dict[str, Any],
        output_path: str | Path | None = None,
    ) -> Path:
        """Menyimpan data graf ke JSON tanpa menimpa berkas tahap sebelumnya."""
        target_path = (
            Path(output_path)
            if output_path
            else self.processed_dir / "graph_data.json"
        )
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(
            json.dumps(graph_payload, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        logger.info("Berhasil menyimpan data graph ke %s.", target_path)
        return target_path

    def build_from_similarity_file(
        self,
        similarity_path: str | Path | None = None,
        sentences_path: str | Path | None = None,
        vectors_path: str | Path | None = None,
        output_path: str | Path | None = None,
        save_to_file: bool = False,
        include_zero_weight: bool = True,
    ) -> dict[str, Any]:
        """Memuat berkas input Tahap 6–8 dan membangun graf awal seluruh artikel."""
        sim_file = Path(similarity_path) if similarity_path else self.processed_dir / "similarity_scores.json"
        sent_file = Path(sentences_path) if sentences_path else self.processed_dir / "article_sentences.json"
        vec_file = Path(vectors_path) if vectors_path else self.processed_dir / "sentence_vectors.json"

        for req_file in (sim_file, sent_file, vec_file):
            if not req_file.exists():
                raise FileNotFoundError(f"Berkas input graph tidak ditemukan: {req_file}")

        sim_payload = json.loads(sim_file.read_text(encoding="utf-8"))
        sent_payload = json.loads(sent_file.read_text(encoding="utf-8"))
        vec_payload = json.loads(vec_file.read_text(encoding="utf-8"))

        built = self.build_all_graphs(
            sentences_articles=sent_payload.get("articles", []),
            similarity_articles=sim_payload.get("articles", []),
            vectors_articles=vec_payload.get("articles", []),
            include_zero_weight=include_zero_weight,
        )

        serialized_articles = [
            {
                "article_id": entry["article_id"],
                "url": entry["url"],
                "title": entry["title"],
                "validation": entry["validation"],
                **self.serialize_graph(entry["graph"]),
            }
            for entry in built.values()
        ]
        result = {
            "generated_at": datetime.now().isoformat(),
            "graph_type": "undirected_weighted_graph",
            "articles": serialized_articles,
            "graphs_by_article": {aid: entry["graph"] for aid, entry in built.items()},
        }

        if save_to_file:
            json_ready = {k: v for k, v in result.items() if k != "graphs_by_article"}
            saved_path = self.save_graph_to_json(json_ready, output_path=output_path)
            result["output_file"] = str(saved_path)

        return result

    @staticmethod
    def save_graph_nodes_to_database(
        repository: Any,
        run_id: int,
        sentence_id_map: dict[int, int],
        graph: nx.Graph,
    ) -> dict[int, int]:
        """Menyimpan node graph satu artikel ke tabel graph_nodes melalui repository."""
        ordered_db_sentence_ids = []
        for _, attrs in sorted(
            graph.nodes(data=True),
            key=lambda item: int(item[1].get("sentence_index", 0)),
        ):
            sent_idx = int(attrs["sentence_index"])
            if sent_idx not in sentence_id_map:
                raise KeyError(f"sentence_index {sent_idx} tidak ditemukan pada sentence_id_map.")
            ordered_db_sentence_ids.append(sentence_id_map[sent_idx])
        return repository.insert_graph_nodes(run_id=run_id, sentence_ids=ordered_db_sentence_ids)
