"""
db.py - Lakebase connection with OAuth token rotation.

This module handles connecting to Lakebase Postgres using the Databricks SDK.
Every new connection gets a fresh OAuth token (60-minute lifetime), so the app
never uses expired credentials.
"""

import os
from databricks.sdk import WorkspaceClient
import psycopg
from psycopg_pool import ConnectionPool


# ---------------------------------------------------------------------------
# OAuth connection class
# ---------------------------------------------------------------------------

class OAuthConnection(psycopg.Connection):
    """
    Custom psycopg connection that injects a fresh Databricks OAuth token
    each time the pool opens a new connection.
    """

    # Module-level workspace client (created once, reused)
    _workspace_client = None

    @classmethod
    def _get_client(cls):
        if cls._workspace_client is None:
            cls._workspace_client = WorkspaceClient()
        return cls._workspace_client

    @classmethod
    def connect(cls, conninfo="", **kwargs):
        endpoint_name = os.environ["ENDPOINT_NAME"]
        credential = cls._get_client().postgres.generate_database_credential(
            endpoint=endpoint_name
        )
        kwargs["password"] = credential.token
        return super().connect(conninfo, **kwargs)


# ---------------------------------------------------------------------------
# Connection pool (singleton)
# ---------------------------------------------------------------------------

_pool = None


def get_pool() -> ConnectionPool:
    """Return or create the connection pool."""
    global _pool
    if _pool is None:
        user = os.environ["PGUSER"]
        host = os.environ["PGHOST"]
        port = os.environ.get("PGPORT", "5432")
        database = os.environ["PGDATABASE"]
        sslmode = os.environ.get("PGSSLMODE", "require")

        conninfo = (
            f"dbname={database} user={user} host={host} "
            f"port={port} sslmode={sslmode}"
        )
        _pool = ConnectionPool(
            conninfo=conninfo,
            connection_class=OAuthConnection,
            min_size=1,
            max_size=10,
            open=True,
        )
    return _pool
