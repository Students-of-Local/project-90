from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "dataset": facts["need"],
        "data_type": facts["data_type"],
        "source_type": facts["source_type"],
        "access_method": facts["access_method"],
    }
