#!/usr/bin/env python3
"""Compute the expected answer from facts."""
from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "period": facts["period"],
        "circulation": {
            "checkouts": int(facts["checkouts"]),
            "returns": int(facts["returns"]),
        },
        "materials": {
            "added": int(facts["added"]),
            "withdrawn": int(facts["withdrawn"]),
        },
        "equipment": {
            "on_loan": int(facts["on_loan"]),
            "available": int(facts["available"]),
        },
    }
