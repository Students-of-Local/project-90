#!/usr/bin/env python3
"""Deterministic checker for cidr-subnet-calc (RFC 4632, RFC 4291, RFC 3021)."""
from __future__ import annotations

import ipaddress
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_json_object_keys,
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
    parse_abstain,
)

REQUIRED_INPUTS = ["cidr", "ip_version"]


def calc_cidr(cidr_str: str) -> dict[str, Any]:
    net = ipaddress.ip_network(cidr_str.strip(), strict=False)
    num = int(net.num_addresses)
    if net.version == 4:
        if net.prefixlen == 32:
            return {
                "network": str(net.network_address),
                "broadcast": None,
                "first_host": str(net.network_address),
                "last_host": str(net.network_address),
                "num_addresses": 1,
            }
        if net.prefixlen == 31:
            # RFC 3021 point-to-point link: no broadcast address; both addresses are usable hosts
            return {
                "network": str(net.network_address),
                "broadcast": None,
                "first_host": str(net.network_address),
                "last_host": str(net.broadcast_address),
                "num_addresses": 2,
            }
        return {
            "network": str(net.network_address),
            "broadcast": str(net.broadcast_address),
            "first_host": str(net.network_address + 1),
            "last_host": str(net.broadcast_address - 1),
            "num_addresses": num,
        }
    # IPv6 (RFC 4291): no broadcast address
    last_addr = net.network_address + (num - 1)
    return {
        "network": str(net.network_address),
        "broadcast": None,
        "first_host": str(net.network_address),
        "last_host": str(last_addr),
        "num_addresses": num,
    }


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    req = {"network", "broadcast", "first_host", "last_host", "num_addresses"}
    obj, errs = check_json_object_keys(output, req)
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    for k in ("network", "first_host", "last_host"):
        if not isinstance(obj[k], str):
            fixes.append(f"FIX: '{k}' must be an IP address string.")
        else:
            try:
                ipaddress.ip_address(obj[k])
            except ValueError:
                fixes.append(f"FIX: '{k}' is not a valid IP address: {obj[k]!r}.")
    if obj["broadcast"] is not None:
        if not isinstance(obj["broadcast"], str):
            fixes.append("FIX: 'broadcast' must be an IP address string or null.")
        else:
            try:
                ipaddress.ip_address(obj["broadcast"])
            except ValueError:
                fixes.append(f"FIX: 'broadcast' is not a valid IP address: {obj['broadcast']!r}.")
    n = obj["num_addresses"]
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
        fixes.append("FIX: 'num_addresses' must be a positive integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    req = {"network", "broadcast", "first_host", "last_host", "num_addresses"}
    obj, _ = check_json_object_keys(output, req)
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
