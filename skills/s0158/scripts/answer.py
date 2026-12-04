from __future__ import annotations


def answer(facts):
    required = facts["policy"]["required_fields"]
    records = []
    compliant = 0
    for r in facts["records"]:
        missing = max(0, required - r["fields_present"])
        if missing == 0:
            status = "maintained"
            compliant += 1
        elif missing <= 2:
            status = "incomplete"
        else:
            status = "noncompliant"
        records.append({"shipment_id": r["shipment_id"], "status": status, "missing_fields": missing})
    return {"policy_id": facts["policy"]["policy_id"], "records": records, "compliant_count": compliant}
