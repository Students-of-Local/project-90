"""Baseline: tabular/JSON schema and required-field completeness validator (stdlib only)."""
from __future__ import annotations

import random
import re
from typing import Any

BASELINE_ID = "tabular_schema_validate"
SEED = 2026112801
N_INSTANCES = 35
CHECKER_DESC = "Exact match on validity boolean and sorted list of missing/invalid field error codes"
P90_FAMILY_ID = "json-schema-validate-report"

EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    """Build synthetic records forward from ground-truth validity and injected defects."""
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    domains = ["example.com", "example.org", "example.net"]
    for i in range(n):
        rec = {
            "id": f"REC-{1000 + i}",
            "email": f"user{i}@{domains[i % 3]}",
            "amount": round(rng.uniform(10.0, 5000.0), 2),
            "status": rng.choice(["active", "pending", "closed"]),
        }
        expected_errors: list[str] = []
        mode = i % 5
        if mode == 1:
            del rec["email"]
            expected_errors.append("missing:email")
        elif mode == 2:
            rec["email"] = f"bad-email-{i}"
            expected_errors.append("invalid:email")
        elif mode == 3:
            rec["amount"] = -round(rng.uniform(1.0, 99.0), 2)
            expected_errors.append("range:amount")
        elif mode == 4:
            rec["status"] = "unknown_state"
            del rec["id"]
            expected_errors.extend(["invalid:status", "missing:id"])
        expected_errors.sort()
        instances.append(
            {
                "id": f"tsv-{i:03d}",
                "input": {
                    "required": ["id", "email", "amount", "status"],
                    "allowed_status": ["active", "pending", "closed"],
                    "record": rec,
                },
                "expected": {"valid": len(expected_errors) == 0, "errors": expected_errors},
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    rec = inp["record"]
    errors: list[str] = []
    for field in inp["required"]:
        if field not in rec or rec[field] in (None, ""):
            errors.append(f"missing:{field}")
    if "email" in rec and rec["email"] not in (None, ""):
        if not isinstance(rec["email"], str) or not EMAIL_RE.match(rec["email"]):
            errors.append("invalid:email")
    if "amount" in rec and rec["amount"] not in (None, ""):
        if not isinstance(rec["amount"], (int, float)) or rec["amount"] < 0:
            errors.append("range:amount")
    if "status" in rec and rec["status"] not in (None, ""):
        if rec["status"] not in inp["allowed_status"]:
            errors.append("invalid:status")
    errors.sort()
    return {"valid": len(errors) == 0, "errors": errors}


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out.get("valid") == expected["valid"] and sorted(out.get("errors", [])) == expected["errors"]
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
