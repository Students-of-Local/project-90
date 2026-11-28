"""Baseline: AP 3-way invoice/PO/receipt match, Net-N due date, and AR/GL balance reconciliation (stdlib only)."""
from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

BASELINE_ID = "ledger_three_way_match"
SEED = 2026112809
N_INSTANCES = 35
CHECKER_DESC = "Exact match on 3-way match status, due date, and cent-exact variance"
P90_FAMILY_ID = None


def _q2(d: Decimal) -> float:
    return float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    for i in range(n):
        qty = rng.randint(1, 20)
        unit = Decimal(str(rng.choice([12.50, 25.00, 49.95, 110.00, 240.00])))
        po_total = qty * unit
        inv_date = date(2026, 11, 1) + timedelta(days=i % 25)
        net_days = rng.choice([15, 30, 45])
        mismatch_mode = i % 3
        inv_qty = qty + (1 if mismatch_mode == 1 else 0)
        inv_unit = unit + (Decimal("2.00") if mismatch_mode == 2 else Decimal("0"))
        inv_total = inv_qty * inv_unit
        variance = inv_total - po_total
        instances.append(
            {
                "id": f"ap-{i:03d}",
                "input": {
                    "invoice_date": inv_date.isoformat(),
                    "net_days": net_days,
                    "po": {"qty": qty, "unit_price": float(unit), "total": _q2(po_total)},
                    "receipt": {"qty": qty},
                    "invoice": {"qty": inv_qty, "unit_price": float(inv_unit), "total": _q2(inv_total)},
                },
                "expected": {
                    "matched": mismatch_mode == 0,
                    "variance": _q2(variance),
                    "due_date": (inv_date + timedelta(days=net_days)).isoformat(),
                },
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    po = inp["po"]
    rcpt = inp["receipt"]
    inv = inp["invoice"]
    po_tot = Decimal(str(po["qty"])) * Decimal(str(po["unit_price"]))
    inv_tot = Decimal(str(inv["qty"])) * Decimal(str(inv["unit_price"]))
    matched = (
        int(inv["qty"]) == int(po["qty"]) == int(rcpt["qty"])
        and Decimal(str(inv["unit_price"])) == Decimal(str(po["unit_price"]))
        and _q2(inv_tot) == _q2(Decimal(str(inv["total"])))
    )
    due = date.fromisoformat(inp["invoice_date"]) + timedelta(days=int(inp["net_days"]))
    return {"matched": matched, "variance": _q2(inv_tot - po_tot), "due_date": due.isoformat()}


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
