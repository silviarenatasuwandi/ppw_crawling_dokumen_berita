"""Pengujian koneksi database MySQL dan operasi CRUD repository (textrank_db)."""

from contextlib import contextmanager
from unittest.mock import MagicMock, patch
import uuid

import pytest

from database.connection import DatabaseConnectionError, get_connection, verify_connection
from database.repository import RepositoryError, TextRankRepository


def _build_mock_cursor_context(mock_cursor):
    mock_conn = MagicMock()

    @contextmanager
    def _ctx(dictionary=True, commit=False, config_override=None):
        yield mock_conn, mock_cursor

    return mock_conn, _ctx


def test_get_connection_uses_config_override_and_checks_is_connected():
    mock_conn = MagicMock()
    mock_conn.is_connected.return_value = True

    with patch("database.connection.mysql.connector.connect", return_value=mock_conn) as mock_connect:
        conn = get_connection({"database": "textrank_db", "user": "tester"})

    assert conn is mock_conn
    called_kwargs = mock_connect.call_args.kwargs
    assert called_kwargs["database"] == "textrank_db"
    assert called_kwargs["user"] == "tester"


def test_get_connection_raises_database_connection_error_on_mysql_error():
    from mysql.connector import Error as MySQLError

    with patch("database.connection.mysql.connector.connect", side_effect=MySQLError("Access denied")):
        with pytest.raises(DatabaseConnectionError, match="Access denied"):
            get_connection()


def test_insert_article_prevents_duplicate_url():
    mock_cursor = MagicMock()
    mock_cursor.fetchone.return_value = {"article_id": 42}
    _, mock_ctx = _build_mock_cursor_context(mock_cursor)

    repo = TextRankRepository()
    with patch("database.repository.get_cursor", side_effect=mock_ctx):
        article_id = repo.insert_article(
            title="Artikel Uji",
            url="https://kesehatan.liputan6.com/read/12345/uji",
        )

    assert article_id == 42
    assert mock_cursor.execute.call_count == 1
    sql = mock_cursor.execute.call_args.args[0]
    assert "SELECT article_id FROM articles WHERE url = %s" in sql


def test_insert_article_validates_status_and_non_empty_fields():
    repo = TextRankRepository()
    with pytest.raises(ValueError, match="title"):
        repo.insert_article(title="   ", url="https://kesehatan.liputan6.com/read/1")
    with pytest.raises(ValueError, match="url"):
        repo.insert_article(title="Judul", url="   ")
    with pytest.raises(ValueError, match="articles.status"):
        repo.insert_article(title="Judul", url="https://kesehatan.liputan6.com/read/1", status="invalid")


def test_insert_similarity_scores_normalizes_pair_order_and_validates_range():
    mock_cursor = MagicMock()
    mock_cursor.lastrowid = 10
    _, mock_ctx = _build_mock_cursor_context(mock_cursor)

    repo = TextRankRepository()
    with patch("database.repository.get_cursor", side_effect=mock_ctx):
        ids = repo.insert_similarity_scores(
            run_id=1,
            scores=[{"sentence_a_id": 8, "sentence_b_id": 3, "cosine_similarity": 0.45, "is_retained": True}],
        )

    assert ids == [10]
    params = mock_cursor.execute.call_args.args[1]
    assert params == (1, 3, 8, 0.45, True)

    with pytest.raises(ValueError, match="tidak boleh sama"):
        repo.insert_similarity_scores(
            run_id=1,
            scores=[{"sentence_a_id": 5, "sentence_b_id": 5, "cosine_similarity": 1.0}],
        )

    with pytest.raises(ValueError, match="cosine_similarity"):
        repo.insert_similarity_scores(
            run_id=1,
            scores=[{"sentence_a_id": 1, "sentence_b_id": 2, "cosine_similarity": 1.5}],
        )


def test_insert_graph_edges_normalizes_node_order_and_validates_weight():
    mock_cursor = MagicMock()
    mock_cursor.lastrowid = 77
    _, mock_ctx = _build_mock_cursor_context(mock_cursor)

    repo = TextRankRepository()
    with patch("database.repository.get_cursor", side_effect=mock_ctx):
        ids = repo.insert_graph_edges(
            run_id=2,
            edges=[{"source_node_id": 12, "target_node_id": 4, "weight": 0.35}],
        )

    assert ids == [77]
    params = mock_cursor.execute.call_args.args[1]
    assert params == (2, 4, 12, 0.35)

    with pytest.raises(ValueError, match="Bobot edge"):
        repo.insert_graph_edges(
            run_id=2,
            edges=[{"source_node_id": 1, "target_node_id": 2, "weight": -0.1}],
        )


def test_get_article_sentences_deserializes_tokens_json():
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [
        {
            "sentence_id": 1,
            "run_id": 3,
            "article_id": 5,
            "sentence_order": 1,
            "original_sentence": "Kesehatan itu penting.",
            "cleaned_sentence": "kesehatan penting",
            "tokens": '["kesehatan", "penting"]',
            "created_at": None,
        }
    ]
    _, mock_ctx = _build_mock_cursor_context(mock_cursor)

    repo = TextRankRepository()
    with patch("database.repository.get_cursor", side_effect=mock_ctx):
        rows = repo.get_article_sentences(run_id=3)

    assert len(rows) == 1
    assert rows[0]["tokens"] == ["kesehatan", "penting"]


def test_upsert_extracted_article_updates_existing_or_inserts_new():
    mock_cursor = MagicMock()
    mock_cursor.fetchone.return_value = {"article_id": 21}
    _, mock_ctx = _build_mock_cursor_context(mock_cursor)

    repo = TextRankRepository()
    with patch("database.repository.get_cursor", side_effect=mock_ctx):
        article_id = repo.upsert_extracted_article(
            url="https://kesehatan.liputan6.com/info-sehat/read/123/judul",
            title="Judul Terbaru",
            category="kesehatan/info-sehat",
            author="Penulis Uji",
            content="Isi artikel bersih.",
            status="extracted",
        )

    assert article_id == 21
    assert mock_cursor.execute.call_count == 2
    assert "UPDATE articles" in mock_cursor.execute.call_args_list[1].args[0]

    # Jika artikel belum ada -> INSERT baru
    mock_cursor.reset_mock()
    mock_cursor.fetchone.return_value = None
    mock_cursor.lastrowid = 99
    with patch("database.repository.get_cursor", side_effect=mock_ctx):
        new_id = repo.upsert_extracted_article(
            url="https://kesehatan.liputan6.com/info-sehat/read/456/baru",
            title="Artikel Baru",
            content="Isi baru.",
            status="extracted",
        )

    assert new_id == 99
    assert "INSERT INTO articles" in mock_cursor.execute.call_args_list[1].args[0]


def test_get_cursor_commits_on_success_and_rolls_back_on_error():
    mock_conn = MagicMock()
    mock_conn.is_connected.return_value = True
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value = mock_cursor

    from database.connection import get_cursor

    with patch("database.connection.get_connection", return_value=mock_conn):
        with get_cursor(commit=True) as (conn, cur):
            assert conn is mock_conn
            assert cur is mock_cursor
        mock_conn.commit.assert_called_once()
        mock_conn.rollback.assert_not_called()
        mock_cursor.close.assert_called_once()
        mock_conn.close.assert_called_once()

    mock_conn.reset_mock()
    mock_cursor.reset_mock()

    with patch("database.connection.get_connection", return_value=mock_conn):
        with pytest.raises(RuntimeError, match="boom"):
            with get_cursor(commit=True):
                raise RuntimeError("boom")
        mock_conn.commit.assert_not_called()
        mock_conn.rollback.assert_called_once()
        mock_cursor.close.assert_called_once()
        mock_conn.close.assert_called_once()


def test_live_mysql_connection_and_crud_smoke():
    """Menguji koneksi live ke textrank_db jika MySQL lokal tersedia dengan DB_CONFIG."""
    try:
        info = verify_connection()
    except DatabaseConnectionError as exc:
        pytest.skip(f"Koneksi MySQL live tidak tersedia dengan DB_CONFIG saat ini: {exc}")

    assert info["connected"] is True
    assert info["active_database"] == "textrank_db"

    expected_tables = {
        "articles",
        "processing_runs",
        "article_sentences",
        "sentence_vectors",
        "similarity_scores",
        "graph_nodes",
        "graph_edges",
        "pagerank_scores",
        "summaries",
    }
    assert expected_tables.issubset(set(info["tables"]))

    repo = TextRankRepository()
    probe_url = f"https://probe.local/textrank-test-{uuid.uuid4().hex}"
    article_id = None
    try:
        article_id = repo.insert_article(
            title="Probe Pengujian Repository",
            url=probe_url,
            category="Kesehatan",
            status="discovered",
        )
        dup_id = repo.insert_article(title="Probe Duplikat", url=probe_url)
        assert dup_id == article_id

        fetched = repo.get_article_by_id(article_id)
        assert fetched is not None
        assert fetched["url"] == probe_url

        assert repo.update_article_status(article_id, "extracted") is True
        run_id = repo.create_processing_run(article_id=article_id, status="running")
        sent_ids = repo.insert_article_sentences(
            run_id=run_id,
            article_id=article_id,
            sentences=[
                {"sentence_order": 1, "original_sentence": "Kalimat satu.", "cleaned_sentence": "kalimat satu", "tokens": ["kalimat", "satu"]},
                {"sentence_order": 2, "original_sentence": "Kalimat dua.", "cleaned_sentence": "kalimat dua", "tokens": ["kalimat", "dua"]},
            ],
        )
        assert len(sent_ids) == 2
        assert len(repo.get_article_sentences(run_id=run_id)) == 2

        repo.insert_sentence_vectors(
            run_id=run_id,
            vectors=[
                {"sentence_id": sent_ids[0], "vocabulary": ["kalimat", "satu"], "tfidf_values": [0.5, 0.8], "vector_norm": 0.9434},
                {"sentence_id": sent_ids[1], "vocabulary": ["kalimat", "dua"], "tfidf_values": [0.5, 0.8], "vector_norm": 0.9434},
            ],
        )
        repo.insert_similarity_scores(
            run_id=run_id,
            scores=[{"sentence_a_id": sent_ids[0], "sentence_b_id": sent_ids[1], "cosine_similarity": 0.25, "is_retained": True}],
        )
        node_map = repo.insert_graph_nodes(run_id=run_id, sentence_ids=sent_ids)
        repo.insert_graph_edges(
            run_id=run_id,
            edges=[{"source_node_id": node_map[sent_ids[0]], "target_node_id": node_map[sent_ids[1]], "weight": 0.25}],
        )
        repo.insert_pagerank_scores(
            run_id=run_id,
            scores=[
                {"node_id": node_map[sent_ids[0]], "sentence_id": sent_ids[0], "pagerank_score": 0.5, "rank_position": 1},
                {"node_id": node_map[sent_ids[1]], "sentence_id": sent_ids[1], "pagerank_score": 0.5, "rank_position": 2},
            ],
        )
        repo.insert_summary(
            run_id=run_id,
            article_id=article_id,
            summary_text="Kalimat satu.",
            selected_sentence_ids=[sent_ids[0]],
            original_sentence_count=2,
            summary_sentence_count=1,
            compression_ratio=0.5,
        )
        summary = repo.get_summary_by_article(article_id=article_id, run_id=run_id)
        assert summary is not None
        assert summary["selected_sentence_ids"] == [sent_ids[0]]
        assert repo.update_processing_run(run_id, "completed") is True
    finally:
        if article_id is not None:
            conn = get_connection()
            cur = conn.cursor()
            try:
                cur.execute("DELETE FROM articles WHERE article_id = %s", (article_id,))
                conn.commit()
            finally:
                cur.close()
                conn.close()
