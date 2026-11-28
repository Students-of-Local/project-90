"""Baseline: progressive tax bracket / W-2 reconciliation, cohort segmentation, and budget variance (stdlib only)."""
from __future__ import annotations

import random
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

BASELINE_ID = "tax_kpi_segment"
SEED = 2026112817
N_INSTANCES = 35
CHECKER_DESC = "Exact match on progressive tax owed, W-2 discrepancy flag, and filtered segment IDs"
P90_FAMILY_ID = None


def _q2(d: Decimal) -> float:
    return float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    std_ded = Decimal("15000")
    for i in range(n):
        w2_sum = Decimal(str(rng.choice([25000, 45000, 75000, 110000, 160000])))
        reported = w2_sum + (Decimal("500") if i % 4 == 0 else Decimal("0"))
        taxable = max(w2_sum - std_ded, Decimal("0"))
        b1 = min(taxable, Decimal("40000")) * Decimal("0.10")
        b2 = min(max(taxable - Decimal("40000"), Decimal("0")), Decimal("60000")) * Decimal("0.20")
        b3 = max(taxable - Decimal("100000"), Decimal("0")) * Decimal("0.30")
        tax = b1 + b2 + b3
        contacts = [
            {"id": f"C-{i}-{k}", "region": "NE" if k % 2 == 0 else "SW", "spend": 50 * (k + 1)}
            for k in range(5)
        ]
        seg_ids = sorted(c["id"] for c in contacts if c["region"] == "NE" and c["spend"] >= 150)
        instances.append(
            {
                "id": f"tax-{i:03d}",
                "input": {
                    "w2_amounts": [float(w2_sum / 2), float(w2_sum / 2)],
                    "reported_income": float(reported),
                    "standard_deduction": float(std_ded),
                    "brackets": [
                        {"up_to": 40000, "rate": 0.10},
                        {"up_to": 100000, "rate": 0.20},
                        {"up_to": None, "rate": 0.30},
                    ],
                    "contacts": contacts,
                    "segment_rule": {"region": "NE", "min_spend": 150},
                },
                "expected": {
                    "tax_owed": _q2(tax),
                    "w2_mismatch": reported != w2_sum,
                    "segment_ids": seg_ids,
                },
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    w2_total = sum((Decimal(str(x)) for x in inp["w2_amounts"]), Decimal("0"))
    reported = Decimal(str(inp["reported_income"]))
    taxable = max(w2_total - Decimal(str(inp["standard_deduction"])), Decimal("0"))
    tax = Decimal("0")
    prev = Decimal("0")
    for br in inp["brackets"]:
        cap = None if br["up_to"] is None else Decimal(str(br["up_to"]))
        rate = Decimal(str(br["rate"]))
        amt = max(taxable - prev, Decimal("0")) if cap is None else max(min(taxable, cap) - prev, Decimal("0"))
        tax += amt * rate
        if cap is not None:
            prev = cap
    rule = inp["segment_rule"]
    seg = sorted(
        c["id"]
        for c in inp["contacts"]
        if c["region"] == rule["region"] and float(c["spend"]) >= float(rule["min_spend"])
    )
    return {"tax_owed": _q2(tax), "w2_mismatch": reported != w2_total, "segment_ids": seg}


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
