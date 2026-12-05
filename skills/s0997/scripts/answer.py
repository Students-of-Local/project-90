from __future__ import annotations

import datetime


def _add_business_days(start: str, days: int) -> str:
    d = datetime.date.fromisoformat(start)
    added = 0
    while added < days:
        d += datetime.timedelta(days=1)
        if d.weekday() < 5:
            added += 1
    return d.isoformat()


def answer(facts: dict) -> dict:
    cov = facts["warranty_coverage"]
    years = facts["warranty_years"]
    if cov == "parts_and_labor":
        warranty = f"{years} years parts and labor"
    elif cov == "parts":
        warranty = f"{years} years parts only"
    else:
        warranty = "no warranty"
    return {
        "customer": facts["customer"],
        "product": facts["product"],
        "estimated_delivery_date": _add_business_days(facts["order_date"], facts["ship_days"]),
        "warranty_summary": warranty,
        "service_contract": "included" if facts["service_contract"] == "yes" else "not included",
    }
