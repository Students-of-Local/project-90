from __future__ import annotations


def answer(facts):
    tests = []
    for t in facts["test_results"]:
        result = "pass" if t["reading"] <= t["limit"] else "fail"
        tests.append({"test_name": t["test_name"], "reading": t["reading"], "result": result})
    materials = [{"material": m["material"], "quantity": m["quantity"]} for m in facts["material_usage"]]
    total = sum(m["quantity"] for m in facts["material_usage"])
    repairs = [{"repair": r["repair"]} for r in facts["repairs"]]
    return {
        "unit_id": facts["unit_id"],
        "service_date": facts["service_date"],
        "test_results": tests,
        "material_usage": materials,
        "total_material_quantity": total,
        "repairs_made": repairs,
    }
