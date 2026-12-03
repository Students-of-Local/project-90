"""Compute the expected maintenance log entry from the facts."""


def answer(facts):
    test_results = []
    for t in facts["tests"]:
        status = "pass" if t["reading"] <= t["limit"] else "fail"
        test_results.append({
            "test_name": t["test_name"],
            "reading": t["reading"],
            "status": status,
        })
    materials_used = [
        {"material": m["material"], "quantity": m["quantity"]}
        for m in facts["materials"]
    ]
    total = sum(m["quantity"] for m in facts["materials"])
    repairs_made = [
        {"repair": r["repair"], "completed": r["completed"]}
        for r in facts["repairs"]
    ]
    return {
        "unit_id": facts["unit_id"],
        "test_results": test_results,
        "materials_used": materials_used,
        "total_material_quantity": total,
        "repairs_made": repairs_made,
    }
