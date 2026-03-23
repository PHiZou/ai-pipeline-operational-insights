# AI Pipeline Operational Insights

A lightweight observability and analytics layer for AI/ML pipelines. The current MVP ingests pipeline run logs into DuckDB, summarizes recent activity, and flags basic anomalies like elevated failure rates and suspicious runtime spikes.

---

## Why this project exists

AI workflows fail in annoying ways: stale embeddings, drifting schemas, slow refresh jobs, and silent failures that only show up after something downstream breaks.

This project is meant to be a small local-first observability layer that sits above those workflows and answers a simple question:

**What happened in my pipelines, and should I care?**

---

## Current MVP

Working today:
- ingest JSON pipeline run logs into a local DuckDB database
- summarize run history by pipeline and status
- flag basic anomalies:
  - high failure rate
  - duration spikes on the latest successful run
- print reports to the terminal
- save timestamped text reports to `data/reports/`
- open a small local Streamlit dashboard for quick visual inspection

Not built yet:
- real orchestrator integrations (Airflow / Prefect / CloudWatch)
- LLM summaries
- Slack delivery
- web dashboard

---

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python -m src.cli ingest --source data/samples/runs_sample.json
python -m src.cli report --last all
python -m src.cli report --last all --output file
streamlit run app.py
```

---

## Example output

```text
AI Pipeline Operational Insights — all recorded runs
========================================

Pipeline: embedding_refresh
  - failure: 3 | avg duration 32.9s
  - success: 4 | avg duration 457.8s
Pipeline: feature_store_refresh
  - failure: 2 | avg duration 22.4s
  - success: 15 | avg duration 191.5s
Pipeline: model_eval
  - success: 3 | avg duration 624.7s

Alerts
------
- [medium] embedding_refresh / failure_rate: 3/7 runs failed (43%) over last 87600h
- [medium] feature_store_refresh / duration_spike: Latest run: 893s  vs.  baseline mean 191s ± 187.4s  (3.7 stdevs above mean, n=15)
```

---

## Repository structure

```text
ai-pipeline-operational-insights/
├── src/
│   ├── ingestion/          # log parsing
│   ├── storage/            # DuckDB setup
│   ├── analysis/           # anomaly checks
│   ├── summarization/      # future LLM layer
│   ├── delivery/           # future Slack / webhook delivery
│   └── cli.py              # ingest + report commands
├── data/
│   ├── reports/            # generated text reports
│   └── samples/            # sample input data
├── tests/
├── SYSTEM_SPEC.md
└── README.md
```

---

## Tech choices

- **Python** for ingestion and reporting glue
- **DuckDB** for local analytics with no server setup
- **Click** for a simple CLI interface
- **JSON sample runs** to keep the MVP easy to demo

---

## Good next features

1. support CSV ingestion
2. add a simple schema-drift check
3. add Slack/webhook delivery
4. add CSV ingestion support
5. plug in LLM-based daily summaries behind a config flag

---

## Status

Early but real. The MVP is runnable and meant to serve as a believable portfolio project for data engineering and AI workflow observability patterns.
ability patterns.
