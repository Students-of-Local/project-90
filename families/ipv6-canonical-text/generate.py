#!/usr/bin/env python3
"""Deterministic generator for ipv6-canonical-text (RFC 5952 §4)."""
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

_spec = importlib.util.spec_from_file_location("_ipv6_chk", Path(__file__).with_name("check.py"))
assert _spec and _spec.loader
_chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_chk)
rfc5952_canonical = _chk.rfc5952_canonical

FAMILY_ID = "ipv6-canonical-text"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc5952"
SOURCE_VERSION = "RFC 5952 §4–§5 (August 2010)"
STANDARD_REF = "RFC 5952 §4"
LICENSE_STR = "MIT (synthetic generator)"

NODES = ["edge", "gw", "bgp", "fw", "dns", "lb"]


def _messy_ipv6(rng: random.Random, groups: list[int]) -> str:
    style = rng.choice(["full_upper", "full_lower", "padded_zero", "wrong_short", "ipv4_mapped"])
    if style == "full_upper":
        return ":".join(f"{g:04X}" for g in groups)
    if style == "full_lower":
        return ":".join(f"{g:04x}" for g in groups)
    if style == "padded_zero":
        return ":".join(f"{g:04X}" if rng.random() < 0.6 else f"{g:x}" for g in groups)
    # Non-canonical compression (compress single zero or second tie)
    for i, g in enumerate(groups):
        if g == 0:
            left = ":".join(f"{x:04X}" for x in groups[:i])
            right = ":".join(f"{x:x}" for x in groups[i + 1 :])
            return f"{left}::{right}"
    return ":".join(f"{g:04X}" for g in groups)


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
        kind = rng.choices(["single_zero", "tie_zeros", "longest_run", "ipv4_mapped", "general", "invalid"], weights=[20, 20, 20, 10, 20, 10])[0]
        if kind == "invalid":
            bad = rng.choice([
                f"2001:db8::1::{rng.randint(1, 99):x}",
                f"2001:db8:1:2:3:4:5:6:{rng.randint(1, 99):x}",
                f"2001:db8::gggg:{rng.randint(1, 99):x}",
                f"2001:0db8:12345::{rng.randint(1, 99):x}",
            ])
            shown = bad
            exp = {"canonical": None, "valid": False}
            diff = "medium"
        else:
            if kind == "single_zero":
                g = [0x2001, 0x0DB8, rng.randint(1, 0xFFFF), rng.randint(1, 0xFFFF), rng.randint(1, 0xFFFF), rng.randint(1, 0xFFFF), rng.randint(1, 0xFFFF), rng.randint(1, 0xFFFF)]
                g[rng.randint(2, 6)] = 0
                diff = "hard"
            elif kind == "tie_zeros":
                g = [0x2001, 0x0DB8, 0, 0, rng.randint(1, 0xFFFF), 0, 0, rng.randint(1, 0xFFFF)]
                diff = "hard"
            elif kind == "longest_run":
                g = [0x2001, 0, 0, rng.randint(1, 0xFFFF), 0, 0, 0, rng.randint(1, 0xFFFF)]
                diff = "hard"
            elif kind == "ipv4_mapped":
                a, b, c, d = 192, 0, 2, rng.randint(1, 254)
                g = [0, 0, 0, 0, 0, 0xFFFF, (a << 8) | b, (c << 8) | d]
                diff = "hard"
            else:
                g = [0x2001, 0x0DB8] + [0 if rng.random() < 0.35 else rng.randint(1, 0xFFFF) for _ in range(6)]
                diff = "easy"
            shown = _messy_ipv6(rng, g)
            canon = rfc5952_canonical(shown)
            if canon is None:
                continue
            exp = {"canonical": canon, "valid": True}

        host = f"{rng.choice(NODES)}-{rng.randint(1, 999)}"
        inp = {"context": f"{host} peer {shown}", "ipv6_text": shown, "format_profile": "rfc5952"}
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
        host = f"{rng.choice(NODES)}-{rng.randint(1, 999)}"
        mode = rng.choice(["missing_ip", "missing_profile", "missing_both"])
        if mode == "missing_ip":
            inp = {"context": f"{host} peer missing", "format_profile": "rfc5952"}
            missing = ["ipv6_text"]
        elif mode == "missing_profile":
            addr = f"2001:0DB8:0000:0000:0000:0000:0000:{rng.randint(1, 9999):04X}"
            inp = {"context": f"{host} peer {addr}", "ipv6_text": addr}
            missing = ["format_profile"]
        else:
            inp = {"context": f"{host} blank"}
            missing = ["format_profile", "ipv6_text"]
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
