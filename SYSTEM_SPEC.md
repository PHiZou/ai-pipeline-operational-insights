# System Specification: AI Pipeline Operational Insights

> Version: 0.1 (draft)
> Status: MVP design

---

## 1. Goals

- Provide observability into AI/ML pipeline runs without requiring a full APM setup
- Detect anomalies (failures, duration drift, missing runs) automatically
- Generate human-readable operational summaries using LLM assistance
- Keep the core stack simple: runs locally with a single `pip install`

---

## 2. System Components

### 2.1 Ingestion

Responsible for pulling run data from external sources and normalizing it into a common schema.

**Inputs supported (MVP):**
- JSON log files exported from Airflow or Prefect
- CSV run history (manual export)
- AWS CloudWatch log groups (optional, requires boto3)

**Output:** `PipelineRun` records written to the local database.

**Key schema — `pipeline_runs` table:**

```sql
CREATE TABLE pipeline_runs (
    id          TEXT PRIMARY KEY,
    pipeline_id TEXT NOT NULL,
    run_at      TIMESTAMP NOT NULL,
    status      TEXT NOT NULL,         -- success | failure | skipped
    duration_s  FLOAT,
    error_msg   TEXT,
    metadata    JSON,
    ingested_at TIMESTAMP DEFAULT now()
);
```

---

### 2.2 Storage

| Context | Store |
|---|---|
| Local dev / MVP | DuckDB (file-based, no server) |
| Production | Postgres (AWS RDS or self-hosted) |
| Raw log archive | AWS S3 (optional) |

DuckDB is used as the default because it requires zero infrastructure and supports full SQL analytics including window functions.

---

### 2.3 Analysis

Two types of checks run on ingested data:

**Structural checks (rule-based)**
- Failure rate over the last N runs exceeds threshold
- Expected run did not occur within a time window
- Duration increased by >2 standard deviations vs. 14-day baseline

**Schema / data quality checks**
- Output table row counts dropped vs. previous run
- Column null rates exceeded expected bounds
- Schema fingerprint changed (column added/removed/retyped)

Results are written to an `alerts` table for downstream use.

---

### 2.4 Summarization (LLM)

Flagged alerts are grouped by pipeline and passed to Claude via the Anthropic API. The prompt asks for:
- A plain-language summary of what happened
- A hypothesis about what might have caused it
- Suggested next steps for the on-call engineer

This is opt-in and controlled by `ENABLE_LLM_SUMMARY=true` in `.env`.

---

### 2.5 Delivery

MVP outputs:
- CLI: `python -m src.cli report` prints a formatted digest to stdout
- File: writes a `report_YYYYMMDD.txt` to `data/reports/`
- Slack: POST to a webhook URL (optional, set `SLACK_WEBHOOK_URL` in `.env`)

---

## 3. Data Flow Diagram

```mermaid
flowchart TD
    A[Log File / CloudWatch] --> B[Ingestion Module]
    B --> C{Validate & Normalize}
    C -->|Valid| D[(DuckDB / Postgres)]
    C -->|Invalid| E[Error Log]
    D --> F[Anomaly Detector]
    D --> G[Quality Checker]
    F --> H[(alerts table)]
    G --> H
    H --> I{LLM Enabled?}
    I -->|Yes| J[Claude API]
    I -->|No| K[Rule-based summary]
    J --> L[Report Builder]
    K --> L
    L --> M[CLI Output]
    L --> N[Slack Webhook]
    L --> O[Report File]
```

---

## 4. Module Dependency Map

```
cli.py
 ├── ingestion/
 │    ├── parsers.py       (log format → PipelineRun)
 │    └── collectors.py    (CloudWatch, file system)
 ├── storage/
 │    ├── db.py            (DuckDB/Postgres connection + migrations)
 │    └── s3.py            (optional raw archive)
 ├── analysis/
 │    ├── anomalies.py     (duration, failure rate, missing runs)
 │    └── quality.py       (row count, nulls, schema diff)
 ├── summarization/
 │    ├── prompts.py       (prompt templates)
 │    └── llm_client.py    (Anthropic API wrapper)
 └── delivery/
      ├── formatter.py     (text/markdown report builder)
      └── slack.py         (webhook POST)
```

---

## 5. Configuration

All configuration is via environment variables (`.env` file at project root).

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | No | Postgres connection string. Defaults to local DuckDB file. |
| `DUCKDB_PATH` | No | Path to DuckDB file. Default: `data/pipeline_insights.duckdb` |
| `AWS_REGION` | No | AWS region for CloudWatch / S3 |
| `S3_RAW_BUCKET` | No | S3 bucket for raw log archive |
| `ANTHROPIC_API_KEY` | No | Required if `ENABLE_LLM_SUMMARY=true` |
| `ENABLE_LLM_SUMMARY` | No | `true` / `false`. Default: `false` |
| `SLACK_WEBHOOK_URL` | No | Slack incoming webhook for digest delivery |
| `ALERT_FAILURE_RATE_THRESHOLD` | No | Failure rate % to trigger alert. Default: `0.2` |
| `ALERT_DURATION_STDEV_MULTIPLIER` | No | Stdev multiplier for duration anomaly. Default: `2.0` |
| `REPORT_LOOKBACK_HOURS` | No | Hours of history to include in report. Default: `24` |

---

## 6. Non-Goals (MVP)

- No web UI or API server
- No real-time streaming (batch only)
- No multi-user auth or RBAC
- No model performance metrics (focuses on pipeline operations, not model quality)

---

## 7. Open Questions

- Should the LLM summarization be per-alert or aggregated across all alerts in a digest?
- What's the right retention window for `pipeline_runs` before archiving to S3?
- Is Prefect a better first-class integration target than Airflow given simpler API?
- Should schema diff tracking live in this service or integrate with an existing data catalog?
