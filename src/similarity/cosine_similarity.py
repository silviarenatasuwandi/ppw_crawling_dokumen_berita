"""Modul perhitungan Cosine Similarity antar vektor kalimat TF-IDF.

Perhitungan dilakukan secara terpisah untuk setiap artikel menggunakan rumus:
cos(A, B) = (A · B) / (||A|| * ||B||)

Seluruh pasangan kalimat unik (i < j) dihitung tanpa perbandingan lintas artikel,
tanpa self-similarity, dan tanpa membuang pasangan bernilai rendah pada tahap ini.
"""

from datetime import datetime
import json
import logging
import math
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity as sklearn_cosine_similarity

from config import PROCESSED_DATA_DIR, SIMILARITY_THRESHOLD

logger = logging.getLogger(__name__)


def _validate_vector(vector: Sequence[float], label: str) -> list[float]:
    if not isinstance(vector, (list, tuple, np.ndarray)):
        raise TypeError(f"{label} harus berupa sequence numerik.")
    cleaned: list[float] = []
    for idx, raw in enumerate(vector):
        val = float(raw)
        if not math.isfinite(val):
            raise ValueError(f"Nilai non-finite ({val}) terdeteksi pada {label} indeks {idx}.")
        cleaned.append(val)
    return cleaned


class CosineSimilarityCalculator:
    """Kalkulator Cosine Similarity antarvektor TF-IDF kalimat per artikel."""

    def __init__(self, processed_dir: str | Path = PROCESSED_DATA_DIR) -> None:
        self.processed_dir = Path(processed_dir)

    @staticmethod
    def calculate_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
        """Menghitung cos(A, B) = (A · B) / (||A|| * ||B||) secara aman."""
        a = _validate_vector(vec_a, "vec_a")
        b = _validate_vector(vec_b, "vec_b")

        if len(a) != len(b):
            raise ValueError(f"Dimensi vektor tidak sama: {len(a)} != {len(b)}.")
        if not a:
            return 0.0

        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(y * y for y in b))
        if not (math.isfinite(norm_a) and math.isfinite(norm_b)):
            raise ValueError("Norma vektor tidak valid (non-finite).")
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0

        dot_product = sum(x * y for x, y in zip(a, b))
        raw_sim = dot_product / (norm_a * norm_b)
        if not math.isfinite(raw_sim):
            raise ValueError("Hasil cosine similarity tidak valid (non-finite).")

        # Koreksi galat pembulatan floating-point kecil agar tetap di [-1.0, 1.0]
        if raw_sim > 1.0 and raw_sim - 1.0 < 1e-12:
            raw_sim = 1.0
        elif raw_sim < -1.0 and -1.0 - raw_sim < 1e-12:
            raw_sim = -1.0
        elif abs(raw_sim) < 1e-15:
            raw_sim = 0.0

        return float(raw_sim)

    def calculate_pair_similarity(
        self,
        sentence_a: dict[str, Any],
        sentence_b: dict[str, Any],
    ) -> dict[str, Any]:
        """Menghitung cosine similarity untuk satu pasangan kalimat dari artikel yang sama."""
        art_a = sentence_a.get("article_id")
        art_b = sentence_b.get("article_id")
        if art_a is not None and art_b is not None and art_a != art_b:
            raise ValueError(f"Tidak boleh membandingkan kalimat lintas artikel ({art_a} != {art_b}).")

        idx_a = sentence_a.get("sentence_index")
        idx_b = sentence_b.get("sentence_index")
        if idx_a is not None and idx_b is not None and idx_a == idx_b:
            raise ValueError("Tidak boleh membandingkan kalimat dengan dirinya sendiri.")

        score = self.calculate_similarity(
            sentence_a.get("tfidf_vector") or [],
            sentence_b.get("tfidf_vector") or [],
        )
        return {
            "article_id": art_a if art_a is not None else art_b,
            "sentence_id_1": sentence_a.get("sentence_id"),
            "sentence_id_2": sentence_b.get("sentence_id"),
            "sentence_index_1": idx_a,
            "sentence_index_2": idx_b,
            "sentence_1": sentence_a.get("original_sentence"),
            "sentence_2": sentence_b.get("original_sentence"),
            "similarity_score": score,
        }

    def calculate_similarity_matrix(self, vectors: Sequence[Sequence[float]]) -> list[list[float]]:
        """Menghitung matriks simetris cosine similarity N x N untuk kumpulan vektor kalimat."""
        validated = [_validate_vector(vec, f"vectors[{i}]") for i, vec in enumerate(vectors)]
        n = len(validated)
        if n == 0:
            return []

        dim = len(validated[0])
        for i, vec in enumerate(validated):
            if len(vec) != dim:
                raise ValueError(f"Dimensi vectors[{i}] ({len(vec)}) berbeda dari dimensi awal ({dim}).")

        if dim == 0:
            return [[0.0] * n for _ in range(n)]

        arr = np.asarray(validated, dtype=float)
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        non_zero_mask = (norms[:, 0] > 0.0)

        normalized = np.zeros_like(arr)
        normalized[non_zero_mask] = arr[non_zero_mask] / norms[non_zero_mask]
        matrix = normalized @ normalized.T

        # Paksa simetri eksak & diagonal tepat 1.0 untuk vektor non-zero, 0.0 untuk vektor nol
        matrix = 0.5 * (matrix + matrix.T)
        matrix = np.clip(matrix, -1.0, 1.0)
        for i in range(n):
            matrix[i, i] = 1.0 if non_zero_mask[i] else 0.0

        if not np.all(np.isfinite(matrix)):
            raise ValueError("Matriks similarity mengandung nilai non-finite.")

        return [[float(val) for val in row] for row in matrix.tolist()]

    @staticmethod
    def verify_with_sklearn(vectors: Sequence[Sequence[float]]) -> np.ndarray:
        """Menghitung matriks similarity pembanding menggunakan sklearn.metrics.pairwise.cosine_similarity."""
        validated = [_validate_vector(vec, f"vectors[{i}]") for i, vec in enumerate(vectors)]
        if not validated:
            return np.zeros((0, 0), dtype=float)
        if len(validated[0]) == 0:
            n = len(validated)
            return np.zeros((n, n), dtype=float)
        arr = np.asarray(validated, dtype=float)
        return sklearn_cosine_similarity(arr)

    @staticmethod
    def validate_similarity_matrix(
        matrix: Sequence[Sequence[float]],
        vector_norms: Sequence[float] | None = None,
        require_non_negative: bool = True,
        tolerance: float = 1e-9,
    ) -> dict[str, Any]:
        """Memvalidasi simetri, diagonal, rentang nilai, dan keterbatasan numerik matriks."""
        n = len(matrix)
        for i, row in enumerate(matrix):
            if len(row) != n:
                raise ValueError(f"Matriks similarity harus persegi (baris {i} berpanjang {len(row)} != {n}).")

        if vector_norms is not None and len(vector_norms) != n:
            raise ValueError("Panjang vector_norms harus sama dengan ukuran matriks.")

        min_bound = -tolerance if require_non_negative else -1.0 - tolerance
        max_bound = 1.0 + tolerance

        for i in range(n):
            diag = float(matrix[i][i])
            if not math.isfinite(diag):
                raise ValueError(f"Nilai diagonal [{i}][{i}] non-finite.")
            expected_diag = 1.0 if (vector_norms is None or float(vector_norms[i]) > 0.0) else 0.0
            if abs(diag - expected_diag) > tolerance:
                raise ValueError(
                    f"Diagonal [{i}][{i}] = {diag}, diharapkan {expected_diag}."
                )

            for j in range(i, n):
                val_ij = float(matrix[i][j])
                val_ji = float(matrix[j][i])
                if not (math.isfinite(val_ij) and math.isfinite(val_ji)):
                    raise ValueError(f"Nilai non-finite pada posisi ({i}, {j}).")
                if abs(val_ij - val_ji) > tolerance:
                    raise ValueError(f"Matriks tidak simetris pada ({i}, {j}): {val_ij} != {val_ji}.")
                if val_ij < min_bound or val_ij > max_bound:
                    raise ValueError(f"Nilai similarity di luar rentang valid pada ({i}, {j}): {val_ij}.")

        return {
            "matrix_size": n,
            "is_symmetric": True,
            "diagonal_valid": True,
            "range_valid": True,
            "all_finite": True,
        }

    def calculate_article_similarity(self, article: dict[str, Any]) -> dict[str, Any]:
        """Menghitung matriks dan seluruh pasangan unik (i < j) cosine similarity satu artikel."""
        article_id = article.get("article_id")
        sentences = sorted(
            list(article.get("sentences") or []),
            key=lambda s: int(s.get("sentence_index", 0)),
        )
        n = len(sentences)
        vectors = [sent.get("tfidf_vector") or [] for sent in sentences]
        norms = [float(sent.get("vector_norm", 0.0)) for sent in sentences]

        matrix = self.calculate_similarity_matrix(vectors)
        validation = self.validate_similarity_matrix(matrix, vector_norms=norms, require_non_negative=True)

        pairs: list[dict[str, Any]] = []
        scores_only: list[float] = []
        for i in range(n):
            for j in range(i + 1, n):
                sent_i = sentences[i]
                sent_j = sentences[j]
                if sent_i.get("article_id", article_id) != article_id or sent_j.get("article_id", article_id) != article_id:
                    raise ValueError("Ditemukan kalimat lintas artikel dalam satu grup artikel.")

                score = float(matrix[i][j])
                # Pastikan pasangan TF-IDF nonnegatif berada pada [0.0, 1.0]
                if score < 0.0 and abs(score) < 1e-12:
                    score = 0.0
                scores_only.append(score)
                pairs.append(
                    {
                        "article_id": article_id,
                        "sentence_id_1": sent_i.get("sentence_id"),
                        "sentence_id_2": sent_j.get("sentence_id"),
                        "sentence_index_1": sent_i.get("sentence_index"),
                        "sentence_index_2": sent_j.get("sentence_index"),
                        "sentence_1": sent_i.get("original_sentence"),
                        "sentence_2": sent_j.get("original_sentence"),
                        "similarity_score": score,
                    }
                )

        expected_pairs = n * (n - 1) // 2
        if len(pairs) != expected_pairs:
            raise AssertionError(f"Jumlah pasangan ({len(pairs)}) != N(N-1)/2 ({expected_pairs}).")

        zero_count = sum(1 for val in scores_only if val == 0.0)
        return {
            "article_id": article_id,
            "url": article.get("url"),
            "title": article.get("title"),
            "sentence_count": n,
            "pair_count": len(pairs),
            "expected_pair_count": expected_pairs,
            "zero_similarity_count": zero_count,
            "non_zero_similarity_count": len(scores_only) - zero_count,
            "min_similarity": min(scores_only) if scores_only else 0.0,
            "max_similarity": max(scores_only) if scores_only else 0.0,
            "mean_similarity": (sum(scores_only) / len(scores_only)) if scores_only else 0.0,
            "validation": validation,
            "similarity_matrix": matrix,
            "pairs": pairs,
        }

    def calculate_batch_similarity(self, articles: Sequence[dict[str, Any]]) -> dict[str, Any]:
        """Menghitung Cosine Similarity untuk seluruh artikel secara terpisah per artikel."""
        article_results: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        duplicate_articles_skipped = 0

        for article in articles:
            if not isinstance(article, dict):
                continue
            dedup_key = str(article.get("url") or article.get("article_id") or "").strip()
            if dedup_key:
                if dedup_key in seen_keys:
                    duplicate_articles_skipped += 1
                    continue
                seen_keys.add(dedup_key)

            article_results.append(self.calculate_article_similarity(article))

        all_scores = [p["similarity_score"] for art in article_results for p in art["pairs"]]
        total_pairs = sum(art["pair_count"] for art in article_results)
        total_zeros = sum(art["zero_similarity_count"] for art in article_results)

        statistics = {
            "articles_processed": len(article_results),
            "duplicate_articles_skipped": duplicate_articles_skipped,
            "total_sentences": sum(art["sentence_count"] for art in article_results),
            "total_pairs": total_pairs,
            "zero_similarity_pairs": total_zeros,
            "non_zero_similarity_pairs": total_pairs - total_zeros,
            "min_similarity": min(all_scores) if all_scores else 0.0,
            "max_similarity": max(all_scores) if all_scores else 0.0,
            "mean_similarity": (sum(all_scores) / len(all_scores)) if all_scores else 0.0,
        }

        return {
            "generated_at": datetime.now().isoformat(),
            "similarity_config": {
                "metric": "cosine_similarity",
                "formula": "(A · B) / (||A|| * ||B||)",
                "unique_pairs_only": True,
                "pair_condition": "i < j",
                "per_article_isolation": True,
            },
            "statistics": statistics,
            "articles": article_results,
        }

    def save_similarity_to_json(
        self,
        similarity_data: dict[str, Any],
        output_path: str | Path | None = None,
    ) -> Path:
        """Menyimpan hasil Cosine Similarity ke JSON tanpa menimpa berkas tahap sebelumnya."""
        target_path = (
            Path(output_path)
            if output_path
            else self.processed_dir / "similarity_scores.json"
        )
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(
            json.dumps(similarity_data, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        logger.info(
            "Menyimpan %s pasangan similarity dari %s artikel ke %s.",
            similarity_data.get("statistics", {}).get("total_pairs", 0),
            similarity_data.get("statistics", {}).get("articles_processed", 0),
            target_path,
        )
        return target_path

    def calculate_from_vector_file(
        self,
        input_path: str | Path | None = None,
        output_path: str | Path | None = None,
    ) -> dict[str, Any]:
        """Membaca sentence_vectors.json dan menyimpan hasil ke similarity_scores.json."""
        source_path = (
            Path(input_path)
            if input_path
            else self.processed_dir / "sentence_vectors.json"
        )
        if not source_path.exists():
            raise FileNotFoundError(f"Berkas vektor TF-IDF tidak ditemukan: {source_path}")

        payload = json.loads(source_path.read_text(encoding="utf-8"))
        articles = payload.get("articles") if isinstance(payload, dict) else payload
        if not isinstance(articles, list):
            raise ValueError(f"Format JSON vektor TF-IDF tidak valid: {source_path}")

        result = self.calculate_batch_similarity(articles)
        saved_path = self.save_similarity_to_json(result, output_path=output_path)
        result["output_file"] = str(saved_path)
        return result

    @staticmethod
    def save_article_similarity_to_database(
        repository: Any,
        run_id: int,
        sentence_id_map: dict[int, int],
        article_similarity: dict[str, Any],
        similarity_threshold: float = SIMILARITY_THRESHOLD,
    ) -> list[int]:
        """Memetakan pasangan cosine similarity satu artikel ke tabel similarity_scores."""
        db_rows = []
        for pair in article_similarity.get("pairs", []):
            idx_1 = int(pair["sentence_index_1"])
            idx_2 = int(pair["sentence_index_2"])
            if idx_1 not in sentence_id_map or idx_2 not in sentence_id_map:
                raise KeyError(f"Indeks kalimat ({idx_1}, {idx_2}) tidak ditemukan pada sentence_id_map.")

            score = float(pair["similarity_score"])
            db_rows.append(
                {
                    "sentence_a_id": sentence_id_map[idx_1],
                    "sentence_b_id": sentence_id_map[idx_2],
                    "cosine_similarity": score,
                    "is_retained": score >= float(similarity_threshold),
                }
            )
        return repository.insert_similarity_scores(run_id=run_id, scores=db_rows)
