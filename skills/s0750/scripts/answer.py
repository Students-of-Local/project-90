from __future__ import annotations


def answer(facts: dict) -> dict:
    out = []
    for e in facts["errors"]:
        out.append({
            "line_no": int(e["line_no"]),
            "misspelled": e["misspelled"],
            "correct": e["correct"],
        })
    return {"corrections": out}
