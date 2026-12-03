from __future__ import annotations

from datetime import datetime, timedelta


def _parse(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")


def _fmt(d: datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def answer(facts: dict) -> dict:
    start = _parse(facts["window_start"])
    end = start + timedelta(minutes=facts["scan_minutes"])
    prep = start - timedelta(minutes=facts["prep_minutes"])
    return {
        "subject_name": facts["subject_name"],
        "subject_type": facts["subject_type"],
        "scanner": facts["scanner"],
        "prep_start_time": _fmt(prep),
        "start_time": _fmt(start),
        "end_time": _fmt(end),
    }
