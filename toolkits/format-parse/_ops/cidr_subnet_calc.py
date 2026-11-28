#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for cidr-subnet-calc."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402
import ipaddress

REQUIRED_INPUTS = ["cidr", "ip_version"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    net = ipaddress.ip_network(str(case_input["cidr"]).strip(), strict=False)
    num = int(net.num_addresses)
    if net.version == 4:
        if net.prefixlen == 32:
            out = {"network": str(net.network_address), "broadcast": None, "first_host": str(net.network_address), "last_host": str(net.network_address), "num_addresses": 1}
        elif net.prefixlen == 31:
            out = {"network": str(net.network_address), "broadcast": None, "first_host": str(net.network_address), "last_host": str(net.broadcast_address), "num_addresses": 2}
        else:
            out = {"network": str(net.network_address), "broadcast": str(net.broadcast_address), "first_host": str(net.network_address + 1), "last_host": str(net.broadcast_address - 1), "num_addresses": num}
    else:
        out = {"network": str(net.network_address), "broadcast": None, "first_host": str(net.network_address), "last_host": str(net.network_address + num - 1), "num_addresses": num}
    return json.dumps(out, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
