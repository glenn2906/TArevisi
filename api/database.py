"""
api/database.py
Koneksi MySQL menggunakan mysql-connector-python (connection pool).
"""
import os
import mysql.connector
from mysql.connector import pooling
import logging

logger = logging.getLogger(__name__)

_pool = None


def get_pool():
    """Inisialisasi dan return connection pool MySQL (singleton)."""
    global _pool
    if _pool is None:
        # TiDB Cloud Serverless memerlukan SSL=True
        use_ssl = os.getenv("DB_SSL", "false").lower() in ("true", "1", "yes")

        pool_kwargs = dict(
            pool_name="smartwater_pool",
            pool_size=5,
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", 3306)),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "smartwater_ews"),
            autocommit=True,
            charset="utf8mb4",
            use_pure=True,
        )

        if use_ssl:
            pool_kwargs["ssl_disabled"] = False

        _pool = pooling.MySQLConnectionPool(**pool_kwargs)
        logger.info(
            "MySQL pool dibuat → %s:%s/%s (SSL=%s)",
            os.getenv("DB_HOST", "localhost"),
            os.getenv("DB_PORT", 3306),
            os.getenv("DB_NAME", "smartwater_ews"),
            use_ssl,
        )
    return _pool


def get_conn():
    """Ambil koneksi dari pool. Gunakan sebagai context manager."""
    return get_pool().get_connection()


def execute(query: str, params: tuple = (), fetch: bool = False):
    """
    Helper eksekusi query.
    - fetch=False → INSERT/UPDATE/DELETE, return lastrowid
    - fetch=True  → SELECT, return list of dict
    """
    conn = get_conn()
    cursor = None
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, params)
        if fetch:
            return cursor.fetchall()
        return cursor.lastrowid
    finally:
        if cursor is not None:
            cursor.close()
        conn.close()


def execute_many(query: str, params_list: list):
    """Bulk insert."""
    conn = get_conn()
    cursor = None
    try:
        cursor = conn.cursor()
        cursor.executemany(query, params_list)
        conn.commit()
    finally:
        if cursor is not None:
            cursor.close()
        conn.close()
