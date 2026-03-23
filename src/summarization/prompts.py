"""
Prompt templates for LLM-assisted operational summaries.
"""

from __future__ import annotations

from src.analysis.anomalies import Alert


SYSTEM_PROMPT = """\
You are an expert data engineer reviewing operational alerts from an AI/ML pipeline system.
Your job is to produce concise, actionable summaries for an on-call engineer.
Be direct. Focus on what matters. Avoid speculation without evidence.
"""


def build_digest_prompt(alerts: list[Alert], lookback_hours: int = 24) -> str:
    alert_lines = "\n".join(
        f"- [{a.severity.upper()}] {a.pipeline_id}: {a.alert_type} — {a.detail}"
        for a in alerts
    )

    return f"""\
The following alerts were detected in the last {lookback_hours} hours:

{alert_lines}

Please provide:
1. A 2–3 sentence plain-language summary of what happened.
2. The most likely root cause or hypothesis (if inferable from the data).
3. Recommended next steps for the on-call engineer (bullet points, max 3).

Keep your response under 200 words.
"""
