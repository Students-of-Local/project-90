from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _money(x: float) -> float:
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def answer(facts: dict) -> dict:
    booked = sum(1 for a in facts["appointments"] if a["status"] == "booked")
    payments_total = _money(sum(facts["payments"]))
    budget_remaining = _money(facts["budget_allocated"] - facts["budget_spent"])
    reconciliation = "reconciled" if abs(payments_total - _money(facts["ledger_total_stated"])) < 0.005 else "mismatch"
    return {
        "clinic": facts["clinic"],
        "scheduled_appointments": booked,
        "payments_total": payments_total,
        "budget_remaining": budget_remaining,
        "reconciliation": reconciliation,
    }
