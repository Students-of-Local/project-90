"""Baseline: training completion, degree credits, and attendance threshold rollup (stdlib only)."""
from __future__ import annotations

import random
from typing import Any

BASELINE_ID = "training_attendance_audit"
SEED = 2026112807
N_INSTANCES = 35
CHECKER_DESC = "Exact match on completion percentage, missing required items, and threshold flag"
P90_FAMILY_ID = None


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    catalog = ["SEC-101", "PRIV-102", "SAFE-103", "COMP-104", "ETH-105", "OPS-106"]
    for i in range(n):
        req = sorted(rng.sample(catalog, k=4))
        k_done = rng.randint(0, 4)
        done = sorted(rng.sample(req, k=k_done))
        missing = sorted(set(req) - set(done))
        pct = round((len(done) / len(req)) * 100.0, 2)
        instances.append(
            {
                "id": f"taa-{i:03d}",
                "input": {
                    "learner_id": f"EMP-{2000 + i}",
                    "required_courses": req,
                    "completed_courses": done + (["EXTRA-999"] if i % 2 == 0 else []),
                    "min_pct": 75.0,
                },
                "expected": {
                    "completion_pct": pct,
                    "missing_courses": missing,
                    "compliant": pct >= 75.0 and len(missing) == 0,
                },
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    req = set(inp["required_courses"])
    done = set(inp["completed_courses"]) & req
    missing = sorted(req - done)
    pct = round((len(done) / len(req)) * 100.0, 2) if req else 100.0
    return {
        "completion_pct": pct,
        "missing_courses": missing,
        "compliant": pct >= float(inp["min_pct"]) and not missing,
    }


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
