# src/

Application source code. Each subdirectory is a self-contained module with a single responsibility.

| Package | Responsibility |
|---|---|
| `ingestion/` | Parse log files and pull metrics from external systems |
| `storage/` | Database connection, schema migrations, and S3 utilities |
| `analysis/` | Anomaly detection and data quality checks |
| `summarization/` | LLM prompt templates and Anthropic API wrapper |
| `delivery/` | Report formatting and outbound notifications |
| `cli.py` | CLI entrypoint — `python -m src.cli` |

## Running locally

```bash
# Ingest from a sample file
python -m src.cli ingest --source ../data/samples/runs_sample.json

# Generate a report for the last 24 hours
python -m src.cli report --last 24h

# Run with LLM summaries enabled (requires ANTHROPIC_API_KEY in .env)
ENABLE_LLM_SUMMARY=true python -m src.cli report --last 24h
```
