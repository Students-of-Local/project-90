#!/usr/bin/env python3
"""Compute the expected bibliography answer from facts."""
from __future__ import annotations


def answer(facts: dict) -> dict:
    level = facts["level"]
    count = facts["count"]
    matched = [s for s in facts["sources"] if s["level"] == level]
    chosen = matched[:count]
    entries = [
        {"author": s["author"], "year": int(s["year"]), "title": s["title"], "level": s["level"]}
        for s in chosen
    ]
    return {"entries": entries}
