"""Baseline: loan DTI/LTV affordability calculator and threshold eligibility rules evaluator (stdlib only)."""
from __future__ import annotations

import random
from typing import Any

BASELINE_ID = "eligibility_dti_rules"
SEED = 2026112811
N_INSTANCES = 35
CHECKER_DESC = "Exact match on DTI ratio, LTV ratio, eligible boolean, and failing rule codes"
P90_FAMILY_ID = None


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    for i in range(n):
        income = rng.choice([5000, 6000, 8000, 10000])
        debt_ratio = rng.choice([0.25, 0.35, 0.42, 0.48, 0.52])
        debt = round(income * debt_ratio, 2)
        home_val = rng.choice([250000, 300000, 400000, 500000])
        ltv_ratio = rng.choice([0.70, 0.78, 0.80, 0.85, 0.92])
        loan_amt = round(home_val * ltv_ratio, 2)
        credit_score = rng.choice([610, 640, 680, 720, 760])
        dti = round(debt / income, 4)
        ltv = round(loan_amt / home_val, 4)
        fails = []
        if dti > 0.43:
            fails.append("dti_exceeds_max")
        if ltv > 0.80:
            fails.append("ltv_exceeds_max")
        if credit_score < 640:
            fails.append("credit_below_min")
        fails.sort()
        instances.append(
            {
                "id": f"elig-{i:03d}",
                "input": {
                    "monthly_income": income,
                    "monthly_debt": debt,
                    "loan_amount": loan_amt,
                    "property_value": home_val,
                    "credit_score": credit_score,
                    "rules": {"max_dti": 0.43, "max_ltv": 0.80, "min_credit_score": 640},
                },
                "expected": {
                    "dti": dti,
                    "ltv": ltv,
                    "eligible": len(fails) == 0,
                    "failed_rules": fails,
                },
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    rules = inp["rules"]
    dti = round(float(inp["monthly_debt"]) / float(inp["monthly_income"]), 4)
    ltv = round(float(inp["loan_amount"]) / float(inp["property_value"]), 4)
    fails = []
    if dti > float(rules["max_dti"]):
        fails.append("dti_exceeds_max")
    if ltv > float(rules["max_ltv"]):
        fails.append("ltv_exceeds_max")
    if int(inp["credit_score"]) < int(rules["min_credit_score"]):
        fails.append("credit_below_min")
    fails.sort()
    return {"dti": dti, "ltv": ltv, "eligible": not fails, "failed_rules": fails}


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
