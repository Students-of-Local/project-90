"""Baseline: CPM critical-path DAG duration, BOM cost pricing, and ETA delay calculation (stdlib only)."""
from __future__ import annotations

import random
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

BASELINE_ID = "cpm_eta_pricing"
SEED = 2026112816
N_INSTANCES = 35
CHECKER_DESC = "Exact match on CPM project duration, critical path node IDs, and BOM total cost"
P90_FAMILY_ID = None


def _q2(d: Decimal) -> float:
    return float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    for i in range(n):
        # Diamond DAG: A -> B -> D and A -> C -> D where B is strictly longer than C
        d_a = rng.randint(2, 6)
        d_c = rng.randint(2, 5)
        d_b = d_c + rng.randint(2, 6)
        d_d = rng.randint(1, 5)
        tasks = [
            {"id": "A", "duration": d_a, "deps": []},
            {"id": "B", "duration": d_b, "deps": ["A"]},
            {"id": "C", "duration": d_c, "deps": ["A"]},
            {"id": "D", "duration": d_d, "deps": ["B", "C"]},
        ]
        bom_total = Decimal("0")
        bom = []
        price_table = {"steel": 4.50, "concrete": 12.25, "wire": 0.85}
        for mat, unit_p in price_table.items():
            qty = rng.randint(5, 40)
            bom.append({"material": mat, "qty": qty})
            bom_total += Decimal(qty) * Decimal(str(unit_p))
        instances.append(
            {
                "id": f"cpm-{i:03d}",
                "input": {"tasks": tasks, "bom": bom, "price_table": price_table},
                "expected": {
                    "project_duration": d_a + d_b + d_d,
                    "critical_path": ["A", "B", "D"],
                    "bom_total": _q2(bom_total),
                },
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    tasks = {t["id"]: t for t in inp["tasks"]}
    es: dict[str, int] = {}
    ef: dict[str, int] = {}
    # Topological forward pass
    remaining = set(tasks)
    while remaining:
        for tid in sorted(remaining):
            deps = tasks[tid]["deps"]
            if all(d in ef for d in deps):
                es[tid] = max((ef[d] for d in deps), default=0)
                ef[tid] = es[tid] + int(tasks[tid]["duration"])
                remaining.remove(tid)
    proj_dur = max(ef.values(), default=0)
    # Backward pass
    succ: dict[str, list[str]] = {tid: [] for tid in tasks}
    for tid, t in tasks.items():
        for d in t["deps"]:
            succ[d].append(tid)
    lf: dict[str, int] = {}
    ls: dict[str, int] = {}
    rem_b = set(tasks)
    while rem_b:
        for tid in sorted(rem_b):
            if all(s in ls for s in succ[tid]):
                lf[tid] = min((ls[s] for s in succ[tid]), default=proj_dur)
                ls[tid] = lf[tid] - int(tasks[tid]["duration"])
                rem_b.remove(tid)
    crit = sorted((tid for tid in tasks if ls[tid] == es[tid]), key=lambda k: (es[k], k))
    bom_total = sum(
        (Decimal(str(row["qty"])) * Decimal(str(inp["price_table"][row["material"]])) for row in inp["bom"]),
        Decimal("0"),
    )
    return {"project_duration": proj_dur, "critical_path": crit, "bom_total": _q2(bom_total)}


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
