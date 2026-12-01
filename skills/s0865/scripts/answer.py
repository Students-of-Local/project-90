from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "record_type": facts["record_type"],
        "date": facts["date"],
        "animal_count": int(facts["animal_count"]),
        "entries": list(facts["entries"]),
    }
