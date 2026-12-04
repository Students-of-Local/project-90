from __future__ import annotations


def answer(facts: dict) -> dict:
    results = []
    all_ok = True
    for f in facts["features"]:
        status = f["status"]
        if status != "match":
            all_ok = False
        results.append({"feature_name": f["feature_name"], "status": status})
    return {
        "part_number": facts["part_number"],
        "overall": "pass" if all_ok else "fail",
        "results": results,
    }
