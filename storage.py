"""Connection to the local PostgreSQL database with pgvector. The table itself is described in health.py."""
from __future__ import annotations

import os
from contextlib import contextmanager

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row


class VectorStore:
    def __init__(self, dsn=None):
        self.dsn = dsn

    def _connect_args(self):
        if self.dsn:
            return {"conninfo": self.dsn}
        return {
            "host": os.getenv("MAINTIDOC_DB_HOST", "127.0.0.1"),
            "port": os.getenv("MAINTIDOC_DB_PORT", "55432"),
            "dbname": os.getenv("MAINTIDOC_DB_NAME", "maintidoc"),
            "user": os.getenv("MAINTIDOC_DB_USER", "maintidoc"),
            "password": os.environ["MAINTIDOC_DB_PASSWORD"],
        }

    @contextmanager
    def connection(self):
        with psycopg.connect(**self._connect_args(), connect_timeout=5, row_factory=dict_row) as conn:
            conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            register_vector(conn)
            yield conn
