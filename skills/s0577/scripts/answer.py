from __future__ import annotations


def answer(facts: dict) -> dict:
    records = []
    for r in facts["records"]:
        records.append({
            "station_id": r["station_id"],
            "date": r["date"],
            "value": r["value"],
            "units": r["units"],
        })
    delivery = {"all": "delivered", "some": "partial", "none": "not_available"}[facts["availability"]]
    return {
        "request_type": facts["request_type"],
        "requester": facts["requester"],
        "records": records,
        "delivery_note": delivery,
    }
