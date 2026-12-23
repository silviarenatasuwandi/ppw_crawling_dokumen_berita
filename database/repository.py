"""Modul repository untuk operasi akses data pada database MySQL (textrank_db).

Seluruh query menggunakan parameterized placeholders (%s) dan dijalankan dalam
batas transaksi eksplisit (commit saat berhasil, rollback saat gagal) sesuai
skema pada database/database.sql.
"""

from datetime import datetime
import json
import logging
from typing import Any, Callable, Iterable

from mysql.connector import Error as MySQLError

from config import (
    DAMPING_FACTOR,
    MAX_ITERATIONS,
    SIMILARITY_THRESHOLD,
    SUMMARY_RATIO,
    TOLERANCE,
)
from database.connection import get_cursor

logger = logging.getLogger(__name__)

ARTICLE_STATUSES = ("discovered", "crawled", "extracted", "processed", "failed")
RUN_STATUSES = ("pending", "running", "completed", "failed")


class RepositoryError(RuntimeError):
    """Kesalahan saat menjalankan operasi baca/tulis pada database repository."""


def _serialize_json(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def _deserialize_json(value: Any) -> Any:
    if isinstance(value, (bytes, bytearray)):
        value = value.decode("utf-8")
    if isinstance(value, str):
        return json.loads(value)
    return value


def _validate_choice(value: str, allowed: tuple[str, ...], field_name: str) -> str:
    if value not in allowed:
        raise ValueError(f"Nilai {field_name} tidak valid: {value!r}. Pilihan: {allowed}")
    return value


class TextRankRepository:
    """Pusat operasi database untuk seluruh tabel pada skema textrank_db."""

    def __init__(self, config_override: dict[str, Any] | None = None) -> None:
        self._config_override = config_override

    def _cursor(self, dictionary: bool = True, commit: bool = False):
        return get_cursor(
            dictionary=dictionary,
            commit=commit,
            config_override=self._config_override,
        )

    # ------------------------------------------------------------------
    # A. Artikel (tabel: articles)
    # ------------------------------------------------------------------

    def insert_article(
        self,
        title: str,
        url: str,
        category: str | None = None,
        author: str | None = None,
        published_date: datetime | str | None = None,
        content: str | None = None,
        crawled_at: datetime | str | None = None,
        status: str = "discovered",
        error_message: str | None = None,
    ) -> int:
        """Menyimpan artikel baru atau mengembalikan article_id jika URL sudah ada."""
        if not title or not title.strip():
            raise ValueError("Judul artikel (title) tidak boleh kosong.")
        if not url or not url.strip():
            raise ValueError("URL artikel (url) tidak boleh kosong.")
        _validate_choice(status, ARTICLE_STATUSES, "articles.status")

        clean_url = url.strip()
        try:
            with self._cursor(dictionary=True, commit=True) as (_, cursor):
                cursor.execute(
                    "SELECT article_id FROM articles WHERE url = %s LIMIT 1",
                    (clean_url,),
                )
                existing = cursor.fetchone()
                if existing is not None:
                    article_id = int(existing["article_id"])
                    logger.info(
                        "Artikel dengan URL sudah terdaftar (article_id=%s), melewati duplikasi.",
                        article_id,
                    )
                    return article_id

                cursor.execute(
                    """
                    INSERT INTO articles (
                        title, url, category, author, published_date,
                        content, crawled_at, status, error_message
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, COALESCE(%s, CURRENT_TIMESTAMP), %s, %s)
                    """,
                    (
                        title.strip(),
                        clean_url,
                        category,
                        author,
                        published_date,
                        content,
                        crawled_at,
                        status,
                        error_message,
                    ),
                )
                article_id = int(cursor.lastrowid)
                logger.info("Berhasil menyimpan artikel baru (article_id=%s).", article_id)
                return article_id
        except MySQLError as exc:
            logger.error("Gagal menyimpan artikel (%s): %s", clean_url, exc)
            raise RepositoryError(f"Gagal menyimpan artikel: {exc}") from exc

    def get_articles(
        self,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Mengambil daftar artikel dengan filter status dan paginasi opsional."""
        if limit < 0 or offset < 0:
            raise ValueError("limit dan offset harus bernilai >= 0.")
        if status is not None:
            _validate_choice(status, ARTICLE_STATUSES, "articles.status")

        try:
            with self._cursor(dictionary=True, commit=False) as (_, cursor):
                if status is not None:
                    cursor.execute(
                        """
                        SELECT article_id, title, url, category, author, published_date,
                               content, crawled_at, status, error_message, created_at, updated_at
                        FROM articles
                        WHERE status = %s
                        ORDER BY article_id DESC
                        LIMIT %s OFFSET %s
                        """,
                        (status, int(limit), int(offset)),
                    )
                else:
                    cursor.execute(
                        """
                        SELECT article_id, title, url, category, author, published_date,
                               content, crawled_at, status, error_message, created_at, updated_at
                        FROM articles
                        ORDER BY article_id DESC
                        LIMIT %s OFFSET %s
                        """,
                        (int(limit), int(offset)),
                    )
                return list(cursor.fetchall() or [])
        except MySQLError as exc:
            logger.error("Gagal mengambil daftar artikel: %s", exc)
            raise RepositoryError(f"Gagal mengambil daftar artikel: {exc}") from exc

    def get_article_by_id(self, article_id: int) -> dict[str, Any] | None:
        """Mengambil satu data artikel berdasarkan article_id."""
        try:
            with self._cursor(dictionary=True, commit=False) as (_, cursor):
                cursor.execute(
                    """
                    SELECT article_id, title, url, category, author, published_date,
                           content, crawled_at, status, error_message, created_at, updated_at
                    FROM articles
                    WHERE article_id = %s
                    LIMIT 1
                    """,
                    (int(article_id),),
                )
                return cursor.fetchone()
        except MySQLError as exc:
            logger.error("Gagal mengambil artikel article_id=%s: %s", article_id, exc)
            raise RepositoryError(f"Gagal mengambil artikel: {exc}") from exc

    def get_article_by_url(self, url: str) -> dict[str, Any] | None:
        """Mengambil satu data artikel berdasarkan URL unik."""
        try:
            with self._cursor(dictionary=True, commit=False) as (_, cursor):
                cursor.execute(
                    """
                    SELECT article_id, title, url, category, author, published_date,
                           content, crawled_at, status, error_message, created_at, updated_at
                    FROM articles
                    WHERE url = %s
                    LIMIT 1
                    """,
                    (url.strip(),),
                )
                return cursor.fetchone()
        except MySQLError as exc:
            logger.error("Gagal mengambil artikel berdasarkan URL: %s", exc)
            raise RepositoryError(f"Gagal mengambil artikel berdasarkan URL: {exc}") from exc

    def update_article_status(
        self,
        article_id: int,
        status: str,
        error_message: str | None = None,
    ) -> bool:
        """Memperbarui status dan pesan error (jika ada) pada tabel articles."""
        _validate_choice(status, ARTICLE_STATUSES, "articles.status")
        try:
            with self._cursor(dictionary=True, commit=True) as (_, cursor):
                cursor.execute(
                    """
                    UPDATE articles
                    SET status = %s, error_message = %s
                    WHERE article_id = %s
                    """,
                    (status, error_message, int(article_id)),
                )
                if cursor.rowcount > 0:
                    return True
                cursor.execute(
                    "SELECT article_id FROM articles WHERE article_id = %s LIMIT 1",
                    (int(article_id),),
                )
                return cursor.fetchone() is not None
        except MySQLError as exc:
            logger.error("Gagal memperbarui status artikel %s: %s", article_id, exc)
            raise RepositoryError(f"Gagal memperbarui status artikel: {exc}") from exc

    def update_article_extraction(
        self,
        article_id: int | None = None,
        url: str | None = None,
        title: str | None = None,
        category: str | None = None,
        author: str | None = None,
        published_date: datetime | str | None = None,
        content: str | None = None,
        status: str = "extracted",
        error_message: str | None = None,
    ) -> bool:
        """Memperbarui hasil ekstraksi konten dan metadata artikel berdasarkan ID atau URL."""
        if article_id is None and (not url or not url.strip()):
            raise ValueError("Minimal salah satu dari article_id atau url harus diisi.")
        _validate_choice(status, ARTICLE_STATUSES, "articles.status")

        where_col = "article_id = %s" if article_id is not None else "url = %s"
        where_val: Any = int(article_id) if article_id is not None else url.strip()  # type: ignore[union-attr]

        try:
            with self._cursor(dictionary=True, commit=True) as (_, cursor):
                cursor.execute(
                    f"""
                    UPDATE articles
                    SET title = COALESCE(%s, title),
                        category = %s,
                        author = %s,
                        published_date = %s,
                        content = %s,
                        status = %s,
                        error_message = %s
                    WHERE {where_col}
                    """,
                    (
                        title.strip() if title and title.strip() else None,
                        category,
                        author,
                        published_date,
                        content,
                        status,
                        error_message,
                        where_val,
                    ),
                )
                if cursor.rowcount > 0:
                    return True
                cursor.execute(
                    f"SELECT article_id FROM articles WHERE {where_col} LIMIT 1",
                    (where_val,),
                )
                return cursor.fetchone() is not None
        except MySQLError as exc:
            logger.error("Gagal memperbarui hasil ekstraksi artikel (%s): %s", where_val, exc)
            raise RepositoryError(f"Gagal memperbarui hasil ekstraksi artikel: {exc}") from exc

    def upsert_extracted_article(
        self,
        url: str,
        title: str | None = None,
        category: str | None = None,
        author: str | None = None,
        published_date: datetime | str | None = None,
        content: str | None = None,
        status: str = "extracted",
        error_message: str | None = None,
    ) -> int:
        """Menyimpan atau memperbarui artikel hasil ekstraksi tanpa menggandakan URL."""
        if not url or not url.strip():
            raise ValueError("URL artikel (url) tidak boleh kosong.")
        _validate_choice(status, ARTICLE_STATUSES, "articles.status")

        clean_url = url.strip()
        try:
            with self._cursor(dictionary=True, commit=True) as (_, cursor):
                cursor.execute(
                    "SELECT article_id FROM articles WHERE url = %s LIMIT 1",
                    (clean_url,),
                )
                existing = cursor.fetchone()
                if existing is not None:
                    article_id = int(existing["article_id"])
                    cursor.execute(
                        """
                        UPDATE articles
                        SET title = COALESCE(%s, title),
                            category = %s,
                            author = %s,
                            published_date = %s,
                            content = %s,
                            status = %s,
                            error_message = %s
                        WHERE article_id = %s
                        """,
                        (
                            title.strip() if title and title.strip() else None,
                            category,
                            author,
                            published_date,
                            content,
                            status,
                            error_message,
                            article_id,
                        ),
                    )
                    logger.info("Memperbarui artikel hasil ekstraksi (article_id=%s).", article_id)
                    return article_id

                if not title or not title.strip():
                    raise ValueError("Judul artikel (title) wajib diisi untuk artikel baru.")

                cursor.execute(
                    """
                    INSERT INTO articles (
                        title, url, category, author, published_date,
                        content, status, error_message
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        title.strip(),
                        clean_url,
                        category,
                        author,
                        published_date,
                        content,
                        status,
                        error_message,
                    ),
                )
                article_id = int(cursor.lastrowid)
                logger.info("Menyimpan artikel baru hasil ekstraksi (article_id=%s).", article_id)
                return article_id
        except MySQLError as exc:
            logger.error("Gagal menyimpan/memperbarui artikel ekstraksi (%s): %s", clean_url, exc)
            raise RepositoryError(f"Gagal menyimpan/memperbarui artikel ekstraksi: {exc}") from exc

    # ------------------------------------------------------------------
    # B. Processing run (tabel: processing_runs)
    # ------------------------------------------------------------------

    def create_processing_run(
        self,
        article_id: int,
        similarity_threshold: float = SIMILARITY_THRESHOLD,
        damping_factor: float = DAMPING_FACTOR,
        max_iterations: int = MAX_ITERATIONS,
        tolerance: float = TOLERANCE,
        summary_ratio: float = SUMMARY_RATIO,
        status: str = "pending",
        started_at: datetime | str | None = None,
    ) -> int:
        """Membuat entri eksekusi pipeline baru pada tabel processing_runs."""
        _validate_choice(status, RUN_STATUSES, "processing_runs.status")
        effective_started_at = datetime.now() if status == "running" and started_at is None else started_at

        try:
            with self._cursor(dictionary=True, commit=True) as (_, cursor):
                cursor.execute(
                    """
                    INSERT INTO processing_runs (
                        article_id, similarity_threshold, damping_factor,
                        max_iterations, tolerance, summary_ratio, status, started_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        int(article_id),
                        float(similarity_threshold),
                        float(damping_factor),
                        int(max_iterations),
                        float(tolerance),
                        float(summary_ratio),
                        status,
                        effective_started_at,
                    ),
                )
                run_id = int(cursor.lastrowid)
                logger.info("Berhasil membuat processing_run (run_id=%s).", run_id)
                return run_id
        except MySQLError as exc:
            logger.error("Gagal membuat processing_run untuk article_id=%s: %s", article_id, exc)
            raise RepositoryError(f"Gagal membuat processing_run: {exc}") from exc

    def update_processing_run(
        self,
        run_id: int,
        status: str,
        error_message: str | None = None,
        started_at: datetime | str | None = None,
        completed_at: datetime | str | None = None,
    ) -> bool:
        """Memperbarui status dan timestamp eksekusi pada tabel processing_runs."""
        _validate_choice(status, RUN_STATUSES, "processing_runs.status")
        effective_started = datetime.now() if status == "running" and started_at is None else started_at
        effective_completed = (
            datetime.now() if status in ("completed", "failed") and completed_at is None else completed_at
        )

        try:
            with self._cursor(dictionary=True, commit=True) as (_, cursor):
                cursor.execute(
                    """
                    UPDATE processing_runs
                    SET status = %s,
                        error_message = %s,
                        started_at = COALESCE(%s, started_at),
                        completed_at = COALESCE(%s, completed_at)
                    WHERE run_id = %s
                    """,
                    (
                        status,
                        error_message,
                        effective_started,
                        effective_completed,
                        int(run_id),
                    ),
                )
                if cursor.rowcount > 0:
                    return True
                cursor.execute(
                    "SELECT run_id FROM processing_runs WHERE run_id = %s LIMIT 1",
                    (int(run_id),),
                )
                return cursor.fetchone() is not None
        except MySQLError as exc:
            logger.error("Gagal memperbarui processing_run run_id=%s: %s", run_id, exc)
            raise RepositoryError(f"Gagal memperbarui processing_run: {exc}") from exc

    def get_processing_run(self, run_id: int) -> dict[str, Any] | None:
        """Mengambil detail processing_run berdasarkan run_id."""
        try:
            with self._cursor(dictionary=True, commit=False) as (_, cursor):
                cursor.execute(
                    "SELECT * FROM processing_runs WHERE run_id = %s LIMIT 1",
                    (int(run_id),),
                )
                return cursor.fetchone()
        except MySQLError as exc:
            logger.error("Gagal mengambil processing_run run_id=%s: %s", run_id, exc)
            raise RepositoryError(f"Gagal mengambil processing_run: {exc}") from exc

    # ------------------------------------------------------------------
    # C. Kalimat (tabel: article_sentences)
    # ------------------------------------------------------------------

    def insert_article_sentences(
        self,
        run_id: int,
        article_id: int,
        sentences: Iterable[dict[str, Any]],
    ) -> list[int]:
        """Menyimpan daftar kalimat artikel secara transaksional ke article_sentences."""
        sentence_items = list(sentences)
        if not sentence_items:
            return []

        prepared_rows: list[tuple[int, int, int, str, str | None, str | None]] = []
        for idx, item in enumerate(sentence_items, start=1):
            original = item.get("original_sentence")
            if not original or not str(original).strip():
                raise ValueError(f"Kalimat ke-{idx} tidak memiliki original_sentence.")
            order = int(item.get("sentence_order", idx))
            cleaned = item.get("cleaned_sentence")
            tokens_json = _serialize_json(item.get("tokens"))
            prepared_rows.append((int(run_id), int(article_id), order, original, cleaned, tokens_json))

        inserted_ids: list[int] = []
        try:
            with self._cursor(dictionary=True, commit=True) as (_, cursor):
                for row in prepared_rows:
                    cursor.execute(
                        """
                        INSERT INTO article_sentences (
                            run_id, article_id, sentence_order,
                            original_sentence, cleaned_sentence, tokens
                        )
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        row,
                    )
                    inserted_ids.append(int(cursor.lastrowid))
                return inserted_ids
        except MySQLError as exc:
            logger.error("Gagal menyimpan article_sentences (run_id=%s): %s", run_id, exc)
            raise RepositoryError(f"Gagal menyimpan article_sentences: {exc}") from exc

    def get_article_sentences(
        self,
        run_id: int | None = None,
        article_id: int | None = None,
    ) -> list[dict[str, Any]]:
        """Mengambil daftar kalimat berdasarkan run_id dan/atau article_id."""
        if run_id is None and article_id is None:
            raise ValueError("Minimal salah satu dari run_id atau article_id harus diisi.")

        conditions: list[str] = []
        params: list[Any] = []
        if run_id is not None:
            conditions.append("run_id = %s")
            params.append(int(run_id))
        if article_id is not None:
            conditions.append("article_id = %s")
            params.append(int(article_id))

        where_clause = " AND ".join(conditions)
        try:
            with self._cursor(dictionary=True, commit=False) as (_, cursor):
                cursor.execute(
                    f"""
                    SELECT sentence_id, run_id, article_id, sentence_order,
                           original_sentence, cleaned_sentence, tokens, created_at
                    FROM article_sentences
                    WHERE {where_clause}
                    ORDER BY run_id ASC, sentence_order ASC
                    """,
                    tuple(params),
                )
                rows = list(cursor.fetchall() or [])
                for row in rows:
                    if row.get("tokens") is not None:
                        row["tokens"] = _deserialize_json(row["tokens"])
                return rows
        except MySQLError as exc:
            logger.error("Gagal mengambil article_sentences: %s", exc)
            raise RepositoryError(f"Gagal mengambil article_sentences: {exc}") from exc

    # ------------------------------------------------------------------
    # D. TF-IDF (tabel: sentence_vectors)
    # ------------------------------------------------------------------

    def insert_sentence_vectors(
        self,
        run_id: int,
        vectors: Iterable[dict[str, Any]],
    ) -> list[int]:
        """Menyimpan representasi vektor TF-IDF kalimat ke tabel sentence_vectors."""
        vector_items = list(vectors)
        if not vector_items:
            return []

        prepared_rows = [
            (
                int(run_id),
                int(item["sentence_id"]),
                _serialize_json(item["vocabulary"]),
                _serialize_json(item["tfidf_values"]),
                float(item.get("vector_norm", 0.0)),
            )
            for item in vector_items
        ]

        inserted_ids: list[int] = []
        try:
            with self._cursor(dictionary=True, commit=True) as (_, cursor):
                for row in prepared_rows:
                    cursor.execute(
                        """
                        INSERT INTO sentence_vectors (
                            run_id, sentence_id, vocabulary, tfidf_values, vector_norm
                        )
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        row,
                    )
                    inserted_ids.append(int(cursor.lastrowid))
                return inserted_ids
        except MySQLError as exc:
            logger.error("Gagal menyimpan sentence_vectors (run_id=%s): %s", run_id, exc)
            raise RepositoryError(f"Gagal menyimpan sentence_vectors: {exc}") from exc

    # ------------------------------------------------------------------
    # E. Cosine similarity (tabel: similarity_scores)
    # ------------------------------------------------------------------

    def insert_similarity_scores(
        self,
        run_id: int,
        scores: Iterable[dict[str, Any]],
    ) -> list[int]:
        """Menyimpan skor cosine similarity pasangan kalimat unik ke similarity_scores."""
        score_items = list(scores)
        if not score_items:
            return []

        prepared_rows: list[tuple[int, int, int, float, bool]] = []
        for item in score_items:
            sent_a = int(item["sentence_a_id"])
            sent_b = int(item["sentence_b_id"])
            if sent_a == sent_b:
                raise ValueError("sentence_a_id dan sentence_b_id tidak boleh sama.")
            if sent_a > sent_b:
                sent_a, sent_b = sent_b, sent_a

            similarity = float(item["cosine_similarity"])
            if similarity < -1.0 or similarity > 1.0:
                raise ValueError(
                    f"Nilai cosine_similarity harus di antara -1 dan 1, ditemukan: {similarity}"
                )
            is_retained = bool(item.get("is_retained", False))
            prepared_rows.append((int(run_id), sent_a, sent_b, similarity, is_retained))

        inserted_ids: list[int] = []
        try:
            with self._cursor(dictionary=True, commit=True) as (_, cursor):
                for row in prepared_rows:
                    cursor.execute(
                        """
                        INSERT INTO similarity_scores (
                            run_id, sentence_a_id, sentence_b_id,
                            cosine_similarity, is_retained
                        )
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        row,
                    )
                    inserted_ids.append(int(cursor.lastrowid))
                return inserted_ids
        except MySQLError as exc:
            logger.error("Gagal menyimpan similarity_scores (run_id=%s): %s", run_id, exc)
            raise RepositoryError(f"Gagal menyimpan similarity_scores: {exc}") from exc

    # ------------------------------------------------------------------
    # F. Graph (tabel: graph_nodes & graph_edges)
    # ------------------------------------------------------------------

    def insert_graph_nodes(
        self,
        run_id: int,
        sentence_ids: Iterable[int | dict[str, Any]],
    ) -> dict[int, int]:
        """Menyimpan node graph per kalimat dan mengembalikan mapping {sentence_id: node_id}."""
        normalized_ids = list(
            dict.fromkeys(
                int(item["sentence_id"] if isinstance(item, dict) else item)
                for item in sentence_ids
            )
        )
        if not normalized_ids:
            return {}

        node_map: dict[int, int] = {}
        try:
            with self._cursor(dictionary=True, commit=True) as (_, cursor):
                for sentence_id in normalized_ids:
                    cursor.execute(
                        """
                        INSERT INTO graph_nodes (run_id, sentence_id)
                        VALUES (%s, %s)
                        """,
                        (int(run_id), sentence_id),
                    )
                    node_map[sentence_id] = int(cursor.lastrowid)
                return node_map
        except MySQLError as exc:
            logger.error("Gagal menyimpan graph_nodes (run_id=%s): %s", run_id, exc)
            raise RepositoryError(f"Gagal menyimpan graph_nodes: {exc}") from exc

    def insert_graph_edges(
        self,
        run_id: int,
        edges: Iterable[dict[str, Any]],
    ) -> list[int]:
        """Menyimpan edge graph yang lolos threshold ke tabel graph_edges."""
        edge_items = list(edges)
        if not edge_items:
            return []

        prepared_rows: list[tuple[int, int, int, float]] = []
        for item in edge_items:
            src = int(item["source_node_id"])
            tgt = int(item["target_node_id"])
            if src == tgt:
                raise ValueError("source_node_id dan target_node_id tidak boleh sama.")
            if src > tgt:
                src, tgt = tgt, src

            weight = float(item["weight"])
            if weight < 0.0 or weight > 1.0:
                raise ValueError(f"Bobot edge harus berada pada rentang [0, 1], ditemukan: {weight}")
            prepared_rows.append((int(run_id), src, tgt, weight))

        inserted_ids: list[int] = []
        try:
            with self._cursor(dictionary=True, commit=True) as (_, cursor):
                for row in prepared_rows:
                    cursor.execute(
                        """
                        INSERT INTO graph_edges (
                            run_id, source_node_id, target_node_id, weight
                        )
                        VALUES (%s, %s, %s, %s)
                        """,
                        row,
                    )
                    inserted_ids.append(int(cursor.lastrowid))
                return inserted_ids
        except MySQLError as exc:
            logger.error("Gagal menyimpan graph_edges (run_id=%s): %s", run_id, exc)
            raise RepositoryError(f"Gagal menyimpan graph_edges: {exc}") from exc

    # ------------------------------------------------------------------
    # G. PageRank (tabel: pagerank_scores)
    # ------------------------------------------------------------------

    def insert_pagerank_scores(
        self,
        run_id: int,
        scores: Iterable[dict[str, Any]],
    ) -> list[int]:
        """Menyimpan skor dan peringkat PageRank tiap node ke tabel pagerank_scores."""
        score_items = list(scores)
        if not score_items:
            return []

        inserted_ids: list[int] = []
        try:
            with self._cursor(dictionary=True, commit=True) as (_, cursor):
                for item in score_items:
                    node_id = int(item["node_id"])
                    sentence_id = int(item["sentence_id"])
                    pagerank_score = float(item["pagerank_score"])
                    rank_position = int(item["rank_position"])

                    cursor.execute(
                        """
                        INSERT INTO pagerank_scores (
                            run_id, node_id, sentence_id, pagerank_score, rank_position
                        )
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (
                            int(run_id),
                            node_id,
                            sentence_id,
                            pagerank_score,
                            rank_position,
                        ),
                    )
                    inserted_ids.append(int(cursor.lastrowid))
                return inserted_ids
        except MySQLError as exc:
            logger.error("Gagal menyimpan pagerank_scores (run_id=%s): %s", run_id, exc)
            raise RepositoryError(f"Gagal menyimpan pagerank_scores: {exc}") from exc

    # ------------------------------------------------------------------
    # H. Ringkasan (tabel: summaries)
    # ------------------------------------------------------------------

    def insert_summary(
        self,
        run_id: int,
        article_id: int,
        summary_text: str,
        selected_sentence_ids: list[int],
        original_sentence_count: int = 0,
        summary_sentence_count: int | None = None,
        compression_ratio: float | None = None,
    ) -> int:
        """Menyimpan hasil ringkasan ekstraktif ke tabel summaries."""
        if not summary_text or not summary_text.strip():
            raise ValueError("summary_text tidak boleh kosong.")

        effective_summary_count = (
            len(selected_sentence_ids) if summary_sentence_count is None else int(summary_sentence_count)
        )
        selected_ids_json = _serialize_json([int(sid) for sid in selected_sentence_ids])

        try:
            with self._cursor(dictionary=True, commit=True) as (_, cursor):
                cursor.execute(
                    """
                    INSERT INTO summaries (
                        run_id, article_id, summary_text, selected_sentence_ids,
                        original_sentence_count, summary_sentence_count, compression_ratio
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        int(run_id),
                        int(article_id),
                        summary_text,
                        selected_ids_json,
                        int(original_sentence_count),
                        effective_summary_count,
                        compression_ratio,
                    ),
                )
                summary_id = int(cursor.lastrowid)
                logger.info("Berhasil menyimpan ringkasan (summary_id=%s).", summary_id)
                return summary_id
        except MySQLError as exc:
            logger.error("Gagal menyimpan ringkasan (run_id=%s): %s", run_id, exc)
            raise RepositoryError(f"Gagal menyimpan ringkasan: {exc}") from exc

    def get_summary_by_article(
        self,
        article_id: int,
        run_id: int | None = None,
    ) -> dict[str, Any] | None:
        """Mengambil ringkasan berdasarkan article_id (dan opsional run_id)."""
        try:
            with self._cursor(dictionary=True, commit=False) as (_, cursor):
                if run_id is not None:
                    cursor.execute(
                        """
                        SELECT summary_id, run_id, article_id, summary_text,
                               selected_sentence_ids, original_sentence_count,
                               summary_sentence_count, compression_ratio, created_at
                        FROM summaries
                        WHERE article_id = %s AND run_id = %s
                        LIMIT 1
                        """,
                        (int(article_id), int(run_id)),
                    )
                else:
                    cursor.execute(
                        """
                        SELECT summary_id, run_id, article_id, summary_text,
                               selected_sentence_ids, original_sentence_count,
                               summary_sentence_count, compression_ratio, created_at
                        FROM summaries
                        WHERE article_id = %s
                        ORDER BY created_at DESC, summary_id DESC
                        LIMIT 1
                        """,
                        (int(article_id),),
                    )
                row = cursor.fetchone()
                if row is not None and row.get("selected_sentence_ids") is not None:
                    row["selected_sentence_ids"] = _deserialize_json(row["selected_sentence_ids"])
                return row
        except MySQLError as exc:
            logger.error("Gagal mengambil ringkasan untuk article_id=%s: %s", article_id, exc)
            raise RepositoryError(f"Gagal mengambil ringkasan: {exc}") from exc


# Instance default dan fungsi tingkat modul agar mudah diimpor langsung
_default_repository = TextRankRepository()


def _bind(method_name: str) -> Callable[..., Any]:
    return getattr(_default_repository, method_name)


insert_article = _bind("insert_article")
get_articles = _bind("get_articles")
get_article_by_id = _bind("get_article_by_id")
get_article_by_url = _bind("get_article_by_url")
update_article_status = _bind("update_article_status")
update_article_extraction = _bind("update_article_extraction")
upsert_extracted_article = _bind("upsert_extracted_article")
create_processing_run = _bind("create_processing_run")
update_processing_run = _bind("update_processing_run")
get_processing_run = _bind("get_processing_run")
insert_article_sentences = _bind("insert_article_sentences")
get_article_sentences = _bind("get_article_sentences")
insert_sentence_vectors = _bind("insert_sentence_vectors")
insert_similarity_scores = _bind("insert_similarity_scores")
insert_graph_nodes = _bind("insert_graph_nodes")
insert_graph_edges = _bind("insert_graph_edges")
insert_pagerank_scores = _bind("insert_pagerank_scores")
insert_summary = _bind("insert_summary")
get_summary_by_article = _bind("get_summary_by_article")
