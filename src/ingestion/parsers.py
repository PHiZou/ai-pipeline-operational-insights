"""
Log parsers: convert raw log files into normalized PipelineRun records.

Supported formats (planned):
- JSON array of run objects (see data/samples/runs_sample.json)
- CSV with standard column names
- Airflow task instance export
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterator


@dataclass
class PipelineRun:
    id: str
    pipeline_id: str
    run_at: datetime
    status: str  # success | failure | skipped
    duration_s: float | None = None
    error_msg: str | None = None
    metadata: dict = field(default_factory=dict)


def parse_json_file(path: str | Path) -> Iterator[PipelineRun]:
    """Parse a JSON array of run records from a file."""
    with open(path) as f:
        records = json.load(f)

    for r in records:
        yield PipelineRun(
            id=r["id"],
            pipeline_id=r["pipeline_id"],
            run_at=datetime.fromisoformat(r["run_at"].replace("Z", "+00:00")),
            status=r["status"],
            duration_s=r.get("duration_s"),
            error_msg=r.get("error_msg"),
            metadata=r.get("metadata", {}),
        )
