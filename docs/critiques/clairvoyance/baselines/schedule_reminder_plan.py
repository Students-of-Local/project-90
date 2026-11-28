"""Baseline: deterministic reminder / renewal notification schedule generator (stdlib only)."""
from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any

BASELINE_ID = "schedule_reminder_plan"
SEED = 2026112805
N_INSTANCES = 35
CHECKER_DESC = "Exact match on sorted dispatch dates and recipient notification records"
P90_FAMILY_ID = None


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    domains = ["example.com", "example.org", "example.net"]
    as_of = date(2026, 12, 1)
    for i in range(n):
        offsets = sorted(rng.sample([1, 3, 7, 14, 30], k=3), reverse=True)
        due = as_of + timedelta(days=rng.randint(5, 45))
        email = f"contact{i}@{domains[i % 3]}"
        expected = []
        for off in offsets:
            send_d = due - timedelta(days=off)
            if send_d >= as_of:
                expected.append({"send_date": send_d.isoformat(), "days_before": off, "to": email})
        expected.sort(key=lambda x: x["send_date"])
        instances.append(
            {
                "id": f"rem-{i:03d}",
                "input": {
                    "as_of": as_of.isoformat(),
                    "due_date": due.isoformat(),
                    "recipient": email,
                    "offsets_days": offsets,
                },
                "expected": {"dispatches": expected},
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    as_of = date.fromisoformat(inp["as_of"])
    due = date.fromisoformat(inp["due_date"])
    dispatches = []
    for off in inp["offsets_days"]:
        d = due - timedelta(days=int(off))
        if d >= as_of:
            dispatches.append({"send_date": d.isoformat(), "days_before": int(off), "to": inp["recipient"]})
    dispatches.sort(key=lambda x: x["send_date"])
    return {"dispatches": dispatches}


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
