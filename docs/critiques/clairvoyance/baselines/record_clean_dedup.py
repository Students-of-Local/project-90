"""Baseline: structured record cleanup and exact composite-key deduplication (stdlib only)."""
from __future__ import annotations

import random
from typing import Any

BASELINE_ID = "record_clean_dedup"
SEED = 2026112802
N_INSTANCES = 35
CHECKER_DESC = "Exact match on canonicalized deduplicated records and duplicate count"
P90_FAMILY_ID = None


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    domains = ["example.com", "example.org", "example.net"]
    for i in range(n):
        unique_cnt = rng.randint(4, 8)
        clean_rows: list[dict[str, Any]] = []
        raw_rows: list[dict[str, Any]] = []
        for j in range(unique_cnt):
            email = f"acct{i}_{j}@{domains[(i + j) % 3]}"
            amt = round(rng.uniform(5.0, 950.0), 2)
            key = f"K-{i:02d}-{j:02d}"
            clean = {"key": key, "email": email, "amount": amt}
            clean_rows.append(clean)
            raw_rows.append(
                {
                    "key": f"  {key.lower()} ",
                    "email": f" {email.upper()}  ",
                    "amount": f" {amt:.2f} ",
                }
            )
        dup_cnt = rng.randint(1, 3)
        for d in range(dup_cnt):
            src = clean_rows[d % len(clean_rows)]
            raw_rows.append(
                {
                    "key": f" {src['key']} ",
                    "email": src["email"].upper(),
                    "amount": str(src["amount"]),
                }
            )
        rng.shuffle(raw_rows)
        clean_rows.sort(key=lambda r: r["key"])
        instances.append(
            {
                "id": f"rcd-{i:03d}",
                "input": {"rows": raw_rows},
                "expected": {"records": clean_rows, "duplicate_count": dup_cnt},
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    seen: dict[str, dict[str, Any]] = {}
    dups = 0
    for r in inp["rows"]:
        key = str(r["key"]).strip().upper()
        email = str(r["email"]).strip().lower()
        amt = round(float(str(r["amount"]).strip()), 2)
        if key in seen:
            dups += 1
        else:
            seen[key] = {"key": key, "email": email, "amount": amt}
    records = sorted(seen.values(), key=lambda x: x["key"])
    return {"records": records, "duplicate_count": dups}


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
