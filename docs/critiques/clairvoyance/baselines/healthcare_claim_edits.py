"""Baseline: CMS NPI Luhn validation, FDA 10-to-11 NDC normalization, and Rx interaction lookup (stdlib only)."""
from __future__ import annotations

import random
from typing import Any

BASELINE_ID = "healthcare_claim_edits"
SEED = 2026112815
N_INSTANCES = 35
CHECKER_DESC = "Exact match on NPI validity, 11-digit 5-4-2 NDC, and drug-interaction alert list"
P90_FAMILY_ID = "npi-check-digit"


def _npi_check_digit(base9: str) -> str:
    # CMS NPI Luhn with constant prefix 80840 (per CMS NPI Standard)
    digits = [int(c) for c in ("80840" + base9)]
    total = 0
    for idx, d in enumerate(reversed(digits)):
        if idx % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - (total % 10)) % 10)


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    interaction_pairs = {("warfarin", "aspirin"): "major_bleed_risk", ("simvastatin", "clarithromycin"): "myopathy_risk"}
    for i in range(n):
        base9 = str(rng.randint(100000000, 199999999))
        good_cd = _npi_check_digit(base9)
        valid_npi = i % 3 != 0
        npi = base9 + (good_cd if valid_npi else str((int(good_cd) + 1) % 10))
        # Generate valid 10-digit NDC in 4-4-2, 5-3-2, or 5-4-1 format forward from 5-4-2 target
        fmt = i % 3
        p1, p2, p3 = rng.randint(100, 9999), rng.randint(10, 999), rng.randint(1, 9)
        if fmt == 0:  # 4-4-2
            ndc10 = f"{p1:04d}-{p2:04d}-{p3:02d}"
            ndc11 = f"0{p1:04d}{p2:04d}{p3:02d}"
        elif fmt == 1:  # 5-3-2
            p1_5 = rng.randint(10000, 99999)
            ndc10 = f"{p1_5:05d}-{p2:03d}-{p3:02d}"
            ndc11 = f"{p1_5:05d}0{p2:03d}{p3:02d}"
        else:  # 5-4-1
            p1_5 = rng.randint(10000, 99999)
            ndc10 = f"{p1_5:05d}-{p2:04d}-{p3:01d}"
            ndc11 = f"{p1_5:05d}{p2:04d}0{p3:01d}"
        meds = ["metformin", "lisinopril"]
        alerts: list[str] = []
        if i % 4 == 0:
            meds.extend(["warfarin", "aspirin"])
            alerts.append("major_bleed_risk")
        instances.append(
            {
                "id": f"hc-{i:03d}",
                "input": {
                    "npi": npi,
                    "ndc10": ndc10,
                    "medications": meds,
                    "interaction_table": [
                        {"drug_a": a, "drug_b": b, "alert": code} for (a, b), code in interaction_pairs.items()
                    ],
                },
                "expected": {"npi_valid": valid_npi, "ndc11": ndc11, "interactions": sorted(alerts)},
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    npi = str(inp["npi"]).strip()
    npi_ok = len(npi) == 10 and npi.isdigit() and npi[-1] == _npi_check_digit(npi[:9])
    a, b, c = inp["ndc10"].strip().split("-")
    if (len(a), len(b), len(c)) == (4, 4, 2):
        ndc11 = f"0{a}{b}{c}"
    elif (len(a), len(b), len(c)) == (5, 3, 2):
        ndc11 = f"{a}0{b}{c}"
    elif (len(a), len(b), len(c)) == (5, 4, 1):
        ndc11 = f"{a}{b}0{c}"
    else:
        ndc11 = ""
    med_set = {m.lower() for m in inp["medications"]}
    alerts = sorted(
        row["alert"]
        for row in inp["interaction_table"]
        if row["drug_a"].lower() in med_set and row["drug_b"].lower() in med_set
    )
    return {"npi_valid": npi_ok, "ndc11": ndc11, "interactions": alerts}


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
