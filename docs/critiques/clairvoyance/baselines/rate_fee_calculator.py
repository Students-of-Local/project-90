"""Baseline: tiered rate-table billing and permit/license fee schedule calculator (stdlib only)."""
from __future__ import annotations

import random
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

BASELINE_ID = "rate_fee_calculator"
SEED = 2026112810
N_INSTANCES = 35
CHECKER_DESC = "Exact cent-level tiered bill / fee schedule total and base+overage breakdown"
P90_FAMILY_ID = None


def _q2(d: Decimal) -> float:
    return float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    for i in range(n):
        total_units = 15 + i * 11 + rng.randint(0, 4)
        u1 = min(total_units, 100)
        u2 = min(max(total_units - 100, 0), 150)
        u3 = max(total_units - 250, 0)
        base_fee = Decimal(str(rng.choice([25.00, 50.00, 75.00])))
        r1, r2, r3 = Decimal("1.20"), Decimal("0.95"), Decimal("0.70")
        total = base_fee + Decimal(u1) * r1 + Decimal(u2) * r2 + Decimal(u3) * r3
        instances.append(
            {
                "id": f"fee-{i:03d}",
                "input": {
                    "base_fee": float(base_fee),
                    "units": total_units,
                    "tiers": [
                        {"up_to": 100, "rate": float(r1)},
                        {"up_to": 250, "rate": float(r2)},
                        {"up_to": None, "rate": float(r3)},
                    ],
                },
                "expected": {"total": _q2(total)},
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    total = Decimal(str(inp["base_fee"]))
    units = int(inp["units"])
    prev_cap = 0
    for tier in inp["tiers"]:
        cap = tier["up_to"]
        rate = Decimal(str(tier["rate"]))
        if cap is None:
            billable = max(units - prev_cap, 0)
        else:
            billable = max(min(units, int(cap)) - prev_cap, 0)
            prev_cap = int(cap)
        total += Decimal(billable) * rate
    return {"total": _q2(total)}


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
