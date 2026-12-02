"""Deterministic answer for s0158: maintained logistics records."""
from __future__ import annotations


def _status(event: str) -> str:
    if event == "delivered":
        return "delivered"
    if event == "in_transit":
        return "in_transit"
    return "exception"


def answer(facts: dict) -> dict:
    threshold = facts["policy"]["extended_retention_min_days"]
    out = []
    for rec in facts["records"]:
        status = _status(rec["event"])
        out.append({
            "shipment_id": rec["shipment_id"],
            "status": status,
            "retention_class": "extended" if rec["age_days"] >= threshold else "standard",
            "needs_review": status == "exception",
        })
    return {"records": out}
