from __future__ import annotations


def answer(facts: dict) -> dict:
    reading = float(facts["reading"])
    limit = float(facts["limit"])
    status = "exceeds_limit" if reading > limit else "within_limit"
    return {
        "area": facts["area"],
        "metric": facts["metric"],
        "reading": reading,
        "unit": facts["unit"],
        "status": status,
    }
