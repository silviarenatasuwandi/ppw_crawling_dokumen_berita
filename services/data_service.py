"""Layanan akses data penelitian (read-only pada artefak JSON/CSV & cek status MySQL)."""

import hashlib
import json
import logging
from pathlib import Path
import re
from typing import Any

from config import (
    DAMPING_FACTOR,
    EXTRACTED_DATA_DIR,
    FIGURES_DIR,
    MAX_ITERATIONS,
    MIN_SUMMARY_SENTENCES,
    OUTPUT_DATA_DIR,
    PROCESSED_DATA_DIR,
    REFERENCE_DATA_DIR,
    SIMILARITY_THRESHOLD,
    SUMMARY_RATIO,
    TOLERANCE,
)
from database.connection import DatabaseConnectionError, verify_connection

logger = logging.getLogger(__name__)
_URL_READ_ID_RE = re.compile(r"/read/(\d+)/")


def resolve_article_id(article: dict[str, Any], fallback_index: int | None = None) -> str:
    """Menentukan article_id unik secara konsisten dari ID eksplisit atau URL Liputan6."""
    explicit_id = article.get("article_id")
    if explicit_id is not None and str(explicit_id).strip():
        return str(explicit_id).strip()
    url = str(article.get("url") or article.get("source_url") or "").strip()
    match = _URL_READ_ID_RE.search(url)
    if match:
        return match.group(1)
    if url:
        return hashlib.sha1(url.encode("utf-8")).hexdigest()[:10]
    if fallback_index is not None:
        return str(fallback_index)
    return "unknown"


class ArtifactLoadError(RuntimeError):
    """Kesalahan ketika berkas artefak tidak ditemukan atau format JSON tidak valid."""


class ResearchDataService:
    """Menyediakan pembacaan artefak penelitian secara terstruktur tanpa memodifikasinya."""

    def __init__(self, base_dir: str | Path = ".") -> None:
        self.base_dir = Path(base_dir)
        self.extracted_dir = self.base_dir / EXTRACTED_DATA_DIR
        self.processed_dir = self.base_dir / PROCESSED_DATA_DIR
        self.output_dir = self.base_dir / OUTPUT_DATA_DIR
        self.reference_dir = self.base_dir / REFERENCE_DATA_DIR
        self.figures_dir = self.base_dir / FIGURES_DIR

    def _load_json(self, path: Path) -> Any:
        if not path.exists():
            raise ArtifactLoadError(f"Berkas artefak tidak ditemukan: {path}")
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ArtifactLoadError(f"Format JSON tidak valid pada {path}: {exc}") from exc
        except OSError as exc:
            raise ArtifactLoadError(f"Gagal membaca berkas {path}: {exc}") from exc

    def _try_load_json(self, path: Path) -> tuple[Any | None, str | None]:
        try:
            return self._load_json(path), None
        except ArtifactLoadError as exc:
            logger.warning("%s", exc)
            return None, str(exc)

    def get_database_status(self) -> dict[str, Any]:
        """Memeriksa ketersediaan koneksi MySQL tanpa melempar exception ke tampilan web."""
        try:
            info = verify_connection()
            return {
                "connected": True,
                "mode": "MySQL + JSON Artifacts",
                "database": info.get("active_database"),
                "mysql_version": info.get("mysql_version"),
                "table_count": len(info.get("tables", [])),
                "message": f"Terhubung ke MySQL ({info.get('active_database')})",
            }
        except DatabaseConnectionError as exc:
            return {
                "connected": False,
                "mode": "JSON Artifacts Fallback",
                "database": "textrank_db",
                "mysql_version": None,
                "table_count": 0,
                "message": f"MySQL belum terhubung ({exc}). Menampilkan data dari artefak JSON.",
            }
        except Exception as exc:
            return {
                "connected": False,
                "mode": "JSON Artifacts Fallback",
                "database": "textrank_db",
                "mysql_version": None,
                "table_count": 0,
                "message": f"Status database tidak tersedia: {exc}",
            }

    def get_extracted_articles(self) -> list[dict[str, Any]]:
        data = self._load_json(self.extracted_dir / "extracted_articles.json")
        if not isinstance(data, list):
            raise ArtifactLoadError("extracted_articles.json harus berupa list artikel.")
        return data

    def get_processed_articles(self) -> list[dict[str, Any]]:
        data = self._load_json(self.processed_dir / "processed_articles.json")
        if not isinstance(data, list):
            raise ArtifactLoadError("processed_articles.json harus berupa list artikel.")
        return data

    def get_article_sentences(self) -> dict[str, Any]:
        data = self._load_json(self.processed_dir / "article_sentences.json")
        if not isinstance(data, dict) or "articles" not in data:
            raise ArtifactLoadError("Struktur article_sentences.json tidak valid.")
        return data

    def get_sentence_vectors(self) -> dict[str, Any]:
        data = self._load_json(self.processed_dir / "sentence_vectors.json")
        if not isinstance(data, dict) or "articles" not in data:
            raise ArtifactLoadError("Struktur sentence_vectors.json tidak valid.")
        return data

    def get_similarity_scores(self) -> dict[str, Any]:
        data = self._load_json(self.processed_dir / "similarity_scores.json")
        if not isinstance(data, dict) or "articles" not in data:
            raise ArtifactLoadError("Struktur similarity_scores.json tidak valid.")
        return data

    def get_graph_data(self) -> dict[str, Any]:
        data = self._load_json(self.processed_dir / "graph_data.json")
        if not isinstance(data, dict) or "articles" not in data:
            raise ArtifactLoadError("Struktur graph_data.json tidak valid.")
        return data

    def get_graph_statistics(self) -> dict[str, Any]:
        data = self._load_json(self.processed_dir / "graph_statistics.json")
        if not isinstance(data, dict):
            raise ArtifactLoadError("Struktur graph_statistics.json tidak valid.")
        return data

    def get_pagerank_scores(self) -> dict[str, Any]:
        data = self._load_json(self.processed_dir / "pagerank_scores.json")
        if not isinstance(data, dict) or "articles" not in data:
            raise ArtifactLoadError("Struktur pagerank_scores.json tidak valid.")
        return data

    def get_summaries(self) -> dict[str, Any]:
        data = self._load_json(self.output_dir / "summaries.json")
        if not isinstance(data, dict) or "summaries" not in data:
            raise ArtifactLoadError("Struktur summaries.json tidak valid.")
        return data

    def get_references(self) -> dict[str, Any]:
        data = self._load_json(self.reference_dir / "reference_summaries_template.json")
        if not isinstance(data, dict) or "references" not in data:
            raise ArtifactLoadError("Struktur reference_summaries_template.json tidak valid.")
        return data

    def get_rouge_evaluation(self) -> dict[str, Any]:
        data = self._load_json(self.output_dir / "rouge_evaluation.json")
        if not isinstance(data, dict) or "per_article_results" not in data:
            raise ArtifactLoadError("Struktur rouge_evaluation.json tidak valid.")
        return data

    def get_articles_overview(self) -> list[dict[str, Any]]:
        """Menggabungkan metadata artikel ekstraksi, status pipeline, dan ringkasan."""
        extracted = self.get_extracted_articles()
        processed_data, _ = self._try_load_json(self.processed_dir / "processed_articles.json")
        sentences_data, _ = self._try_load_json(self.processed_dir / "article_sentences.json")
        vectors_data, _ = self._try_load_json(self.processed_dir / "sentence_vectors.json")
        sim_data, _ = self._try_load_json(self.processed_dir / "similarity_scores.json")
        graph_data, _ = self._try_load_json(self.processed_dir / "graph_data.json")
        pagerank_data, _ = self._try_load_json(self.processed_dir / "pagerank_scores.json")
        summaries_data, _ = self._try_load_json(self.output_dir / "summaries.json")
        references_data, _ = self._try_load_json(self.reference_dir / "reference_summaries_template.json")

        processed_ids = {
            resolve_article_id(item)
            for item in (processed_data if isinstance(processed_data, list) else [])
            if isinstance(item, dict)
        }
        sent_by_url = {}
        sent_by_id = {}
        if isinstance(sentences_data, dict):
            for item in sentences_data.get("articles", []):
                sent_by_url[str(item.get("url") or "")] = item
                sent_by_id[resolve_article_id(item)] = item

        vector_ids = {resolve_article_id(item) for item in (vectors_data.get("articles", []) if isinstance(vectors_data, dict) else [])}
        sim_ids = {resolve_article_id(item) for item in (sim_data.get("articles", []) if isinstance(sim_data, dict) else [])}
        graph_ids = {resolve_article_id(item) for item in (graph_data.get("articles", []) if isinstance(graph_data, dict) else [])}
        pagerank_ids = {resolve_article_id(item) for item in (pagerank_data.get("articles", []) if isinstance(pagerank_data, dict) else [])}

        sum_by_id = {}
        if isinstance(summaries_data, dict):
            for item in summaries_data.get("summaries", []):
                sum_by_id[resolve_article_id(item)] = item

        ref_by_id = {}
        if isinstance(references_data, dict):
            for item in references_data.get("references", []):
                ref_by_id[resolve_article_id(item)] = item

        overview: list[dict[str, Any]] = []
        for idx, art in enumerate(extracted, start=1):
            url = str(art.get("url") or "")
            aid = resolve_article_id(art, fallback_index=idx)
            seg = sent_by_id.get(aid) or sent_by_url.get(url) or {}
            sm = sum_by_id.get(aid, {})
            rf = ref_by_id.get(aid, {})

            stages_done = {
                "extracted": bool(str(art.get("content") or "").strip()),
                "preprocessed": aid in processed_ids,
                "segmented": aid in sent_by_id or url in sent_by_url,
                "tfidf": aid in vector_ids,
                "similarity": aid in sim_ids,
                "graph": aid in graph_ids,
                "pagerank": aid in pagerank_ids,
                "summarized": aid in sum_by_id,
                "reference_template": aid in ref_by_id,
            }
            pipeline_completed = all(stages_done.values())

            content = str(art.get("content") or "")
            overview.append(
                {
                    "article_id": aid,
                    "title": art.get("title") or "",
                    "url": url,
                    "category": art.get("category") or "-",
                    "author": art.get("author") or "-",
                    "published_date": art.get("published_date") or "-",
                    "status": art.get("status") or "extracted",
                    "pipeline_status": art.get("pipeline_status") or ("completed" if pipeline_completed else "pending_pipeline"),
                    "pipeline_completed": pipeline_completed,
                    "stages_done": stages_done,
                    "reference_status": rf.get("annotation_status") or "belum_ada",
                    "content": content,
                    "paragraph_count": len([p for p in content.split("\n\n") if p.strip()]) if content else 0,
                    "sentence_count": seg.get("sentence_count", 0),
                    "word_count": seg.get("total_words", len(content.split())),
                    "summary_sentence_count": sm.get("summary_sentence_count", 0),
                    "summary_ratio": sm.get("summary_ratio", 0.0),
                }
            )
        return overview

    def get_article_detail(self, article_id: str) -> dict[str, Any] | None:
        """Mengambil detail lengkap satu artikel beserta kalimat dan ringkasannya."""
        aid = str(article_id).strip()
        overview = self.get_articles_overview()
        target = next((item for item in overview if str(item["article_id"]) == aid), None)
        if target is None:
            return None

        sentences_data, _ = self._try_load_json(self.processed_dir / "article_sentences.json")
        summaries_data, _ = self._try_load_json(self.output_dir / "summaries.json")
        pagerank_data, _ = self._try_load_json(self.processed_dir / "pagerank_scores.json")

        article_sentences = []
        if isinstance(sentences_data, dict):
            seg_art = next((a for a in sentences_data.get("articles", []) if str(a.get("article_id")) == aid), None)
            if seg_art:
                article_sentences = seg_art.get("sentences", [])

        article_summary = None
        if isinstance(summaries_data, dict):
            article_summary = next((s for s in summaries_data.get("summaries", []) if str(s.get("article_id")) == aid), None)

        article_pagerank = None
        if isinstance(pagerank_data, dict):
            article_pagerank = next((p for p in pagerank_data.get("articles", []) if str(p.get("article_id")) == aid), None)

        return {
            **target,
            "sentences": article_sentences,
            "summary": article_summary,
            "pagerank": article_pagerank,
        }

    def get_dashboard_summary(self) -> dict[str, Any]:
        """Menghimpun statistik utama dashboard dari seluruh artefak aktual yang tersedia."""
        errors: list[str] = []

        extracted, err = self._try_load_json(self.extracted_dir / "extracted_articles.json")
        if err:
            errors.append(err)
        processed, err = self._try_load_json(self.processed_dir / "processed_articles.json")
        if err:
            errors.append(err)
        sentences, err = self._try_load_json(self.processed_dir / "article_sentences.json")
        if err:
            errors.append(err)
        vectors, err = self._try_load_json(self.processed_dir / "sentence_vectors.json")
        if err:
            errors.append(err)
        similarity, err = self._try_load_json(self.processed_dir / "similarity_scores.json")
        if err:
            errors.append(err)
        graph_stats, err = self._try_load_json(self.processed_dir / "graph_statistics.json")
        if err:
            errors.append(err)
        pagerank, err = self._try_load_json(self.processed_dir / "pagerank_scores.json")
        if err:
            errors.append(err)
        summaries, err = self._try_load_json(self.output_dir / "summaries.json")
        if err:
            errors.append(err)
        references, err = self._try_load_json(self.reference_dir / "reference_summaries_template.json")
        if err:
            errors.append(err)
        rouge, err = self._try_load_json(self.output_dir / "rouge_evaluation.json")
        if err:
            errors.append(err)

        total_articles = len(extracted) if isinstance(extracted, list) else 0
        processed_articles_count = len(processed) if isinstance(processed, list) else 0
        total_sentences = (
            sentences.get("statistics", {}).get("total_sentences", 0)
            if isinstance(sentences, dict)
            else 0
        )
        total_summary_sentences = (
            summaries.get("statistics", {}).get("total_summary_sentences", 0)
            if isinstance(summaries, dict)
            else 0
        )

        ref_list = references.get("references", []) if isinstance(references, dict) else []
        ref_filled = sum(1 for r in ref_list if str(r.get("reference_summary") or "").strip())
        ref_status_counts = (
            references.get("status_counts", {})
            if isinstance(references, dict)
            else {}
        )

        rouge_status = (
            str(rouge.get("evaluation_status", "belum_tersedia"))
            if isinstance(rouge, dict)
            else "belum_tersedia"
        )
        macro_avg = rouge.get("macro_average", {}) if isinstance(rouge, dict) else {}

        pipeline_activity = [
            {
                "stage": "1. Crawling & Ekstraksi",
                "timestamp": extracted[-1].get("extracted_at") if isinstance(extracted, list) and extracted else "-",
                "detail": f"{total_articles} artikel berita DetikSport",
                "status": "selesai" if total_articles else "kosong",
            },
            {
                "stage": "2. Preprocessing & Segmentasi",
                "timestamp": sentences.get("generated_at") if isinstance(sentences, dict) else "-",
                "detail": f"{processed_articles_count} artikel diproses, {total_sentences} kalimat tersegmentasi",
                "status": "selesai" if total_sentences else "kosong",
            },
            {
                "stage": "3. TF-IDF & Cosine Similarity",
                "timestamp": similarity.get("generated_at") if isinstance(similarity, dict) else "-",
                "detail": (
                    f"{vectors.get('statistics', {}).get('total_non_zero_features', 0) if isinstance(vectors, dict) else 0} fitur non-zero, "
                    f"{similarity.get('statistics', {}).get('total_pairs', 0) if isinstance(similarity, dict) else 0} pasangan"
                ),
                "status": "selesai" if isinstance(similarity, dict) else "kosong",
            },
            {
                "stage": "4. Graph & PageRank",
                "timestamp": pagerank.get("generated_at") if isinstance(pagerank, dict) else "-",
                "detail": (
                    f"{graph_stats.get('overall_statistics', {}).get('total_edges_after_filtering', 0) if isinstance(graph_stats, dict) else 0} edge lolos threshold, "
                    f"{pagerank.get('overall_statistics', {}).get('total_nodes_scored', 0) if isinstance(pagerank, dict) else 0} node diskor"
                ),
                "status": "selesai" if isinstance(pagerank, dict) else "kosong",
            },
            {
                "stage": "5. Extractive Summarization",
                "timestamp": summaries.get("generated_at") if isinstance(summaries, dict) else "-",
                "detail": f"{total_summary_sentences} kalimat terpilih ({(summaries.get('statistics', {}).get('overall_summary_ratio', 0.0) * 100):.2f}%)"
                if isinstance(summaries, dict)
                else "-",
                "status": "selesai" if total_summary_sentences else "kosong",
            },
            {
                "stage": "6. Human Reference & Evaluasi ROUGE",
                "timestamp": rouge.get("evaluated_at") if isinstance(rouge, dict) else "-",
                "detail": f"{ref_filled}/{len(ref_list)} referensi terisi, evaluasi berstatus {rouge_status.upper()}",
                "status": rouge_status,
            },
        ]

        per_article_chart_rows = []
        if isinstance(summaries, dict):
            for sm in summaries.get("summaries", []):
                per_article_chart_rows.append(
                    {
                        "article_id": str(sm["article_id"]),
                        "title": sm["title"],
                        "total_sentences": int(sm["total_sentences"]),
                        "summary_sentence_count": int(sm["summary_sentence_count"]),
                        "summary_ratio_pct": round(float(sm["summary_ratio"]) * 100.0, 2),
                    }
                )

        return {
            "total_articles": total_articles,
            "processed_articles_count": processed_articles_count,
            "total_sentences": total_sentences,
            "total_summary_sentences": total_summary_sentences,
            "reference_total": len(ref_list),
            "reference_filled": ref_filled,
            "reference_status_counts": ref_status_counts,
            "rouge_status": rouge_status,
            "is_rouge_final": bool(rouge.get("is_final")) if isinstance(rouge, dict) else False,
            "macro_average": macro_avg,
            "graph_overall": graph_stats.get("overall_statistics", {}) if isinstance(graph_stats, dict) else {},
            "pipeline_activity": pipeline_activity,
            "per_article_chart_rows": per_article_chart_rows,
            "parameters": {
                "similarity_threshold": SIMILARITY_THRESHOLD,
                "damping_factor": DAMPING_FACTOR,
                "max_iterations": MAX_ITERATIONS,
                "tolerance": TOLERANCE,
                "summary_ratio": SUMMARY_RATIO,
                "min_summary_sentences": MIN_SUMMARY_SENTENCES,
            },
            "errors": errors,
        }
