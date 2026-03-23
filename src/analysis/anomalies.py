"""
Anomaly detection for pipeline run history.

Checks:
- failure_rate: failure rate in the lookback window exceeds threshold
- duration_spike: latest successful run is a stdev outlier vs. all-time baseline
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import duckdb

FAILURE_RATE_THRESHOLD = float(os.getenv("ALERT_FAILURE_RATE_THRESHOLD", "0.2"))
DURATION_STDEV_MULT = float(os.getenv("ALERT_DURATION_STDEV_MULTIPLIER", "2.0"))


@dataclass
class Alert:
    pipeline_id: str
    alert_type: str
    severity: str
    detail: str


def check_failure_rate(
    conn: duckdb.DuckDBPyConnection, lookback_hours: int | None = None
) -> list[Alert]:
    """Flag pipelines where failure rate exceeds the threshold."""
    if lookback_hours is not None:
        where = f"WHERE run_at >= now() - INTERVAL '{lookback_hours} hours'"
    else:
        where = ""

    rows = conn.execute(f"""
        SELECT
            pipeline_id,
            COUNT(*) FILTER (WHERE status = 'failure') AS failures,
            COUNT(*) AS total
        FROM pipeline_runs
        {where}
        GROUP BY pipeline_id
        HAVING COUNT(*) > 0
    """).fetchall()

    alerts: list[Alert] = []
    for pipeline_id, failures, total in rows:
        rate = failures / total
        if rate >= FAILURE_RATE_THRESHOLD:
            window = f"last {lookback_hours}h" if lookback_hours else "all time"
            alerts.append(Alert(
                pipeline_id=pipeline_id,
                alert_type="failure_rate",
                severity="high" if rate >= 0.5 else "medium",
                detail=f"{failures}/{total} runs failed ({rate:.0%}) over {window}",
            ))
    return alerts


def check_duration_spikes(conn: duckdb.DuckDBPyConnection) -> list[Alert]:
    """Flag pipelines where the most recent successful run is a stdev outlier."""
    rows = conn.execute("""
        WITH stats AS (
            SELECT
                pipeline_id,
                AVG(duration_s)        AS mean_dur,
                STDDEV_POP(duration_s) AS stdev_dur,
                COUNT(*)               AS n
            FROM pipeline_runs
            WHERE status = 'success' AND duration_s IS NOT NULL
            GROUP BY pipeline_id
            HAVING COUNT(*) >= 3
        ),
        ranked AS (
            SELECT
                pipeline_id,
                id         AS run_id,
                duration_s,
                ROW_NUMBER() OVER (PARTITION BY pipeline_id ORDER BY run_at DESC) AS rn
            FROM pipeline_runs
            WHERE status = 'success' AND duration_s IS NOT NULL
        )
        SELECT
            r.pipeline_id,
            r.duration_s,
            s.mean_dur,
            s.stdev_dur,
            s.n
        FROM ranked r
        JOIN stats s ON r.pipeline_id = s.pipeline_id
        WHERE r.rn = 1
          AND s.stdev_dur > 0
          AND r.duration_s > s.mean_dur + ? * s.stdev_dur
    """, [DURATION_STDEV_MULT]).fetchall()

    alerts: list[Alert] = []
    for pipeline_id, duration_s, mean_dur, stdev_dur, n in rows:
        devs = (duration_s - mean_dur) / stdev_dur
        alerts.append(Alert(
            pipeline_id=pipeline_id,
            alert_type="duration_spike",
            severity="high" if devs > 4 else "medium",
            detail=(
                f"Latest run: {duration_s:.0f}s  vs.  "
                f"baseline mean {mean_dur:.0f}s ± {stdev_dur:.1f}s  "
                f"({devs:.1f} stdevs above mean, n={n})"
            ),
        ))
    return alerts
