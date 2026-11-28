"""Baseline: SemVer document version sorting and retention-schedule expiry checker (stdlib only)."""
from __future__ import annotations

import random
from datetime import date
from typing import Any

BASELINE_ID = "version_retention_index"
SEED = 2026112806
N_INSTANCES = 35
CHECKER_DESC = "Exact match on SemVer-sorted document versions and expired retention IDs"
P90_FAMILY_ID = "semver-precedence-sort"


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    as_of = date(2026, 11, 28)
    for i in range(n):
        tuples = sorted({(rng.randint(0, 4), rng.randint(0, 9), rng.randint(0, 15)) for _ in range(6)})
        expected_versions = [f"{a}.{b}.{c}" for a, b, c in tuples]
        shuffled = list(expected_versions)
        rng.shuffle(shuffled)
        records = []
        expired_ids = []
        for idx, v in enumerate(shuffled):
            created_year = rng.randint(2016, 2025)
            retain_years = rng.choice([3, 5, 7])
            rid = f"DOC-{i:02d}-{idx:02d}"
            created = date(created_year, 6, 15)
            expiry = date(created_year + retain_years, 6, 15)
            if expiry < as_of:
                expired_ids.append(rid)
            records.append(
                {
                    "id": rid,
                    "version": v,
                    "created_date": created.isoformat(),
                    "retain_years": retain_years,
                }
            )
        expired_ids.sort()
        instances.append(
            {
                "id": f"vri-{i:03d}",
                "input": {"as_of": as_of.isoformat(), "records": records},
                "expected": {"sorted_versions": expected_versions, "expired_ids": expired_ids},
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    as_of = date.fromisoformat(inp["as_of"])
    versions = sorted(
        (r["version"] for r in inp["records"]),
        key=lambda v: tuple(int(p) for p in v.split(".")),
    )
    expired = []
    for r in inp["records"]:
        c = date.fromisoformat(r["created_date"])
        exp = date(c.year + int(r["retain_years"]), c.month, c.day)
        if exp < as_of:
            expired.append(r["id"])
    expired.sort()
    return {"sorted_versions": versions, "expired_ids": expired}


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
