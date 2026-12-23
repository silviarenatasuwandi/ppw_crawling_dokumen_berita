"""Layanan eksekusi pipeline nyata end-to-end (Crawling hingga ROUGE Evaluation).

Menghubungkan antarmuka web Flask dengan seluruh modul penelitian yang sudah tersedia:
1. URL Collection & Validasi
2. Crawling & Ekstraksi Artikel
3. Preprocessing Teks
4. Sentence Segmentation
5. Pembobotan TF-IDF (per artikel)
6. Cosine Similarity (per artikel)
7. Graph Construction & Edge Filtering (threshold 0.2)
8. PageRank / TextRank Scoring
9. TextRank Extractive Summarization
10. Human Reference Summary Template (status awal 'pending')
11. Evaluasi ROUGE (status 'provisional' sampai seluruh referensi disetujui)

Seluruh pembaruan JSON dilakukan secara inkremental per `article_id` dengan
penulisan atomik sehingga artefak dan ringkasan artikel lama tidak berubah.
"""

from datetime import datetime
import json
import logging
import os
from pathlib import Path
from typing import Any

from config import (
    BASE_URL,
    DAMPING_FACTOR,
    EXTRACTED_DATA_DIR,
    MAX_ARTICLES,
    MAX_ITERATIONS,
    MIN_SUMMARY_SENTENCES,
    OUTPUT_DATA_DIR,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    REFERENCE_DATA_DIR,
    SIMILARITY_THRESHOLD,
    SUMMARY_RATIO,
    TOLERANCE,
)
from services.data_service import resolve_article_id
from src.crawler.url_collector import URLCollector
from src.evaluation.rouge_evaluator import RougeEvaluator
from src.extraction.article_extractor import ArticleExtractor
from src.graph.graph_builder import SentenceGraphBuilder
from src.graph.graph_filter import SentenceGraphFilter
from src.preprocessing.preprocessor import TextPreprocessor
from src.preprocessing.sentence_splitter import SentenceSplitter
from src.ranking.pagerank import TextRankScorer
from src.similarity.cosine_similarity import CosineSimilarityCalculator
from src.summarization.reference_manager import ReferenceSummaryManager
from src.summarization.sentence_extractor import SentenceExtractor
from src.vectorization.tfidf import SentenceTfidfVectorizer

logger = logging.getLogger(__name__)


class PipelineService:
    """Orkestrator aksi backend yang menjalankan pipeline TextRank secara end-to-end."""

    def __init__(self, base_dir: str | Path = ".") -> None:
        self.base_dir = Path(base_dir)
        self.extracted_dir = self.base_dir / EXTRACTED_DATA_DIR
        self.processed_dir = self.base_dir / PROCESSED_DATA_DIR
        self.output_dir = self.base_dir / OUTPUT_DATA_DIR
        self.reference_dir = self.base_dir / REFERENCE_DATA_DIR
        self.raw_dir = self.base_dir / RAW_DATA_DIR
        self.crawl_log_path = self.output_dir / "crawl_activity_log.json"

    @staticmethod
    def _atomic_write_json(target_path: Path, payload: Any) -> None:
        """Menulis berkas JSON secara atomik melalui temp file untuk mencegah korupsi data."""
        target_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = target_path.with_name(f".{target_path.name}.tmp")
        tmp_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        os.replace(tmp_path, target_path)

    @staticmethod
    def _read_json_safe(target_path: Path, default: Any) -> Any:
        if not target_path.exists():
            return default
        data = json.loads(target_path.read_text(encoding="utf-8"))
        return data

    @staticmethod
    def _upsert_article_item(
        existing_items: list[dict[str, Any]],
        new_item: dict[str, Any],
        article_id: str,
        url: str | None = None,
    ) -> list[dict[str, Any]]:
        """Memperbarui atau menambahkan satu artikel tanpa mengubah entri artikel lainnya."""
        norm_url = URLCollector.normalize_url(str(url or "")) if url else ""
        updated: list[dict[str, Any]] = []
        replaced = False

        for item in existing_items:
            if not isinstance(item, dict):
                continue
            item_id = resolve_article_id(item)
            item_url = URLCollector.normalize_url(str(item.get("url") or item.get("source_url") or ""))
            if item_id == str(article_id) or (norm_url and item_url and item_url == norm_url):
                if not replaced:
                    updated.append(new_item)
                    replaced = True
            else:
                updated.append(item)

        if not replaced:
            updated.append(new_item)
        return updated

    def _existing_extracted_urls(self) -> set[str]:
        ext_file = self.extracted_dir / "extracted_articles.json"
        if not ext_file.exists():
            return set()
        try:
            data = json.loads(ext_file.read_text(encoding="utf-8"))
            return {
                URLCollector.normalize_url(str(item.get("url") or ""))
                for item in data
                if isinstance(item, dict) and item.get("url")
            }
        except (OSError, json.JSONDecodeError):
            return set()

    def get_crawl_activity(self) -> dict[str, Any]:
        """Membaca log aktivitas crawling web bila ada."""
        if not self.crawl_log_path.exists():
            return {"runs": []}
        try:
            data = json.loads(self.crawl_log_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {"runs": []}
        except (OSError, json.JSONDecodeError):
            return {"runs": []}

    def _append_crawl_log(self, entry: dict[str, Any]) -> None:
        try:
            current = self.get_crawl_activity()
            runs = list(current.get("runs", []))
            runs.insert(0, entry)
            self._atomic_write_json(self.crawl_log_path, {"runs": runs[:25]})
        except OSError as exc:
            logger.warning("Gagal menulis log aktivitas crawl: %s", exc)

    def _update_extracted_article_metadata(
        self,
        article_id: str,
        url: str | None,
        updates: dict[str, Any],
    ) -> None:
        ext_file = self.extracted_dir / "extracted_articles.json"
        if not ext_file.exists():
            return
        articles = self._read_json_safe(ext_file, [])
        if not isinstance(articles, list):
            return

        norm_url = URLCollector.normalize_url(str(url or "")) if url else ""
        changed = False
        new_list: list[dict[str, Any]] = []
        for art in articles:
            if not isinstance(art, dict):
                continue
            item_id = resolve_article_id(art)
            item_url = URLCollector.normalize_url(str(art.get("url") or ""))
            if item_id == str(article_id) or (norm_url and item_url and item_url == norm_url):
                new_list.append({**art, **updates})
                changed = True
            else:
                new_list.append(art)

        if changed:
            self._atomic_write_json(ext_file, new_list)

    def collect_live_urls(self, max_urls: int = 5) -> dict[str, Any]:
        """Mengumpulkan URL aktual dari DetikSport menggunakan URLCollector."""
        limit = max(1, min(int(max_urls), MAX_ARTICLES))
        collector = URLCollector(base_url=BASE_URL, max_urls=limit)
        urls = collector.collect_urls(max_urls=limit)
        existing_urls = self._existing_extracted_urls()

        items = [
            {
                "url": u,
                "already_in_dataset": URLCollector.normalize_url(u) in existing_urls,
            }
            for u in urls
        ]
        result = {
            "timestamp": datetime.now().isoformat(),
            "action": "collect_urls",
            "urls_collected": len(items),
            "stats": collector.last_stats,
            "collected_urls": items,
        }
        self._append_crawl_log(
            {
                "timestamp": result["timestamp"],
                "action": "collect_urls",
                "status": "success" if items else "warning",
                "detail": f"Mengumpulkan {len(items)} URL dari {BASE_URL}",
            }
        )
        return result

    def crawl_single_url(self, raw_url: str) -> dict[str, Any]:
        """Memvalidasi URL DetikSport, mencegah duplikasi, mengekstrak, lalu menyimpan ke JSON."""
        normalized = URLCollector.normalize_url(raw_url)
        if not normalized or not URLCollector.is_valid_article_url(normalized):
            raise ValueError(
                "URL tidak valid. Masukkan URL artikel berita dari https://sport.detik.com/ (mengandung /d-<id>/<slug>)."
            )

        existing_urls = self._existing_extracted_urls()
        if normalized in existing_urls:
            self._append_crawl_log(
                {
                    "timestamp": datetime.now().isoformat(),
                    "action": "crawl_single_url",
                    "status": "duplicate",
                    "detail": f"URL duplikat dilewati: {normalized}",
                }
            )
            return {
                "status": "duplicate",
                "url": normalized,
                "message": "URL artikel sudah tersedia di dataset penelitian; melewati pengambilan ulang agar tidak terjadi duplikasi.",
            }

        extractor = ArticleExtractor(extracted_dir=self.extracted_dir)
        result = extractor.extract_from_url(normalized, save_to_db=True)
        if result["status"] == "extracted":
            art = dict(result["article"])
            art["article_id"] = resolve_article_id(art)
            art["pipeline_status"] = "pending_pipeline"

            # Pastikan hasil ekstraksi selalu tersimpan ke extracted_articles.json tanpa menimpa artikel lama
            ext_path = self.extracted_dir / "extracted_articles.json"
            existing_list = self._read_json_safe(ext_path, [])
            if not isinstance(existing_list, list):
                existing_list = []

            serializable_art = {
                k: (v.isoformat() if isinstance(v, datetime) else v)
                for k, v in art.items()
            }
            updated_list = self._upsert_article_item(
                existing_list,
                serializable_art,
                article_id=art["article_id"],
                url=art.get("url"),
            )
            self._atomic_write_json(ext_path, updated_list)

            self._append_crawl_log(
                {
                    "timestamp": datetime.now().isoformat(),
                    "action": "crawl_single_url",
                    "status": "extracted",
                    "detail": f"Berhasil mengambil & menyimpan artikel {art['article_id']}: {art.get('title')}",
                }
            )
            return {
                "status": "extracted",
                "article_id": art["article_id"],
                "url": art.get("url"),
                "article": serializable_art,
                "db_saved": result.get("db_saved", False),
                "db_error": result.get("db_error"),
                "message": f"Berhasil mengambil dan mengekstrak artikel ({art['article_id']}): {art.get('title')}",
            }

        self._append_crawl_log(
            {
                "timestamp": datetime.now().isoformat(),
                "action": "crawl_single_url",
                "status": "failed",
                "detail": f"Gagal mengambil {normalized}: {result.get('error')}",
            }
        )
        return {
            "status": "failed",
            "url": normalized,
            "error": result.get("error"),
            "message": f"Gagal mengambil artikel: {result.get('error')}",
        }

    def crawl_detiksport_batch(self, max_articles: int = MAX_ARTICLES) -> dict[str, Any]:
        """Menjalankan crawling & ekstraksi DetikSport secara nyata tanpa menimpa dataset lama."""
        timestamp = datetime.now().isoformat(timespec="seconds")
        ext_path = self.extracted_dir / "extracted_articles.json"
        existing_list = self._read_json_safe(ext_path, [])
        if not isinstance(existing_list, list):
            existing_list = []

        target_cap = min(int(max_articles), MAX_ARTICLES)
        if len(existing_list) >= target_cap:
            msg = (
                f"Crawling dilewati karena dataset sudah berisi "
                f"{len(existing_list)}/{MAX_ARTICLES} artikel DetikSport. Data penelitian yang ada tidak diubah."
            )
            self._append_crawl_log(
                {
                    "timestamp": timestamp,
                    "action": "crawl_detiksport_batch",
                    "status": "skipped",
                    "detail": msg,
                }
            )
            return {
                "status": "skipped",
                "action": "start_crawl",
                "timestamp": timestamp,
                "urls_found": 0,
                "saved_count": 0,
                "duplicate_count": 0,
                "failed_count": 0,
                "collected_urls": [],
                "results": [],
                "message": msg,
            }

        remaining = max(1, target_cap - len(existing_list))
        collector = URLCollector(base_url=BASE_URL, max_urls=MAX_ARTICLES)
        discovered_urls = collector.collect_urls(max_urls=MAX_ARTICLES)
        existing_urls = self._existing_extracted_urls()

        collected_items: list[dict[str, Any]] = []
        candidate_new_urls: list[str] = []
        duplicate_count = 0

        for url in discovered_urls:
            norm = URLCollector.normalize_url(url)
            if not norm:
                continue
            is_dup = norm in existing_urls
            collected_items.append({"url": norm, "already_in_dataset": is_dup})
            if is_dup:
                duplicate_count += 1
            elif len(candidate_new_urls) < remaining:
                candidate_new_urls.append(norm)

        if not candidate_new_urls:
            msg = (
                f"Ditemukan {len(collected_items)} URL dari {BASE_URL}, namun tidak ada URL baru "
                f"untuk ditambahkan (duplikat={duplicate_count}). Dataset tidak diubah."
            )
            self._append_crawl_log(
                {
                    "timestamp": timestamp,
                    "action": "crawl_detiksport_batch",
                    "status": "empty" if not collected_items else "duplicate",
                    "detail": msg,
                }
            )
            return {
                "status": "empty" if not collected_items else "duplicate",
                "action": "start_crawl",
                "timestamp": timestamp,
                "urls_found": len(collected_items),
                "saved_count": 0,
                "duplicate_count": duplicate_count,
                "failed_count": 0,
                "collected_urls": collected_items,
                "results": [],
                "message": msg,
            }

        extractor = ArticleExtractor(extracted_dir=self.extracted_dir)
        numeric_ids = [
            int(str(item.get("article_id")))
            for item in existing_list
            if isinstance(item, dict) and str(item.get("article_id") or "").isdigit()
        ]
        next_num_id = (max(numeric_ids) + 1) if numeric_ids else (len(existing_list) + 1)

        updated_list = list(existing_list)
        saved_count = 0
        failed_count = 0
        results: list[dict[str, Any]] = []

        for url in candidate_new_urls:
            res = extractor.extract_from_url(url, save_to_db=True)
            if res.get("status") == "extracted":
                art = dict(res["article"])
                art["article_id"] = str(next_num_id)
                next_num_id += 1
                art["pipeline_status"] = "pending_pipeline"
                art["pipeline_failed_stage"] = None
                art["pipeline_error"] = None
                serializable_art = {
                    k: (v.isoformat() if isinstance(v, datetime) else v)
                    for k, v in art.items()
                }
                updated_list = self._upsert_article_item(
                    updated_list,
                    serializable_art,
                    article_id=art["article_id"],
                    url=art.get("url"),
                )
                saved_count += 1
                results.append(
                    {
                        "url": art.get("url"),
                        "article_id": art["article_id"],
                        "title": art.get("title"),
                        "status": "extracted",
                        "error": None,
                    }
                )
            else:
                failed_count += 1
                results.append(
                    {
                        "url": url,
                        "article_id": None,
                        "title": None,
                        "status": "failed",
                        "error": res.get("error"),
                    }
                )

        if saved_count > 0:
            self._atomic_write_json(ext_path, updated_list)

        status_label = "completed" if saved_count > 0 else "failed"
        msg = (
            f"Crawling DetikSport selesai: {saved_count} artikel baru berhasil diekstrak dan disimpan, "
            f"{duplicate_count} duplikat dilewati, {failed_count} gagal."
        )
        self._append_crawl_log(
            {
                "timestamp": timestamp,
                "action": "crawl_detiksport_batch",
                "status": status_label,
                "detail": msg,
            }
        )
        return {
            "status": status_label,
            "action": "start_crawl",
            "timestamp": timestamp,
            "urls_found": len(collected_items),
            "saved_count": saved_count,
            "duplicate_count": duplicate_count,
            "failed_count": failed_count,
            "collected_urls": collected_items,
            "results": results,
            "message": msg,
        }

    # ------------------------------------------------------------------
    # Implementasi Inkremental Setiap Tahap Pipeline untuk Artikel Baru
    # ------------------------------------------------------------------

    def _step_preprocess(self, extracted_article: dict[str, Any]) -> dict[str, Any]:
        aid = resolve_article_id(extracted_article)
        prep_input = {**extracted_article, "article_id": aid}
        preprocessor = TextPreprocessor(processed_dir=self.processed_dir)
        processed_art = preprocessor.preprocess_article(prep_input)

        target_path = self.processed_dir / "processed_articles.json"
        existing = self._read_json_safe(target_path, [])
        if not isinstance(existing, list):
            existing = []
        updated = self._upsert_article_item(
            existing,
            processed_art,
            article_id=aid,
            url=processed_art.get("url"),
        )
        self._atomic_write_json(target_path, updated)
        return processed_art

    def _step_segment_sentences(self, processed_article: dict[str, Any]) -> dict[str, Any]:
        aid = resolve_article_id(processed_article)
        splitter = SentenceSplitter(processed_dir=self.processed_dir)
        segmented_art = splitter.segment_article(processed_article)
        if int(segmented_art.get("sentence_count", 0)) <= 0:
            raise ValueError(f"Tidak ditemukan kalimat valid hasil segmentasi untuk artikel {aid}.")

        target_path = self.processed_dir / "article_sentences.json"
        payload = self._read_json_safe(target_path, {"articles": []})
        articles = list(payload.get("articles", []))
        updated_articles = self._upsert_article_item(
            articles,
            segmented_art,
            article_id=aid,
            url=segmented_art.get("url"),
        )

        all_word_counts = [
            int(s["word_count"])
            for art in updated_articles
            for s in art.get("sentences", [])
        ]
        total_sentences = sum(int(a.get("sentence_count", 0)) for a in updated_articles)
        total_words = sum(all_word_counts)
        stats = {
            "articles_processed": len(updated_articles),
            "duplicate_articles_skipped": int(payload.get("statistics", {}).get("duplicate_articles_skipped", 0)),
            "total_sentences": total_sentences,
            "average_sentences_per_article": round(total_sentences / len(updated_articles), 2) if updated_articles else 0.0,
            "total_words": total_words,
            "average_words_per_sentence": round(total_words / len(all_word_counts), 2) if all_word_counts else 0.0,
            "min_words_per_sentence": min(all_word_counts) if all_word_counts else 0,
            "max_words_per_sentence": max(all_word_counts) if all_word_counts else 0,
            "empty_sentences_skipped": sum(int(a.get("empty_skipped", 0)) for a in updated_articles),
            "duplicate_sentences_skipped": sum(int(a.get("duplicate_skipped", 0)) for a in updated_articles),
            "failed_sentences_count": sum(int(a.get("failed_count", 0)) for a in updated_articles),
        }
        new_payload = {
            "generated_at": datetime.now().isoformat(),
            "statistics": stats,
            "articles": updated_articles,
        }
        self._atomic_write_json(target_path, new_payload)
        return segmented_art

    def _step_tfidf(self, segmented_article: dict[str, Any]) -> dict[str, Any]:
        aid = resolve_article_id(segmented_article)
        vectorizer = SentenceTfidfVectorizer(processed_dir=self.processed_dir)
        vec_art = vectorizer.vectorize_article(segmented_article)

        target_path = self.processed_dir / "sentence_vectors.json"
        default_payload = {
            "vectorizer_config": {
                "method": "TF-IDF per article",
                "tf_formula": "count(t, d) / total_tokens(d)",
                "idf_formula": "ln((N + 1) / (DF(t) + 1)) + 1",
                "tfidf_formula": "TF(t, d) * IDF(t)",
                "normalization": "l2",
                "token_source": "stemmed_tokens",
            },
            "articles": [],
        }
        payload = self._read_json_safe(target_path, default_payload)
        updated_articles = self._upsert_article_item(
            list(payload.get("articles", [])),
            vec_art,
            article_id=aid,
            url=vec_art.get("url"),
        )

        total_sentences = sum(int(a.get("sentence_count", 0)) for a in updated_articles)
        empty_vectors = sum(int(a.get("empty_vector_count", 0)) for a in updated_articles)
        total_non_zero = sum(int(a.get("total_non_zero_features", 0)) for a in updated_articles)
        stats = {
            "articles_processed": len(updated_articles),
            "duplicate_articles_skipped": int(payload.get("statistics", {}).get("duplicate_articles_skipped", 0)),
            "total_sentences": total_sentences,
            "non_empty_vectors": total_sentences - empty_vectors,
            "empty_vectors": empty_vectors,
            "total_non_zero_features": total_non_zero,
            "average_non_zero_per_sentence": round(total_non_zero / total_sentences, 2) if total_sentences else 0.0,
            "vocabularies_per_article": {
                str(art["article_id"]): int(art["vocabulary_size"]) for art in updated_articles
            },
        }
        new_payload = {
            "generated_at": datetime.now().isoformat(),
            "vectorizer_config": payload.get("vectorizer_config", default_payload["vectorizer_config"]),
            "statistics": stats,
            "articles": updated_articles,
        }
        self._atomic_write_json(target_path, new_payload)
        return vec_art

    def _step_cosine_similarity(self, vectorized_article: dict[str, Any]) -> dict[str, Any]:
        aid = resolve_article_id(vectorized_article)
        calc = CosineSimilarityCalculator(processed_dir=self.processed_dir)
        sim_art = calc.calculate_article_similarity(vectorized_article)

        target_path = self.processed_dir / "similarity_scores.json"
        default_payload = {
            "similarity_config": {
                "metric": "cosine_similarity",
                "formula": "(A · B) / (||A|| * ||B||)",
                "unique_pairs_only": True,
                "pair_condition": "i < j",
                "per_article_isolation": True,
            },
            "articles": [],
        }
        payload = self._read_json_safe(target_path, default_payload)
        updated_articles = self._upsert_article_item(
            list(payload.get("articles", [])),
            sim_art,
            article_id=aid,
            url=sim_art.get("url"),
        )

        all_scores = [float(p["similarity_score"]) for art in updated_articles for p in art.get("pairs", [])]
        total_pairs = sum(int(art.get("pair_count", 0)) for art in updated_articles)
        total_zeros = sum(int(art.get("zero_similarity_count", 0)) for art in updated_articles)
        stats = {
            "articles_processed": len(updated_articles),
            "duplicate_articles_skipped": int(payload.get("statistics", {}).get("duplicate_articles_skipped", 0)),
            "total_sentences": sum(int(art.get("sentence_count", 0)) for art in updated_articles),
            "total_pairs": total_pairs,
            "zero_similarity_pairs": total_zeros,
            "non_zero_similarity_pairs": total_pairs - total_zeros,
            "min_similarity": min(all_scores) if all_scores else 0.0,
            "max_similarity": max(all_scores) if all_scores else 0.0,
            "mean_similarity": (sum(all_scores) / len(all_scores)) if all_scores else 0.0,
        }
        new_payload = {
            "generated_at": datetime.now().isoformat(),
            "similarity_config": payload.get("similarity_config", default_payload["similarity_config"]),
            "statistics": stats,
            "articles": updated_articles,
        }
        self._atomic_write_json(target_path, new_payload)
        return sim_art

    def _step_graph(
        self,
        segmented_article: dict[str, Any],
        similarity_article: dict[str, Any],
        vectorized_article: dict[str, Any],
    ) -> dict[str, Any]:
        aid = resolve_article_id(segmented_article)
        builder = SentenceGraphBuilder(processed_dir=self.processed_dir)
        raw_graph, _ = builder.build_article_graph(
            article_sentences=segmented_article,
            article_similarity=similarity_article,
            article_vectors=vectorized_article,
            include_zero_weight=True,
        )

        graph_filter = SentenceGraphFilter(threshold=SIMILARITY_THRESHOLD, processed_dir=self.processed_dir)
        filtered_res = graph_filter.filter_article_graph(raw_graph, article_id=aid)
        serialized = SentenceGraphBuilder.serialize_graph(filtered_res["graph"])
        graph_art = {
            "article_id": filtered_res["article_id"],
            "url": filtered_res["url"],
            "title": filtered_res["title"],
            "similarity_threshold": float(SIMILARITY_THRESHOLD),
            "validation": filtered_res["validation"],
            "statistics": filtered_res["statistics"],
            **serialized,
        }

        graph_path = self.processed_dir / "graph_data.json"
        stats_path = self.processed_dir / "graph_statistics.json"
        graph_payload = self._read_json_safe(graph_path, {"articles": []})
        updated_articles = self._upsert_article_item(
            list(graph_payload.get("articles", [])),
            graph_art,
            article_id=aid,
            url=graph_art.get("url"),
        )

        per_article_stats = [art["statistics"] for art in updated_articles]
        all_retained_weights = [
            float(edge["weight"])
            for art in updated_articles
            for edge in art.get("edges", [])
        ]
        total_nodes = sum(int(s["node_count"]) for s in per_article_stats)
        total_before = sum(int(s["edge_count_before_filtering"]) for s in per_article_stats)
        total_non_zero_before = sum(int(s["non_zero_edge_count_before_filtering"]) for s in per_article_stats)
        total_after = sum(int(s["edge_count_after_filtering"]) for s in per_article_stats)
        total_removed = sum(int(s["removed_edge_count"]) for s in per_article_stats)
        total_isolated = sum(int(s["isolated_node_count"]) for s in per_article_stats)

        overall_stats = {
            "articles_processed": len(per_article_stats),
            "similarity_threshold": float(SIMILARITY_THRESHOLD),
            "total_nodes": total_nodes,
            "total_edges_before_filtering": total_before,
            "total_non_zero_edges_before_filtering": total_non_zero_before,
            "total_edges_after_filtering": total_after,
            "total_removed_edges": total_removed,
            "total_isolated_nodes": total_isolated,
            "average_degree_overall": (2.0 * total_after / total_nodes) if total_nodes else 0.0,
            "average_density_per_article": (
                sum(float(s["density"]) for s in per_article_stats) / len(per_article_stats)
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

        now_iso = datetime.now().isoformat()
        new_graph_payload = {
            "generated_at": now_iso,
            "graph_type": "undirected_weighted_graph",
            "similarity_threshold": float(SIMILARITY_THRESHOLD),
            "overall_statistics": overall_stats,
            "articles": updated_articles,
        }
        new_stats_payload = {
            "generated_at": now_iso,
            "similarity_threshold": float(SIMILARITY_THRESHOLD),
            "overall_statistics": overall_stats,
            "per_article_statistics": per_article_stats,
        }
        self._atomic_write_json(graph_path, new_graph_payload)
        self._atomic_write_json(stats_path, new_stats_payload)
        return graph_art

    def _step_pagerank(self, graph_article: dict[str, Any]) -> dict[str, Any]:
        aid = resolve_article_id(graph_article)
        scorer = TextRankScorer(
            damping_factor=DAMPING_FACTOR,
            max_iterations=MAX_ITERATIONS,
            tolerance=TOLERANCE,
            processed_dir=self.processed_dir,
        )
        pr_art = scorer.calculate_article_pagerank(graph_article)

        target_path = self.processed_dir / "pagerank_scores.json"
        default_payload = {
            "pagerank_config": {
                "algorithm": "NetworkX PageRank (TextRank)",
                "damping_factor": DAMPING_FACTOR,
                "max_iterations": MAX_ITERATIONS,
                "tolerance": TOLERANCE,
                "weight_attribute": "weight",
                "graph_type": "undirected_weighted_graph",
                "dangling_node_handling": "uniform redistribution over all nodes in the same article",
                "per_article_isolation": True,
            },
            "articles": [],
        }
        payload = self._read_json_safe(target_path, default_payload)
        updated_articles = self._upsert_article_item(
            list(payload.get("articles", [])),
            pr_art,
            article_id=aid,
            url=pr_art.get("url"),
        )

        all_scores = [
            float(sent["pagerank_score"])
            for art in updated_articles
            for sent in art.get("ranked_sentences", [])
        ]
        overall_stats = {
            "articles_processed": len(updated_articles),
            "total_nodes_scored": sum(int(art.get("node_count", 0)) for art in updated_articles),
            "total_valid_scores": sum(int(art.get("valid_score_count", 0)) for art in updated_articles),
            "total_edges": sum(int(art.get("edge_count", 0)) for art in updated_articles),
            "total_isolated_nodes": sum(int(art.get("isolated_node_count", 0)) for art in updated_articles),
            "min_score_overall": min(all_scores) if all_scores else 0.0,
            "max_score_overall": max(all_scores) if all_scores else 0.0,
            "mean_score_overall": (sum(all_scores) / len(all_scores)) if all_scores else 0.0,
        }
        new_payload = {
            "generated_at": datetime.now().isoformat(),
            "pagerank_config": payload.get("pagerank_config", default_payload["pagerank_config"]),
            "overall_statistics": overall_stats,
            "articles": updated_articles,
        }
        self._atomic_write_json(target_path, new_payload)
        return pr_art

    def _step_summarization(self, pagerank_article: dict[str, Any]) -> dict[str, Any]:
        aid = resolve_article_id(pagerank_article)
        extractor = SentenceExtractor(
            summary_ratio=SUMMARY_RATIO,
            min_sentences=MIN_SUMMARY_SENTENCES,
            processed_dir=self.processed_dir,
            output_dir=self.output_dir,
        )
        sum_art = extractor.summarize_article(pagerank_article)

        target_path = self.output_dir / "summaries.json"
        default_payload = {
            "summarization_config": {
                "method": "Extractive TextRank Summarization",
                "summary_ratio": SUMMARY_RATIO,
                "min_summary_sentences": MIN_SUMMARY_SENTENCES,
                "rounding": "ceil",
                "selection_order": "pagerank_score DESC, sentence_index ASC",
                "output_order": "sentence_index ASC",
            },
            "summaries": [],
        }
        payload = self._read_json_safe(target_path, default_payload)
        updated_summaries = self._upsert_article_item(
            list(payload.get("summaries", [])),
            sum_art,
            article_id=aid,
            url=sum_art.get("source_url"),
        )

        total_src = sum(int(s.get("total_sentences", 0)) for s in updated_summaries)
        total_sum = sum(int(s.get("summary_sentence_count", 0)) for s in updated_summaries)
        stats = {
            "articles_summarized": len(updated_summaries),
            "total_source_sentences": total_src,
            "total_summary_sentences": total_sum,
            "overall_summary_ratio": (total_sum / total_src) if total_src else 0.0,
            "all_articles_validated": all(all(s.get("validation", {}).values()) for s in updated_summaries),
        }
        new_payload = {
            "generated_at": datetime.now().isoformat(),
            "summarization_config": payload.get("summarization_config", default_payload["summarization_config"]),
            "statistics": stats,
            "summaries": updated_summaries,
        }
        self._atomic_write_json(target_path, new_payload)
        return sum_art

    def _step_reference_template(self, extracted_article: dict[str, Any]) -> dict[str, Any]:
        aid = resolve_article_id(extracted_article)
        ref_path = self.reference_dir / "reference_summaries_template.json"
        mgr = ReferenceSummaryManager(extracted_dir=self.extracted_dir, reference_dir=self.reference_dir)

        if ref_path.exists():
            payload = self._read_json_safe(ref_path, {})
            references = list(payload.get("references", []))
        else:
            payload = mgr.create_template_payload([extracted_article])
            references = []

        existing = next(
            (r for r in references if str(r.get("article_id")) == aid),
            None,
        )
        if existing is None:
            new_entry = {
                "article_id": aid,
                "title": str(extracted_article.get("title") or "").strip(),
                "source_url": str(extracted_article.get("url") or "").strip(),
                "reference_summary": "",
                "reference_sentence_count": 0,
                "annotator": "",
                "annotation_status": "pending",
                "notes": "Template otomatis untuk artikel baru; menunggu penulisan ringkasan acuan oleh manusia.",
            }
            references.append(new_entry)
            target_entry = new_entry
        else:
            # Pertahankan anotasi manusia dan status artikel yang sudah ada
            target_entry = existing

        payload["references"] = references
        validation = mgr.validate_references(payload, expected_count=len(references))
        payload["status_counts"] = {
            "total": validation["total_articles"],
            **validation["status_counts"],
        }
        payload["updated_at"] = datetime.now().isoformat()
        self._atomic_write_json(ref_path, payload)
        return target_entry

    def _step_rouge_evaluation(self) -> dict[str, Any]:
        evaluator = RougeEvaluator(output_dir=self.output_dir, reference_dir=self.reference_dir)
        return evaluator.evaluate_from_files(
            allow_provisional=True,
            save_outputs=True,
            skip_empty_references=True,
        )

    def run_article_pipeline(
        self,
        article_id: str | None = None,
        extracted_article: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Menjalankan Tahap 3–11 pipeline TextRank untuk satu artikel secara aman dan inkremental."""
        if extracted_article is None:
            if not article_id:
                raise ValueError("article_id atau extracted_article wajib diberikan.")
            ext_file = self.extracted_dir / "extracted_articles.json"
            articles = self._read_json_safe(ext_file, [])
            extracted_article = next(
                (a for a in articles if resolve_article_id(a) == str(article_id).strip()),
                None,
            )
            if extracted_article is None:
                raise KeyError(f"Artikel dengan article_id={article_id} tidak ditemukan di extracted_articles.json.")

        aid = resolve_article_id(extracted_article)
        article_url = extracted_article.get("url")
        steps: list[dict[str, Any]] = []
        stage_artifacts: dict[str, Any] = {}

        stage_defs = [
            ("Preprocessing Teks", lambda: self._step_preprocess(extracted_article)),
            (
                "Sentence Segmentation",
                lambda: self._step_segment_sentences(stage_artifacts["Preprocessing Teks"]),
            ),
            ("Pembobotan TF-IDF", lambda: self._step_tfidf(stage_artifacts["Sentence Segmentation"])),
            ("Cosine Similarity", lambda: self._step_cosine_similarity(stage_artifacts["Pembobotan TF-IDF"])),
            (
                "Graph Construction & Filtering",
                lambda: self._step_graph(
                    stage_artifacts["Sentence Segmentation"],
                    stage_artifacts["Cosine Similarity"],
                    stage_artifacts["Pembobotan TF-IDF"],
                ),
            ),
            ("PageRank / TextRank", lambda: self._step_pagerank(stage_artifacts["Graph Construction & Filtering"])),
            ("TextRank Summarization", lambda: self._step_summarization(stage_artifacts["PageRank / TextRank"])),
            ("Human Reference Template", lambda: self._step_reference_template(extracted_article)),
            ("Evaluasi ROUGE (Provisional)", lambda: self._step_rouge_evaluation()),
        ]

        failed_stage: str | None = None
        failed_error: str | None = None

        for idx, (stage_name, runner) in enumerate(stage_defs, start=1):
            if failed_stage is not None:
                steps.append(
                    {
                        "step": idx,
                        "name": stage_name,
                        "status": "skipped",
                        "detail": f"Dilewati karena tahap '{failed_stage}' gagal.",
                        "error": None,
                    }
                )
                continue

            try:
                res = runner()
                stage_artifacts[stage_name] = res
                detail = self._summarize_stage_detail(stage_name, res)
                steps.append(
                    {
                        "step": idx,
                        "name": stage_name,
                        "status": "completed",
                        "detail": detail,
                        "error": None,
                    }
                )
            except Exception as exc:
                logger.exception("Tahap pipeline '%s' gagal untuk artikel %s", stage_name, aid)
                failed_stage = stage_name
                failed_error = str(exc)
                steps.append(
                    {
                        "step": idx,
                        "name": stage_name,
                        "status": "failed",
                        "detail": f"Tahap gagal: {exc}",
                        "error": str(exc),
                    }
                )

        if failed_stage is not None:
            self._update_extracted_article_metadata(
                aid,
                article_url,
                {
                    "pipeline_status": "failed",
                    "pipeline_failed_stage": failed_stage,
                    "pipeline_error": failed_error,
                },
            )
            self._append_crawl_log(
                {
                    "timestamp": datetime.now().isoformat(),
                    "action": "run_article_pipeline",
                    "status": "failed",
                    "detail": f"Pipeline artikel {aid} gagal pada tahap '{failed_stage}': {failed_error}",
                }
            )
            return {
                "status": "failed",
                "pipeline_completed": False,
                "article_id": aid,
                "article": extracted_article,
                "failed_stage": failed_stage,
                "error": failed_error,
                "steps": steps,
                "message": f"Pipeline berhenti karena tahap '{failed_stage}' gagal: {failed_error}",
            }

        self._update_extracted_article_metadata(
            aid,
            article_url,
            {
                "pipeline_status": "completed",
                "pipeline_failed_stage": None,
                "pipeline_error": None,
            },
        )
        summary_res = stage_artifacts["TextRank Summarization"]
        rouge_res = stage_artifacts["Evaluasi ROUGE (Provisional)"]
        self._append_crawl_log(
            {
                "timestamp": datetime.now().isoformat(),
                "action": "run_article_pipeline",
                "status": "completed",
                "detail": (
                    f"Pipeline artikel {aid} selesai hingga Summarization "
                    f"({summary_res['summary_sentence_count']}/{summary_res['total_sentences']} kalimat), "
                    f"ROUGE={rouge_res['evaluation_status']}"
                ),
            }
        )
        return {
            "status": "completed",
            "pipeline_completed": True,
            "article_id": aid,
            "article": extracted_article,
            "summary": summary_res,
            "reference_entry": stage_artifacts["Human Reference Template"],
            "rouge_status": rouge_res["evaluation_status"],
            "steps": steps,
            "message": (
                f"Seluruh tahapan TextRank untuk artikel {aid} selesai "
                f"({summary_res['summary_sentence_count']} kalimat ringkasan; Human Reference berstatus 'pending'; "
                f"Evaluasi ROUGE berstatus '{rouge_res['evaluation_status']}')."
            ),
        }

    @staticmethod
    def _summarize_stage_detail(stage_name: str, res: dict[str, Any]) -> str:
        if stage_name == "Preprocessing Teks":
            return f"{res.get('word_count_before', 0)} -> {res.get('word_count_after', 0)} token bersih"
        if stage_name == "Sentence Segmentation":
            return f"{res.get('sentence_count', 0)} kalimat tersegmentasi"
        if stage_name == "Pembobotan TF-IDF":
            return f"Vocabulary {res.get('vocabulary_size', 0)} kata, {res.get('total_non_zero_features', 0)} fitur non-zero"
        if stage_name == "Cosine Similarity":
            return f"{res.get('pair_count', 0)} pasangan kalimat, max={res.get('max_similarity', 0.0):.4f}"
        if stage_name == "Graph Construction & Filtering":
            st = res.get("statistics", {})
            return (
                f"{st.get('node_count', 0)} node, {st.get('edge_count_after_filtering', 0)} edge (>= 0.2), "
                f"{st.get('isolated_node_count', 0)} isolated"
            )
        if stage_name == "PageRank / TextRank":
            return f"{res.get('node_count', 0)} node diskor, max={res.get('max_score', 0.0):.6f}"
        if stage_name == "TextRank Summarization":
            return f"{res.get('summary_sentence_count', 0)} dari {res.get('total_sentences', 0)} kalimat terpilih"
        if stage_name == "Human Reference Template":
            return f"Status referensi: {res.get('annotation_status', 'pending')}"
        if stage_name == "Evaluasi ROUGE (Provisional)":
            return f"Status evaluasi: {str(res.get('evaluation_status', 'provisional')).upper()}"
        return "Selesai"

    def crawl_and_process_url(self, raw_url: str, auto_process: bool = True) -> dict[str, Any]:
        """Menjalankan Crawling & Ekstraksi lalu otomatis melanjutkan pipeline TextRank end-to-end."""
        crawl_res = self.crawl_single_url(raw_url)
        status = crawl_res.get("status")
        if status == "duplicate":
            return {
                **crawl_res,
                "pipeline_completed": False,
                "steps": [
                    {
                        "step": 1,
                        "name": "URL Collection & Validasi",
                        "status": "duplicate",
                        "detail": crawl_res["message"],
                        "error": None,
                    }
                ],
            }
        if status != "extracted":
            return {
                **crawl_res,
                "pipeline_completed": False,
                "steps": [
                    {
                        "step": 1,
                        "name": "Crawling & Ekstraksi Artikel",
                        "status": "failed",
                        "detail": crawl_res.get("message", "Ekstraksi gagal."),
                        "error": crawl_res.get("error"),
                    }
                ],
            }

        extract_step = {
            "step": 0,
            "name": "Crawling & Ekstraksi Artikel",
            "status": "completed",
            "detail": f"Tersimpan dengan article_id={crawl_res['article_id']}",
            "error": None,
        }
        if not auto_process:
            return {
                **crawl_res,
                "pipeline_completed": False,
                "steps": [extract_step],
            }

        pipeline_res = self.run_article_pipeline(extracted_article=crawl_res["article"])
        combined_steps = [
            {**step, "step": idx}
            for idx, step in enumerate([extract_step, *pipeline_res.get("steps", [])], start=1)
        ]
        overall_status = "completed" if pipeline_res.get("pipeline_completed") else "pipeline_failed"
        return {
            **crawl_res,
            "status": overall_status,
            "extraction_status": "extracted",
            "pipeline_completed": pipeline_res.get("pipeline_completed", False),
            "failed_stage": pipeline_res.get("failed_stage"),
            "error": pipeline_res.get("error"),
            "summary": pipeline_res.get("summary"),
            "reference_entry": pipeline_res.get("reference_entry"),
            "rouge_status": pipeline_res.get("rouge_status"),
            "steps": combined_steps,
            "message": pipeline_res.get("message") or crawl_res.get("message"),
        }

    def update_reference_annotation(
        self,
        article_id: str,
        reference_summary: str,
        annotator: str,
        annotation_status: str,
        notes: str = "",
    ) -> dict[str, Any]:
        """Memperbarui Human Reference Summary melalui ReferenceSummaryManager."""
        ref_path = self.reference_dir / "reference_summaries_template.json"
        mgr = ReferenceSummaryManager(
            extracted_dir=self.extracted_dir,
            reference_dir=self.reference_dir,
        )
        return mgr.update_annotation(
            template_path=ref_path,
            article_id=article_id,
            reference_summary=reference_summary,
            annotator=annotator,
            annotation_status=annotation_status,
            notes=notes,
        )

    def approve_reference_annotation(
        self,
        article_id: str,
        annotator: str,
        notes: str = "",
    ) -> dict[str, Any]:
        """Persetujuan eksplisit oleh pengguna untuk menetapkan status 'approved'."""
        clean_annotator = (annotator or "").strip()
        if not clean_annotator:
            raise ValueError("Nama anotator wajib diisi sebelum menyetujui (approve) reference summary.")

        ref_path = self.reference_dir / "reference_summaries_template.json"
        payload = json.loads(ref_path.read_text(encoding="utf-8"))
        target = next(
            (r for r in payload.get("references", []) if str(r.get("article_id")) == str(article_id).strip()),
            None,
        )
        if target is None:
            raise KeyError(f"article_id={article_id} tidak ditemukan pada reference_summaries_template.json.")

        existing_summary = str(target.get("reference_summary") or "").strip()
        if not existing_summary:
            raise ValueError("Reference summary masih kosong dan tidak dapat disetujui.")

        effective_notes = notes.strip() if notes and notes.strip() else str(target.get("notes") or "")
        mgr = ReferenceSummaryManager(
            extracted_dir=self.extracted_dir,
            reference_dir=self.reference_dir,
        )
        return mgr.update_annotation(
            template_path=ref_path,
            article_id=article_id,
            reference_summary=existing_summary,
            annotator=clean_annotator,
            annotation_status="approved",
            notes=effective_notes,
        )

    def run_rouge_evaluation(self, mode: str = "provisional") -> dict[str, Any]:
        """Menjalankan RougeEvaluator sesuai aturan validasi status referensi."""
        allow_provisional = mode != "final"
        evaluator = RougeEvaluator(
            output_dir=self.output_dir,
            reference_dir=self.reference_dir,
        )
        return evaluator.evaluate_from_files(
            allow_provisional=allow_provisional,
            save_outputs=True,
            skip_empty_references=allow_provisional,
        )
