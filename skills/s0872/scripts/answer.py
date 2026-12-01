from __future__ import annotations


def answer(facts: dict) -> dict:
    objs = []
    for o in facts["objectives"]:
        pct = round(o["correct"] / o["attempts"] * 100, 1)
        objs.append({"name": o["name"], "percent_accuracy": pct, "status": o["status_cue"]})
    return {"client_code": facts["client_code"], "objectives": objs}
