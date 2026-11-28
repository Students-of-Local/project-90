"""Baseline: deterministic numeric outlier and threshold anomaly detector (stdlib only)."""
from __future__ import annotations

import math
import random
import statistics
from typing import Any

BASELINE_ID = "numeric_anomaly_detect"
SEED = 2026112803
N_INSTANCES = 35
CHECKER_DESC = "Exact set match on flagged anomaly record IDs under |z| >= threshold rule"
P90_FAMILY_ID = None


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    for i in range(n):
        # Construct 14 calibrated inliers spanning [base_mean-2, base_mean+2] (MAD ~1.1) and 0..2 clear outliers (>50 sigma)
        base_mean = rng.uniform(80.0, 200.0)
        offsets = [-2.0 + (4.0 * j / 13.0) for j in range(14)]
        rows = [
            {"id": f"N-{i:02d}-{j:02d}", "value": round(base_mean + offsets[j] + rng.uniform(-0.15, 0.15), 2)}
            for j in range(14)
        ]
        n_outliers = i % 3
        expected_ids: list[str] = []
        for k in range(n_outliers):
            oid = f"N-{i:02d}-OUT-{k}"
            sign = 1 if (i + k) % 2 == 0 else -1
            rows.append({"id": oid, "value": round(base_mean + sign * rng.uniform(120.0, 180.0), 2)})
            expected_ids.append(oid)
        rng.shuffle(rows)
        expected_ids.sort()
        instances.append(
            {
                "id": f"nad-{i:03d}",
                "input": {"z_threshold": 3.5, "rows": rows},
                "expected": {"anomaly_ids": expected_ids},
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    rows = inp["rows"]
    vals = [float(r["value"]) for r in rows]
    med = statistics.median(vals)
    abs_devs = [abs(v - med) for v in vals]
    mad = statistics.median(abs_devs) or 1e-9
    # Robust modified z-score (Iglewicz & Hoaglin 0.6745)
    thr = float(inp["z_threshold"])
    flagged = sorted(
        r["id"] for r in rows if abs(0.6745 * (float(r["value"]) - med) / mad) >= thr
    )
    return {"anomaly_ids": flagged}


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = sorted(out.get("anomaly_ids", [])) == expected["anomaly_ids"]
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
