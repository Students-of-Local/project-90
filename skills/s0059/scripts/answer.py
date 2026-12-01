#!/usr/bin/env python3
from __future__ import annotations


def answer(facts: dict) -> dict:
    reading = facts["reading"]
    threshold = facts["threshold"]
    if reading > threshold:
        status = "above_threshold"
    elif reading < threshold:
        status = "below_threshold"
    else:
        status = "within_threshold"
    return {
        "area": facts["area"],
        "measure": facts["measure"],
        "reading": reading,
        "status": status,
        "report_date": facts["report_date"],
    }
