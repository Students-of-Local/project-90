from __future__ import annotations


def answer(facts):
    rows = sorted(facts["results"], key=lambda r: r["score"])
    results = []
    for i, r in enumerate(rows, start=1):
        results.append({"rank": i, "competitor": r["competitor"], "score": r["score"]})
    return {"event": facts["event"], "results": results}
