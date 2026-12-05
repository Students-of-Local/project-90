from __future__ import annotations


def answer(facts):
    hours = round(sum(e["hours_driven"] for e in facts["log_entries"]), 2)
    cargo = round(sum(c["weight_kg"] for c in facts["cargo_lines"]), 2)
    sub = facts["billing"]["subtotal"]
    rate = facts["billing"]["tax_rate"] / 100.0
    billed = round(sub * (1 + rate), 2)
    nonc = sum(1 for e in facts["log_entries"] if e["status"] == "noncompliant")
    return {
        "driver": facts["driver"],
        "vehicle": facts["vehicle"],
        "total_hours": hours,
        "total_cargo_kg": cargo,
        "billed_total": billed,
        "noncompliant_count": nonc,
    }
