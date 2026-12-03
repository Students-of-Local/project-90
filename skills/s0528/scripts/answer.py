from __future__ import annotations


def answer(facts: dict) -> dict:
    results = facts["results"]
    table = [{"group": r["group"], "n": int(r["n"]), "mean": float(r["mean"])} for r in results]
    means = [r["mean"] for r in table]
    highest = facts["study"]["highest_group"]
    finding = "difference_found" if max(means) > min(means) else "no_difference"
    return {
        "title": facts["study"]["title"],
        "table": table,
        "fact_sheet": {
            "sample_size": sum(r["n"] for r in table),
            "highest_group": highest,
            "finding": finding,
        },
        "report_summary": "Group means were compared on the outcome measure.",
    }
