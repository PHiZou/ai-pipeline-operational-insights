"""
Tests for src.ingestion.parsers
"""

import json
import tempfile
from pathlib import Path

from src.ingestion.parsers import PipelineRun, parse_json_file


SAMPLE_RECORDS = [
    {
        "id": "run_001",
        "pipeline_id": "test_pipeline",
        "run_at": "2024-03-15T02:00:00Z",
        "status": "success",
        "duration_s": 120.5,
        "error_msg": None,
        "metadata": {"rows_processed": 1000},
    }
]


def test_parse_json_file_returns_pipeline_runs():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump(SAMPLE_RECORDS, f)
        tmp_path = f.name

    runs = list(parse_json_file(tmp_path))

    assert len(runs) == 1
    run = runs[0]
    assert isinstance(run, PipelineRun)
    assert run.id == "run_001"
    assert run.pipeline_id == "test_pipeline"
    assert run.status == "success"
    assert run.duration_s == 120.5
    assert run.metadata["rows_processed"] == 1000
