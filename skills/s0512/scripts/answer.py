from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "need": facts["need"],
        "database": facts["database"],
        "coverage": facts["coverage"],
        "access": facts["access"],
        "resolution_m": facts["resolution_m"],
    }
