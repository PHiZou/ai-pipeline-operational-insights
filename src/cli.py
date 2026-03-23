"""
CLI entrypoint for AI Pipeline Operational Insights.

Usage:
    python -m src.cli ingest --source data/samples/runs_sample.json
    python -m src.cli report --last all
    python -m src.cli report --last all --output file
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import click

from src.analysis.anomalies import check_duration_spikes, check_failure_rate
from src.ingestion.parsers import parse_json_file
from src.storage.db import get_connection


REPORTS_DIR = Path("data/reports")


def _parse_lookback_hours(value: str) -> int | None:
    value = value.strip().lower()
    if value in {"all", "*"}:
        return None
    if value.endswith("h"):
        return int(value[:-1])
    if value.endswith("d"):
        return int(value[:-1]) * 24
    return int(value)


def _build_report_text(rows, alerts, window_label: str) -> str:
    lines: list[str] = []
    lines.append(f"AI Pipeline Operational Insights — {window_label}")
    lines.append("=" * max(40, len(lines[0])))
    lines.append("")

    current_pipeline = None
    for pipeline_id, status, count, avg_duration in rows:
        if pipeline_id != current_pipeline:
            current_pipeline = pipeline_id
            lines.append(f"Pipeline: {pipeline_id}")
        avg_text = f" | avg duration {avg_duration:.1f}s" if avg_duration is not None else ""
        lines.append(f"  - {status}: {count}{avg_text}")

    lines.append("")
    lines.append("Alerts")
    lines.append("------")
    if alerts:
        for alert in alerts:
            lines.append(f"- [{alert.severity}] {alert.pipeline_id} / {alert.alert_type}: {alert.detail}")
    else:
        lines.append("- None")

    return "\n".join(lines)


@click.group()
def cli():
    """AI Pipeline Operational Insights — local observability for AI/ML pipelines."""
    pass


@cli.command()
@click.option("--source", required=True, help="Path to a JSON log file to ingest.")
def ingest(source: str):
    """Ingest pipeline run logs from a file into the local DuckDB database."""
    source_path = Path(source)
    if not source_path.exists():
        raise click.ClickException(f"Source file not found: {source}")

    runs = list(parse_json_file(source_path))
    conn = get_connection()

    inserted = 0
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
        inserted += 1

    click.echo(f"[ingest] Loaded {inserted} runs from {source}")


@cli.command()
@click.option("--last", default="24h", show_default=True, help="Lookback window, e.g. 24h, 7d, or all.")
@click.option("--output", default="stdout", show_default=True, type=click.Choice(["stdout", "file"]), help="Send report to terminal or save to a timestamped report file.")
def report(last: str, output: str):
    """Generate a simple operational summary report for recent pipeline runs."""
    lookback_hours = _parse_lookback_hours(last)
    conn = get_connection()

    if lookback_hours is None:
        rows = conn.execute(
            """
            SELECT pipeline_id, status, COUNT(*) AS count, AVG(duration_s) AS avg_duration
            FROM pipeline_runs
            GROUP BY pipeline_id, status
            ORDER BY pipeline_id, status
            """
        ).fetchall()
        window_label = "all recorded runs"
    else:
        rows = conn.execute(
            """
            SELECT pipeline_id, status, COUNT(*) AS count, AVG(duration_s) AS avg_duration
            FROM pipeline_runs
            WHERE run_at >= now() - INTERVAL (? || ' hours')
            GROUP BY pipeline_id, status
            ORDER BY pipeline_id, status
            """,
            [lookback_hours],
        ).fetchall()
        window_label = f"last {lookback_hours}h"

    if not rows:
        click.echo(f"[report] No runs found in {window_label}")
        return

    alert_window = lookback_hours or 24 * 365 * 10
    alerts = []
    alerts.extend(check_failure_rate(conn, lookback_hours=alert_window))
    alerts.extend(check_duration_spikes(conn))

    report_text = _build_report_text(rows, alerts, window_label)

    if output == "stdout":
        click.echo()
        click.echo(report_text)
        click.echo()
        return

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    report_path = REPORTS_DIR / f"report_{timestamp}.txt"
    report_path.write_text(report_text + "\n", encoding="utf-8")
    click.echo(f"[report] Saved report to {report_path}")


if __name__ == "__main__":
    cli()
