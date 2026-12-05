from __future__ import annotations


def answer(facts):
    results = []
    for f in facts["features"]:
        if f["status"] == "missing":
            st = "missing"
        elif abs(f["programmed"] - f["nominal"]) <= f["tol"] + 1e-9:
            st = "within"
        else:
            st = "out"
        results.append({"name": f["name"], "status": st})
    return {"part_no": facts["part_no"], "results": results}
