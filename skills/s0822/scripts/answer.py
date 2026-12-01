#!/usr/bin/env python3
"""Compute the expected appointment record from facts."""
from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    return {
        "subject_id": facts["subject_id"],
        "subject_type": facts["subject_type"],
        "date": facts["date"],
        "start_time": facts["start_time"],
        "duration_minutes": int(facts["duration_minutes"]),
        "scanner": facts["scanner"],
    }
