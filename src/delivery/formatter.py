"""
Report builder: assembles the plain-text operational summary from DB stats and alerts.
"""

from __future__ import annotations

from datetime import datetime, timezone

import duckdb

from src.analysis.anomalies import Alert

_SEV_ORDER = {"high": 0, "medium": 1, "low": 2}
_W = 56  # report width


def build_report(
    conn: duckdb.DuckDBPyConnection,
    alerts: list[Alert],
    lookback_label: str,
) -> str:
    lines: list[str] = []
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    lines += [
        "=" * _W,
        "  Pipeline Operational Insights — Run Report",
        "=" * _W,
        f"  Generated : {now}",
        f"  Lookback  : {lookback_label}",
        "",
    ]

    # ── Overall summary ───────────────────────────────────────
    row = conn.execute("""
        SELECT
            COUNT(*)                                      AS total,
            COUNT(*) FILTER (WHERE status = 'success')   AS ok,
            COUNT(*) FILTER (WHERE status = 'failure')   AS fail,
            COUNT(DISTINCT pipeline_id)                   AS pipelines
        FROM pipeline_runs
    """).fetchone()
    total, ok, fail, pipelines = row or (0, 0, 0, 0)

    lines.append("── Summary " + "─" * (_W - 11))
    if total == 0:
        lines.append("  No runs in the database. Run `ingest` first.")
    else:
        lines += [
            f"  Total runs  : {total}",
            f"  Successes   : {ok}  ({ok / total:.0%})",
            f"  Failures    : {fail}  ({fail / total:.0%})",
            f"  Pipelines   : {pipelines}",
        ]
    lines.append("")

    # ── Per-pipeline breakdown ────────────────────────────────
    rows = conn.execute("""
        SELECT
            pipeline_id,
            COUNT(*)                                            AS total,
            COUNT(*) FILTER (WHERE status = 'success')         AS ok,
            COUNT(*) FILTER (WHERE status = 'failure')         AS fail,
            ROUND(AVG(duration_s) FILTER (WHERE status = 'success'), 1) AS avg_ok_s,
            MAX(run_at)                                        AS last_run
        FROM pipeline_runs
        GROUP BY pipeline_id
        ORDER BY pipeline_id
    """).fetchall()

    lines.append("── Per-Pipeline " + "─" * (_W - 16))
    col = f"  {'Pipeline':<26} {'Runs':>5}  {'OK':>4}  {'Fail':>4}  {'Avg(s)':>8}  Last Run"
    lines += [col, "  " + "-" * 63]
    for pid, t, o, f_, avg, last in rows:
        avg_str = f"{avg:.1f}" if avg is not None else "—"
        last_str = last.strftime("%Y-%m-%d %H:%M") if last else "—"
        lines.append(
            f"  {pid:<26} {t:>5}  {o:>4}  {f_:>4}  {avg_str:>8}  {last_str}"
        )
    lines.append("")

    # ── Recent failures ───────────────────────────────────────
    failures = conn.execute("""
        SELECT pipeline_id, run_at, error_msg
        FROM pipeline_runs
        WHERE status = 'failure'
        ORDER BY run_at DESC
        LIMIT 5
    """).fetchall()

    lines.append("── Recent Failures (latest 5) " + "─" * (_W - 30))
    if not failures:
        lines.append("  None.")
    else:
        for pid, ts, err in failures:
            ts_str = ts.strftime("%Y-%m-%d %H:%M") if ts else "—"
            err_short = (err or "")[:60] + ("…" if err and len(err) > 60 else "")
            lines.append(f"  {ts_str}  {pid}")
            lines.append(f"    {err_short}")
    lines.append("")

    # ── Alerts ────────────────────────────────────────────────
    lines.append("── Anomaly Alerts " + "─" * (_W - 18))
    if not alerts:
        lines.append("  No anomalies detected.")
    else:
        for a in sorted(alerts, key=lambda x: _SEV_ORDER.get(x.severity, 9)):
            tag = f"[{a.severity.upper()}]"
            lines.append(f"  {tag:<8} {a.pipeline_id}  /  {a.alert_type}")
            lines.append(f"           {a.detail}")
    lines.append("")

    lines += [
        "── Notes " + "─" * (_W - 9),
        "  LLM summary disabled. Set ENABLE_LLM_SUMMARY=true in .env to enable.",
        "=" * _W,
    ]

    return "\n".join(lines)
