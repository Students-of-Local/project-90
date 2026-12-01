from __future__ import annotations


def answer(facts: dict) -> dict:
    return {"errors": [{"misspelled": e["misspelled"], "correct": e["correct"]} for e in facts["errors"]]}
