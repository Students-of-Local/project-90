"""Baseline: FLSA 29 CFR Part 778 weekly overtime, timecard, and leave balance calculator (stdlib only)."""
from __future__ import annotations

import random
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

BASELINE_ID = "payroll_overtime_calc"
SEED = 2026112808
N_INSTANCES = 35
CHECKER_DESC = "Exact cent-level gross pay, regular/overtime hours, and remaining PTO balance"
P90_FAMILY_ID = None


def _q2(d: Decimal) -> float:
    return float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    for i in range(n):
        rate = Decimal(str(rng.choice([18, 22, 25, 30, 36, 42])))
        reg_target = Decimal(str(rng.choice([32, 36, 40])))
        ot_target = Decimal(str(rng.choice([0, 2, 5, 8, 12]))) if reg_target == 40 else Decimal("0")
        total_h = reg_target + ot_target
        # Split total_h across 5 workdays
        base_d = total_h // 5
        rem = total_h - base_d * 5
        daily = [float(base_d + (rem if idx == 0 else Decimal("0"))) for idx in range(5)]
        pto_start = Decimal(str(rng.randint(16, 80)))
        pto_used = Decimal(str(rng.choice([0, 4, 8])))
        gross = reg_target * rate + ot_target * rate * Decimal("1.5")
        instances.append(
            {
                "id": f"pay-{i:03d}",
                "input": {
                    "hourly_rate": float(rate),
                    "daily_hours": daily,
                    "pto_start_hours": float(pto_start),
                    "pto_used_hours": float(pto_used),
                },
                "expected": {
                    "regular_hours": float(reg_target),
                    "overtime_hours": float(ot_target),
                    "gross_pay": _q2(gross),
                    "pto_remaining_hours": float(pto_start - pto_used),
                },
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    total = sum((Decimal(str(h)) for h in inp["daily_hours"]), Decimal("0"))
    reg = min(total, Decimal("40"))
    ot = max(total - Decimal("40"), Decimal("0"))
    rate = Decimal(str(inp["hourly_rate"]))
    gross = reg * rate + ot * rate * Decimal("1.5")
    pto_rem = Decimal(str(inp["pto_start_hours"])) - Decimal(str(inp["pto_used_hours"]))
    return {
        "regular_hours": float(reg),
        "overtime_hours": float(ot),
        "gross_pay": _q2(gross),
        "pto_remaining_hours": float(pto_rem),
    }


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
