from __future__ import annotations


def answer(facts):
    corrections = [
        {"misspelled": e["misspelled"], "correction": e["correction"]}
        for e in facts["errors"]
    ]
    return {"error_count": len(corrections), "corrections": corrections}
