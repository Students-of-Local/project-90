from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "instrument": facts["instrument"],
        "jurisdiction": facts["jurisdiction"],
        "section_label": facts["section_label"],
        "effective_year": int(facts["effective_year"]),
        "coverage_limit": float(facts["coverage_limit"]),
        "exclusions": list(facts["exclusions"]),
        "holding": facts["holding"],
    }
