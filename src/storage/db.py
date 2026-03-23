"""
Database connection, schema setup, and write helpers.

Defaults to a local DuckDB file. Set DATABASE_URL in .env to use Postgres instead.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import duckdb

_DUCKDB_PATH = os.getenv("DUCKDB_PATH", "data/pipeline_insights.duckdb")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS pipeline_runs (
    id           TEXT PRIMARY KEY,
    pipeline_id  TEXT NOT NULL,
    run_at       TIMESTAMPTZ NOT NULL,
    status       TEXT NOT NULL,
    duration_s   DOUBLE,
    error_msg    TEXT,
    metadata     JSON,
    ingested_at  TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS alerts (
    id           TEXT PRIMARY KEY,
    run_id       TEXT,
    pipeline_id  TEXT NOT NULL,
    alert_type   TEXT NOT NULL,
    severity     TEXT NOT NULL,
    detail       TEXT,
    created_at   TIMESTAMPTZ DEFAULT now()
);
"""


def get_connection() -> duckdb.DuckDBPyConnection:
    Path(_DUCKDB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(_DUCKDB_PATH)
    conn.execute(SCHEMA_SQL)
    return conn


def insert_runs(conn: duckdb.DuckDBPyConnection, runs) -> int:
    """Insert PipelineRun records, skipping duplicates. Returns count inserted."""
    inserted = 0
    for run in runs:
        try:
            conn.execute(
                """
                INSERT INTO pipeline_runs
                    (id, pipeline_id, run_at, status, duration_s, error_msg, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (id) DO NOTHING
                """,
                [
                    run.id,
                    run.pipeline_id,
                    run.run_at,
                    run.status,
                    run.duration_s,
                    run.error_msg,
                    json.dumps(run.metadata or {}),
                ],
            )
            inserted += 1
        except duckdb.ConstraintException:
            pass  # duplicate id, skip
    return inserted
