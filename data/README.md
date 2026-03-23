# data/

Local data storage. Most of this directory is gitignored — only `samples/` is committed.

```
data/
├── raw/          # Raw ingested log files (gitignored)
├── samples/      # Small synthetic samples for development and testing
├── reports/      # Generated report files (gitignored)
└── *.duckdb      # Local DuckDB database file (gitignored)
```

## Sample data format

`samples/runs_sample.json` contains synthetic pipeline run records in the expected ingestion format:

```json
[
  {
    "id": "run_abc123",
    "pipeline_id": "feature_store_refresh",
    "run_at": "2024-03-15T02:00:00Z",
    "status": "success",
    "duration_s": 142.3,
    "error_msg": null,
    "metadata": {}
  }
]
```

Add your own sample files here for testing ingestion parsers against real-world formats.
