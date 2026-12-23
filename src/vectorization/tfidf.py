"""Modul pembobotan kata menggunakan Term Frequency-Inverse Document Frequency (TF-IDF).

Pembobotan dilakukan secara terpisah untuk setiap artikel agar vocabulary dan
statistik IDF hanya merepresentasikan konteks kalimat di dalam artikel yang sama.

Rumus matematis yang digunakan (konsisten dengan smooth IDF scikit-learn):
- TF(t, d) = frekuensi kata t pada kalimat d / jumlah token pada kalimat d
- IDF(t) = ln((N + 1) / (DF(t) + 1)) + 1
- TF-IDF(t, d) = TF(t, d) * IDF(t)
- Normalisasi vektor: L2-norm sehingga ||v||_2 = 1 untuk kalimat berfitur non-zero,
  dan ||v||_2 = 0.0 untuk vektor kosong.
"""

from collections import Counter
from datetime import datetime
import json
import logging
import math
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer as SklearnTfidfVectorizer

from config import PROCESSED_DATA_DIR

logger = logging.getLogger(__name__)


def _ensure_finite_list(values: Iterable[float], label: str) -> list[float]:
    checked: list[float] = []
    for idx, raw in enumerate(values):
        val = float(raw)
        if not math.isfinite(val):
            raise ValueError(f"Nilai non-finite ({val}) terdeteksi pada {label} indeks {idx}.")
        checked.append(val)
    return checked


def _normalize_token_sequence(tokens: Any) -> list[str]:
    if not isinstance(tokens, (list, tuple)):
        return []
    return [str(tok).strip() for tok in tokens if isinstance(tok, str) and tok.strip()]


class SentenceTfidfVectorizer:
    """Vectorizer TF-IDF per artikel berbasis token hasil preprocessing kalimat."""

    def __init__(self, norm: str | None = "l2", processed_dir: str | Path = PROCESSED_DATA_DIR) -> None:
        if norm not in ("l2", None):
            raise ValueError(f"Mode normalisasi tidak didukung: {norm!r}. Gunakan 'l2' atau None.")
        self.norm = norm
        self.processed_dir = Path(processed_dir)
        self.vocabulary_: list[str] = []
        self.vocab_index_: dict[str, int] = {}
        self.idf_: list[float] = []
        self.document_frequency_: dict[str, int] = {}
        self.num_documents_: int = 0
        self.is_fitted_: bool = False

    def calculate_tf(
        self,
        tokens: Sequence[str],
        vocabulary: Sequence[str] | None = None,
    ) -> list[float]:
        """Menghitung vektor TF(t, d) = freq(t, d) / total_tokens(d) terhadap vocabulary."""
        active_vocab = list(vocabulary) if vocabulary is not None else self.vocabulary_
        if not active_vocab:
            return []

        cleaned_tokens = _normalize_token_sequence(tokens)
        total_tokens = len(cleaned_tokens)
        if total_tokens == 0:
            return [0.0] * len(active_vocab)

        counts = Counter(cleaned_tokens)
        tf_vector = [counts.get(term, 0) / total_tokens for term in active_vocab]
        return _ensure_finite_list(tf_vector, "tf_values")

    def calculate_idf(
        self,
        token_documents: Sequence[Sequence[str]],
        vocabulary: Sequence[str] | None = None,
    ) -> tuple[list[str], list[float], dict[str, int]]:
        """Menghitung IDF(t) = ln((N + 1) / (DF(t) + 1)) + 1 untuk setiap kata pada vocabulary."""
        normalized_docs = [_normalize_token_sequence(doc) for doc in token_documents]
        num_docs = len(normalized_docs)

        if vocabulary is not None:
            active_vocab = list(vocabulary)
        else:
            active_vocab = sorted({tok for doc in normalized_docs for tok in doc})

        if not active_vocab:
            return [], [], {}

        df_counter: Counter[str] = Counter()
        vocab_set = set(active_vocab)
        for doc in normalized_docs:
            for term in set(doc):
                if term in vocab_set:
                    df_counter[term] += 1

        idf_values = [
            math.log((num_docs + 1) / (df_counter.get(term, 0) + 1)) + 1.0
            for term in active_vocab
        ]
        checked_idf = _ensure_finite_list(idf_values, "idf_values")
        df_map = {term: int(df_counter.get(term, 0)) for term in active_vocab}
        return active_vocab, checked_idf, df_map

    def calculate_tfidf(
        self,
        tf_values: Sequence[float],
        idf_values: Sequence[float],
        norm: str | None = "l2",
    ) -> tuple[list[float], float]:
        """Menghitung vektor TF-IDF(t, d) = TF(t, d) * IDF(t) beserta L2 norm."""
        tf_checked = _ensure_finite_list(tf_values, "tf_values")
        idf_checked = _ensure_finite_list(idf_values, "idf_values")

        if len(tf_checked) != len(idf_checked):
            raise ValueError(
                f"Dimensi TF ({len(tf_checked)}) tidak sama dengan dimensi IDF ({len(idf_checked)})."
            )
        if not tf_checked:
            return [], 0.0

        raw_tfidf = [tf * idf for tf, idf in zip(tf_checked, idf_checked)]
        raw_norm = math.sqrt(sum(val * val for val in raw_tfidf))
        if not math.isfinite(raw_norm):
            raise ValueError("Norma vektor TF-IDF tidak valid (non-finite).")

        if raw_norm == 0.0:
            return [0.0] * len(raw_tfidf), 0.0

        if norm == "l2":
            normalized = [val / raw_norm for val in raw_tfidf]
            checked = _ensure_finite_list(normalized, "tfidf_vector")
            final_norm = math.sqrt(sum(val * val for val in checked))
            return checked, float(final_norm)

        checked = _ensure_finite_list(raw_tfidf, "tfidf_vector")
        return checked, float(raw_norm)

    def fit(self, token_documents: Sequence[Sequence[str]]) -> "SentenceTfidfVectorizer":
        """Membangun vocabulary dan vektor IDF dari kumpulan kalimat satu artikel."""
        normalized_docs = [_normalize_token_sequence(doc) for doc in token_documents]
        vocab, idf_values, df_map = self.calculate_idf(normalized_docs)

        self.vocabulary_ = vocab
        self.vocab_index_ = {term: idx for idx, term in enumerate(vocab)}
        self.idf_ = idf_values
        self.document_frequency_ = df_map
        self.num_documents_ = len(normalized_docs)
        self.is_fitted_ = True
        return self

    def transform(self, token_documents: Sequence[Sequence[str]]) -> list[dict[str, Any]]:
        """Mengubah daftar dokumen token kalimat menjadi representasi vektor TF-IDF."""
        if not self.is_fitted_:
            raise RuntimeError("Vectorizer belum di-fit. Panggil fit() atau fit_transform() terlebih dahulu.")

        results: list[dict[str, Any]] = []
        for raw_doc in token_documents:
            tokens = _normalize_token_sequence(raw_doc)
            tf_vec = self.calculate_tf(tokens, vocabulary=self.vocabulary_)
            tfidf_vec, vec_norm = self.calculate_tfidf(tf_vec, self.idf_, norm=self.norm)

            non_zero = [
                {
                    "index": idx,
                    "term": term,
                    "tf": tf_vec[idx],
                    "idf": self.idf_[idx],
                    "tfidf": tfidf_vec[idx],
                }
                for idx, term in enumerate(self.vocabulary_)
                if tfidf_vec[idx] != 0.0
            ]
            results.append(
                {
                    "vocabulary": list(self.vocabulary_),
                    "tf_values": tf_vec,
                    "idf_values": list(self.idf_),
                    "tfidf_vector": tfidf_vec,
                    "vector_norm": vec_norm,
                    "non_zero_features": non_zero,
                }
            )
        return results

    def fit_transform(self, token_documents: Sequence[Sequence[str]]) -> list[dict[str, Any]]:
        """Melakukan fit pada dokumen kalimat lalu mengembalikan vektor TF-IDF."""
        return self.fit(token_documents).transform(token_documents)

    @staticmethod
    def verify_with_sklearn(token_documents: Sequence[Sequence[str]]) -> np.ndarray:
        """Menghitung matriks TF-IDF pembanding menggunakan scikit-learn TfidfVectorizer."""
        normalized_docs = [_normalize_token_sequence(doc) for doc in token_documents]
        vocab = sorted({tok for doc in normalized_docs for tok in doc})
        if not normalized_docs or not vocab:
            return np.zeros((len(normalized_docs), len(vocab)), dtype=float)

        sklearn_vec = SklearnTfidfVectorizer(
            tokenizer=lambda doc: doc,
            preprocessor=lambda doc: doc,
            token_pattern=None,
            lowercase=False,
            smooth_idf=True,
            sublinear_tf=False,
            norm="l2",
            vocabulary=vocab,
        )
        return sklearn_vec.fit_transform(normalized_docs).toarray()

    def vectorize_article(self, article: dict[str, Any]) -> dict[str, Any]:
        """Menghitung vektor TF-IDF seluruh kalimat di dalam satu artikel secara terisolasi."""
        article_id = article.get("article_id")
        sentences = list(article.get("sentences") or [])
        token_docs = [_normalize_token_sequence(sent.get("stemmed_tokens")) for sent in sentences]

        # Gunakan instance terpisah per artikel agar statistik IDF & vocabulary tidak bercampur
        article_vectorizer = SentenceTfidfVectorizer(norm=self.norm, processed_dir=self.processed_dir)
        transformed = article_vectorizer.fit_transform(token_docs) if sentences else []

        vector_records: list[dict[str, Any]] = []
        empty_vector_count = 0
        non_zero_counts: list[int] = []

        for sent, vec_data in zip(sentences, transformed):
            if vec_data["vector_norm"] == 0.0:
                empty_vector_count += 1
            non_zero_counts.append(len(vec_data["non_zero_features"]))

            vector_records.append(
                {
                    "article_id": sent.get("article_id", article_id),
                    "sentence_id": sent.get("sentence_id"),
                    "sentence_index": sent.get("sentence_index"),
                    "original_sentence": sent.get("original_sentence"),
                    "tokens": list(sent.get("tokens") or []),
                    "stemmed_tokens": list(sent.get("stemmed_tokens") or []),
                    "vocabulary": vec_data["vocabulary"],
                    "tf_values": vec_data["tf_values"],
                    "idf_values": vec_data["idf_values"],
                    "tfidf_vector": vec_data["tfidf_vector"],
                    "vector_norm": vec_data["vector_norm"],
                    "non_zero_features": vec_data["non_zero_features"],
                }
            )

        vocab_size = len(article_vectorizer.vocabulary_)
        return {
            "article_id": article_id,
            "url": article.get("url"),
            "title": article.get("title"),
            "sentence_count": len(vector_records),
            "vocabulary_size": vocab_size,
            "vector_dimension": vocab_size,
            "empty_vector_count": empty_vector_count,
            "total_non_zero_features": sum(non_zero_counts),
            "vocabulary": list(article_vectorizer.vocabulary_),
            "idf_values": list(article_vectorizer.idf_),
            "sentences": vector_records,
        }

    def vectorize_batch(self, articles: Sequence[dict[str, Any]]) -> dict[str, Any]:
        """Menghitung vektor TF-IDF untuk beberapa artikel secara terpisah per artikel."""
        vectorized_articles: list[dict[str, Any]] = []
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

            vectorized_articles.append(self.vectorize_article(article))

        total_articles = len(vectorized_articles)
        total_sentences = sum(art["sentence_count"] for art in vectorized_articles)
        empty_vectors = sum(art["empty_vector_count"] for art in vectorized_articles)
        total_non_zero = sum(art["total_non_zero_features"] for art in vectorized_articles)

        statistics = {
            "articles_processed": total_articles,
            "duplicate_articles_skipped": duplicate_articles_skipped,
            "total_sentences": total_sentences,
            "non_empty_vectors": total_sentences - empty_vectors,
            "empty_vectors": empty_vectors,
            "total_non_zero_features": total_non_zero,
            "average_non_zero_per_sentence": round(total_non_zero / total_sentences, 2) if total_sentences else 0.0,
            "vocabularies_per_article": {
                str(art["article_id"]): art["vocabulary_size"] for art in vectorized_articles
            },
        }

        return {
            "generated_at": datetime.now().isoformat(),
            "vectorizer_config": {
                "method": "TF-IDF per article",
                "tf_formula": "count(t, d) / total_tokens(d)",
                "idf_formula": "ln((N + 1) / (DF(t) + 1)) + 1",
                "tfidf_formula": "TF(t, d) * IDF(t)",
                "normalization": self.norm or "none",
                "token_source": "stemmed_tokens",
            },
            "statistics": statistics,
            "articles": vectorized_articles,
        }

    def save_vectors_to_json(
        self,
        vectorized_data: dict[str, Any],
        output_path: str | Path | None = None,
    ) -> Path:
        """Menyimpan hasil vektorisasi TF-IDF ke JSON tanpa menimpa berkas tahap sebelumnya."""
        target_path = (
            Path(output_path)
            if output_path
            else self.processed_dir / "sentence_vectors.json"
        )
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(
            json.dumps(vectorized_data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info(
            "Menyimpan vektor TF-IDF untuk %s kalimat dari %s artikel ke %s.",
            vectorized_data.get("statistics", {}).get("total_sentences", 0),
            vectorized_data.get("statistics", {}).get("articles_processed", 0),
            target_path,
        )
        return target_path

    def vectorize_sentence_file(
        self,
        input_path: str | Path | None = None,
        output_path: str | Path | None = None,
    ) -> dict[str, Any]:
        """Membaca data/processed/article_sentences.json lalu menyimpan vektor ke sentence_vectors.json."""
        source_path = (
            Path(input_path)
            if input_path
            else self.processed_dir / "article_sentences.json"
        )
        if not source_path.exists():
            raise FileNotFoundError(f"Berkas segmentasi kalimat tidak ditemukan: {source_path}")

        payload = json.loads(source_path.read_text(encoding="utf-8"))
        articles = payload.get("articles") if isinstance(payload, dict) else payload
        if not isinstance(articles, list):
            raise ValueError(f"Format JSON segmentasi kalimat tidak valid: {source_path}")

        vectorized = self.vectorize_batch(articles)
        saved_path = self.save_vectors_to_json(vectorized, output_path=output_path)
        vectorized["output_file"] = str(saved_path)
        return vectorized

    @staticmethod
    def save_article_vectors_to_database(
        repository: Any,
        run_id: int,
        sentence_id_map: dict[int, int],
        vectorized_article: dict[str, Any],
    ) -> list[int]:
        """Memetakan vektor TF-IDF satu artikel ke skema tabel sentence_vectors."""
        db_rows = []
        for sent in vectorized_article.get("sentences", []):
            sent_idx = int(sent["sentence_index"])
            if sent_idx not in sentence_id_map:
                raise KeyError(f"sentence_index {sent_idx} tidak ditemukan pada sentence_id_map database.")
            db_rows.append(
                {
                    "sentence_id": sentence_id_map[sent_idx],
                    "vocabulary": sent["vocabulary"],
                    "tfidf_values": sent["tfidf_vector"],
                    "vector_norm": sent["vector_norm"],
                }
            )
        return repository.insert_sentence_vectors(run_id=run_id, vectors=db_rows)


# Alias agar mudah diakses dan tidak bertabrakan dengan sklearn.feature_extraction.text.TfidfVectorizer
TfidfVectorizer = SentenceTfidfVectorizer
