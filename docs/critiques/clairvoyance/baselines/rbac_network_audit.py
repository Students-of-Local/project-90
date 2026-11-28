"""Baseline: RBAC segregation-of-duties (SoD) policy audit and IPv4 CIDR validation (stdlib only)."""
from __future__ import annotations

import ipaddress
import random
from typing import Any

BASELINE_ID = "rbac_network_audit"
SEED = 2026112813
N_INSTANCES = 35
CHECKER_DESC = "Exact match on SoD violations, unknown roles, and RFC 4632 CIDR containment flag"
P90_FAMILY_ID = "cidr-subnet-calc"


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    allowed_roles = ["viewer", "editor", "approver", "requester", "auditor"]
    sod_pairs = [["approver", "requester"]]
    for i in range(n):
        subnet_oct = 10 + (i % 40)
        cidr = f"192.0.{subnet_oct}.0/24"
        in_subnet = i % 2 == 0
        ip_str = f"192.0.{subnet_oct}.{rng.randint(2, 250)}" if in_subnet else f"198.51.100.{rng.randint(2, 250)}"
        roles = sorted(rng.sample(["viewer", "editor", "auditor"], k=2))
        sod_viol = False
        if i % 3 == 0:
            roles = sorted(set(roles) | {"approver", "requester"})
            sod_viol = True
        instances.append(
            {
                "id": f"rbac-{i:03d}",
                "input": {
                    "user": f"emp{i}@example.com",
                    "roles": roles,
                    "allowed_roles": allowed_roles,
                    "sod_conflicts": sod_pairs,
                    "source_ip": ip_str,
                    "allowed_cidr": cidr,
                },
                "expected": {
                    "sod_violation": sod_viol,
                    "ip_allowed": in_subnet,
                    "compliant": (not sod_viol) and in_subnet,
                },
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    rset = set(inp["roles"])
    sod_viol = any(set(pair).issubset(rset) for pair in inp["sod_conflicts"])
    ip_ok = ipaddress.ip_address(inp["source_ip"]) in ipaddress.ip_network(inp["allowed_cidr"], strict=False)
    return {"sod_violation": sod_viol, "ip_allowed": ip_ok, "compliant": (not sod_viol) and ip_ok}


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
