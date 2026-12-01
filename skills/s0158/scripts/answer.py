from __future__ import annotations


def answer(facts):
    return {
        "record_id": facts["record_id"],
        "shipment_ref": facts["shipment_ref"],
        "event_date": facts["event_date"],
        "status": facts["status"],
        "quantity": int(facts["quantity"]),
        "notes": facts["notes"],
    }
