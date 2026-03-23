from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

from src.ingestion.parsers import parse_json_file
from src.storage.db import get_connection

DB_PATH = Path("data/pipeline_insights.duckdb")
SAMPLE_PATH = Path("data/samples/runs_sample.json")

st.set_page_config(
    page_title="AI Pipeline Operational Insights",
    page_icon="📡",
    layout="wide",
)


def bootstrap_sample_data() -> None:
    """Create local DuckDB data from the sample file if the DB is missing."""
    if DB_PATH.exists():
        return
    if not SAMPLE_PATH.exists():
        return

    runs = list(parse_json_file(SAMPLE_PATH))
    conn = get_connection()
    for run in runs:
        conn.execute(
            """
            INSERT OR REPLACE INTO pipeline_runs
                (id, pipeline_id, run_at, status, duration_s, error_msg, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                run.id,
                run.pipeline_id,
                run.run_at,
                run.status,
                run.duration_s,
                run.error_msg,
                json.dumps(run.metadata),
            ],
        )


@st.cache_data
def load_runs() -> pd.DataFrame:
    conn = duckdb.connect(str(DB_PATH), read_only=True)
    return conn.execute(
        """
        SELECT pipeline_id, run_at, status, duration_s, error_msg
        FROM pipeline_runs
        ORDER BY run_at DESC
        """
    ).fetchdf()


@st.cache_data
def load_summary() -> pd.DataFrame:
    conn = duckdb.connect(str(DB_PATH), read_only=True)
    return conn.execute(
        """
        SELECT
            pipeline_id,
            COUNT(*) AS total_runs,
            COUNT(*) FILTER (WHERE status = 'failure') AS failures,
            ROUND(AVG(duration_s), 1) AS avg_duration_s,
            ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'failure') / COUNT(*), 1) AS failure_rate_pct
        FROM pipeline_runs
        GROUP BY pipeline_id
        ORDER BY pipeline_id
        """
    ).fetchdf()


bootstrap_sample_data()

st.title("AI Pipeline Operational Insights")
st.caption(
    "Local-first observability demo for AI/ML pipelines: run health, failure patterns, and simple anomaly signals."
)

try:
    runs = load_runs()
    summary = load_summary()
except Exception as exc:
    st.error("Unable to load local pipeline data.")
    st.code("python -m src.cli ingest --source data/samples/runs_sample.json")
    st.exception(exc)
    st.stop()

with st.sidebar:
    st.subheader("About this demo")
    st.write(
        "This dashboard is backed by a local DuckDB file and sample run logs. It is meant to show a lightweight observability layer for AI/data workflows."
    )
    st.markdown("**Data source:** `data/samples/runs_sample.json`")
    st.markdown("**Storage:** DuckDB")
    st.markdown("**Focus:** failures, runtime spikes, and recent run history")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Pipelines", summary["pipeline_id"].nunique())
col2.metric("Total Runs", int(summary["total_runs"].sum()))
col3.metric("Failures", int(summary["failures"].sum()))
col4.metric("Worst Failure Rate", f"{summary['failure_rate_pct'].max():.1f}%")

left, right = st.columns([1.1, 1])

with left:
    st.subheader("Pipeline summary")
    st.dataframe(summary, use_container_width=True, hide_index=True)

with right:
    st.subheader("Quick read")
    worst = summary.sort_values("failure_rate_pct", ascending=False).iloc[0]
    longest = summary.sort_values("avg_duration_s", ascending=False).iloc[0]
    st.info(
        f"**Most failure-prone:** {worst['pipeline_id']} ({worst['failure_rate_pct']:.1f}% failure rate)"
    )
    st.info(
        f"**Longest average runtime:** {longest['pipeline_id']} ({longest['avg_duration_s']:.1f}s avg)"
    )
    recent_failures = runs[runs["status"] == "failure"].head(3)
    if not recent_failures.empty:
        st.warning("Recent failures detected in the sample run history.")
    else:
        st.success("No recent failures in the loaded data.")

st.subheader("Run durations")
pipeline_choice = st.selectbox("Select pipeline", summary["pipeline_id"].tolist())
chart_df = runs[runs["pipeline_id"] == pipeline_choice].copy()
chart_df["run_at"] = pd.to_datetime(chart_df["run_at"])
chart_df = chart_df.sort_values("run_at")
st.line_chart(chart_df.set_index("run_at")[["duration_s"]])

failure_col, log_col = st.columns([1, 1.3])

with failure_col:
    st.subheader("Recent failures")
    failures = runs[runs["status"] == "failure"][['pipeline_id', 'run_at', 'error_msg']].copy()
    if failures.empty:
        st.success("No failures recorded.")
    else:
        st.dataframe(failures, use_container_width=True, hide_index=True)

with log_col:
    st.subheader("Recent run log")
    st.dataframe(runs, use_container_width=True, hide_index=True)
