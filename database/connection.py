"""Modul pengelolaan koneksi database MySQL untuk proyek TextRank Summarization.

Modul ini menyediakan konfigurasi koneksi terpusat, fungsi get_connection(),
context manager untuk koneksi dan cursor, serta penanganan kesalahan koneksi.
"""

from contextlib import contextmanager
import logging
from typing import Any, Iterator

import mysql.connector
from mysql.connector import Error as MySQLError
from mysql.connector.connection import MySQLConnection

from config import DB_CONFIG

logger = logging.getLogger(__name__)


class DatabaseConnectionError(RuntimeError):
    """Kesalahan yang muncul ketika koneksi ke database MySQL gagal."""


def get_connection(config_override: dict[str, Any] | None = None) -> MySQLConnection:
    """Membuat dan mengembalikan koneksi baru ke database MySQL.

    Args:
        config_override: Kamus opsional untuk menimpa sebagian konfigurasi DB_CONFIG.

    Returns:
        Objek koneksi MySQLConnection yang siap digunakan.

    Raises:
        DatabaseConnectionError: Jika koneksi ke server atau database MySQL gagal.
    """
    db_params = {**DB_CONFIG, **(config_override or {})}
    try:
        connection = mysql.connector.connect(**db_params)
        if not connection.is_connected():
            raise DatabaseConnectionError("Koneksi MySQL terbentuk tetapi status tidak aktif.")
        logger.debug(
            "Berhasil terhubung ke MySQL (%s:%s/%s).",
            db_params.get("host"),
            db_params.get("port"),
            db_params.get("database"),
        )
        return connection
    except MySQLError as exc:
        logger.error(
            "Gagal terhubung ke MySQL (%s:%s/%s): %s",
            db_params.get("host"),
            db_params.get("port"),
            db_params.get("database"),
            exc,
        )
        raise DatabaseConnectionError(f"Gagal terhubung ke database MySQL: {exc}") from exc


def close_connection(connection: MySQLConnection | None, cursor: Any | None = None) -> None:
    """Menutup cursor dan koneksi database secara aman."""
    if cursor is not None:
        try:
            cursor.close()
        except MySQLError as exc:
            logger.warning("Gagal menutup cursor database: %s", exc)
    if connection is not None:
        try:
            if connection.is_connected():
                connection.close()
        except MySQLError as exc:
            logger.warning("Gagal menutup koneksi database: %s", exc)


@contextmanager
def get_cursor(
    dictionary: bool = True,
    commit: bool = False,
    config_override: dict[str, Any] | None = None,
) -> Iterator[tuple[MySQLConnection, Any]]:
    """Context manager untuk mengelola siklus transaksi, cursor, dan koneksi.

    Secara otomatis melakukan commit jika commit=True dan blok selesai tanpa error,
    melakukan rollback saat terjadi exception, lalu menutup cursor dan koneksi.
    """
    connection: MySQLConnection | None = None
    cursor = None
    try:
        connection = get_connection(config_override=config_override)
        cursor = connection.cursor(dictionary=dictionary)
        yield connection, cursor
        if commit:
            connection.commit()
    except Exception:
        if connection is not None:
            try:
                if connection.is_connected():
                    connection.rollback()
            except MySQLError as rb_exc:
                logger.warning("Gagal melakukan rollback transaksi: %s", rb_exc)
        raise
    finally:
        close_connection(connection, cursor)


def verify_connection(config_override: dict[str, Any] | None = None) -> dict[str, Any]:
    """Memeriksa konektivitas ke MySQL, database aktif, dan daftar tabel yang tersedia."""
    with get_cursor(dictionary=True, commit=False, config_override=config_override) as (_, cursor):
        cursor.execute("SELECT VERSION() AS mysql_version, DATABASE() AS active_database")
        info = cursor.fetchone() or {}
        cursor.execute("SHOW TABLES")
        raw_tables = cursor.fetchall() or []
        tables = [next(iter(row.values())) for row in raw_tables]
        return {
            "connected": True,
            "mysql_version": info.get("mysql_version"),
            "active_database": info.get("active_database"),
            "tables": tables,
        }
