from __future__ import annotations


def answer(facts):
    return {
        "work_order_id": facts["work_order_id"],
        "site": facts["site"],
        "equipment": facts["equipment"],
        "service_type": facts["service_type"],
        "test_result": facts["test_result"],
        "readings": [
            {"parameter": r["parameter"], "value": r["value"], "unit": r["unit"]}
            for r in facts["readings"]
        ],
        "maintenance_items": list(facts["maintenance_items"]),
    }
