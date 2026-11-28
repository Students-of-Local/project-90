"""Baseline: contract obligation, permit, protocol-visit, and IT license deadline tracker (stdlib only)."""
from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any

BASELINE_ID = "deadline_obligation_tracker"
SEED = 2026112812
N_INSTANCES = 35
CHECKER_DESC = "Exact match on overdue, due_soon, and ok item ID buckets"
P90_FAMILY_ID = None


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    as_of = date(2026, 11, 28)
    for i in range(n):
        items = []
        overdue, due_soon, ok_ids = [], [], []
        for j in range(6):
            iid = f"OBL-{i:02d}-{j:02d}"
            bucket = (i + j) % 3
            if bucket == 0:
                due = as_of - timedelta(days=rng.randint(1, 20))
                overdue.append(iid)
            elif bucket == 1:
                due = as_of + timedelta(days=rng.randint(0, 14))
                due_soon.append(iid)
            else:
                due = as_of + timedelta(days=rng.randint(15, 90))
                ok_ids.append(iid)
            items.append({"id": iid, "due_date": due.isoformat(), "completed": False})
        rng.shuffle(items)
        instances.append(
            {
                "id": f"dot-{i:03d}",
                "input": {"as_of": as_of.isoformat(), "window_days": 14, "items": items},
                "expected": {
                    "overdue": sorted(overdue),
                    "due_soon": sorted(due_soon),
                    "ok": sorted(ok_ids),
                },
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    as_of = date.fromisoformat(inp["as_of"])
    win = timedelta(days=int(inp["window_days"]))
    overdue, due_soon, ok_ids = [], [], []
    for item in inp["items"]:
        if item.get("completed"):
            ok_ids.append(item["id"])
            continue
        due = date.fromisoformat(item["due_date"])
        if due < as_of:
            overdue.append(item["id"])
        elif due <= as_of + win:
            due_soon.append(item["id"])
        else:
            ok_ids.append(item["id"])
    return {"overdue": sorted(overdue), "due_soon": sorted(due_soon), "ok": sorted(ok_ids)}


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
