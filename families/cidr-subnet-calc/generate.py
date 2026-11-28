#!/usr/bin/env python3
"""Deterministic generator for cidr-subnet-calc (RFC 4632, RFC 4291, RFC 3021)."""
from __future__ import annotations

import importlib.util
import ipaddress
import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    build_instance,
    make_sendback_expected,
    normalize_input_key,
)

_spec = importlib.util.spec_from_file_location("_cidr_chk", Path(__file__).with_name("check.py"))
assert _spec and _spec.loader
_chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_chk)
calc_cidr = _chk.calc_cidr

FAMILY_ID = "cidr-subnet-calc"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc4632"
SOURCE_VERSION = "RFC 4632 (IPv4 CIDR); RFC 3021 (/31); RFC 4291 (IPv6)"
STANDARD_REF = "RFC 4632; RFC 3021; RFC 4291"
LICENSE_STR = "MIT (synthetic generator)"

VLANS = ["VLAN", "VPC", "Subnet", "Route", "Pool", "ACL"]


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(exclude_norm_inputs or set())
    gen_path = Path(__file__)
    inc_target = max(2, round(count * 0.08))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    attempts = 0
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        kind = rng.choices(["v4_norm", "v4_31", "v4_32", "v6"], weights=[60, 12, 8, 20])[0]
        if kind == "v6":
            plen = rng.choice([64, 96, 112, 120, 124, 126, 128])
            # RFC 3849 documentation prefix 2001:db8::/32
            addr_int = (0x20010DB8 << 96) | rng.getrandbits(96)
            addr = ipaddress.IPv6Address(addr_int)
            cidr = f"{addr}/{plen}"
            ip_ver = "ipv6"
            diff = "hard"
        else:
            # RFC 1918 private ranges
            base = rng.choice([(10, rng.randint(0, 255)), (172, rng.randint(16, 31)), (192, 168)])
            octs = [base[0], base[1], rng.randint(0, 255), rng.randint(0, 255)]
            if kind == "v4_31":
                plen = 31
                diff = "hard"
            elif kind == "v4_32":
                plen = 32
                diff = "medium"
            else:
                plen = rng.choice([16, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30])
                diff = "medium" if plen not in (16, 24) else "easy"
            cidr = f"{octs[0]}.{octs[1]}.{octs[2]}.{octs[3]}/{plen}"
            ip_ver = "ipv4"

        exp = calc_cidr(cidr)
        tag = f"{rng.choice(VLANS)}-{rng.randint(10, 9999)}"
        inp = {"context": f"{tag} prefix {cidr}", "cidr": cidr, "ip_version": ip_ver}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=exp,
                incomplete=False,
                difficulty=diff,
                standard_ref=STANDARD_REF,
                generator_path=gen_path,
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )

    inc_added = 0
    attempts = 0
    while inc_added < inc_target and attempts < count * 20:
        attempts += 1
        tag = f"{rng.choice(VLANS)}-{rng.randint(10, 9999)}"
        mode = rng.choice(["missing_cidr", "missing_ver", "missing_both"])
        if mode == "missing_cidr":
            inp = {"context": f"{tag} prefix TBD", "ip_version": "ipv4"}
            missing = ["cidr"]
        elif mode == "missing_ver":
            cidr = f"10.{rng.randint(0,255)}.{rng.randint(0,255)}.{rng.randint(1,254)}/24"
            inp = {"context": f"{tag} prefix {cidr}", "cidr": cidr}
            missing = ["ip_version"]
        else:
            inp = {"context": f"{tag} blank"}
            missing = ["cidr", "ip_version"]
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        inc_added += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=make_sendback_expected(missing),
                incomplete=True,
                difficulty="hard",
                standard_ref=STANDARD_REF,
                generator_path=gen_path,
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )

    rng.shuffle(rows)
    for i, r in enumerate(rows, start=1):
        r["id"] = f"{FAMILY_ID}-{split}-{i:04d}"
    return rows
