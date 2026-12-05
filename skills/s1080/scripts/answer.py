from __future__ import annotations

from typing import Any


def _status(text: str) -> str:
    t = text.strip().lower()
    if t in ("paid off", "paid", "paid_off"):
        return "paid_off"
    if t == "late":
        return "late"
    return "current"


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    principal = float(facts["loan"]["principal"])
    rate = float(facts["loan"]["annual_rate_percent"]) / 100.0 / 12.0
    term = int(facts["loan"]["term_months"])
    made = int(facts["loan"]["payments_made"])
    if rate == 0:
        pmt = principal / term
        balance = principal - pmt * made
    else:
        pmt = principal * rate / (1 - (1 + rate) ** (-term))
        balance = principal * (1 + rate) ** made - pmt * ((1 + rate) ** made - 1) / rate
    if made >= term:
        balance = 0.0
    return {
        "customer_name": facts["customer"]["name"],
        "outstanding_balance": round(max(balance, 0.0), 2),
        "payments_remaining": max(term - made, 0),
        "status": _status(facts["loan"]["status_text"]),
    }
