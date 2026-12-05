"""Compute the expected answer from facts."""
from __future__ import annotations


def answer(facts):
    corrections = []
    for entry in facts["entries"]:
        if entry["status"] == "misspelled":
            corrections.append({
                "transcribed": entry["transcribed"],
                "correct": entry["intended"],
            })
    return {
        "transcript": facts["transcript_excerpt"],
        "corrections": corrections,
    }
