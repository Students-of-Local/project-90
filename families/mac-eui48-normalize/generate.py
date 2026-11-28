#!/usr/bin/env python3
"""Deterministic generator for mac-eui48-normalize (IEEE Std 802 EUI-48)."""
from __future__ import annotations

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

FAMILY_ID = "mac-eui48-normalize"
SOURCE_URL = "https://standards.ieee.org/wp-content/uploads/import/documents/tutorials/eui.pdf"
SOURCE_VERSION = "IEEE Std 802; IEEE RA Guidelines for EUI/OUI/CID"
STANDARD_REF = "IEEE Std 802 EUI-48"
LICENSE_STR = "MIT (synthetic generator)"

SWITCHES = ["sw-core", "ap-floor", "eth", "vlan", "arp", "dhcp"]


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
        octs = [rng.randint(0, 255) for _ in range(6)]
        # Ensure balanced coverage of I/G and U/L bits
        bits = rng.choice([0, 1, 2, 3])
        octs[0] = (octs[0] & 0xFC) | bits
        hexes = [f"{b:02x}" for b in octs]
        canon = ":".join(hexes)
        style = rng.choice(["cisco", "windows", "linux_upper", "bare", "cisco_upper"])
        if style == "cisco":
            shown = f"{hexes[0]}{hexes[1]}.{hexes[2]}{hexes[3]}.{hexes[4]}{hexes[5]}"
            diff = "medium"
        elif style == "cisco_upper":
            shown = f"{hexes[0]}{hexes[1]}.{hexes[2]}{hexes[3]}.{hexes[4]}{hexes[5]}".upper()
            diff = "medium"
        elif style == "windows":
            shown = "-".join(hexes).upper()
            diff = "easy"
        elif style == "linux_upper":
            shown = ":".join(hexes).upper()
            diff = "easy"
        else:
            shown = "".join(hexes).upper()
            diff = "hard"

        host = f"{rng.choice(SWITCHES)}{rng.randint(1, 99)}"
        inp = {"context": f"{host} hwaddr {shown}", "mac_text": shown, "canonical_style": "colon_lower"}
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
                expected={
                    "canonical": canon,
                    "multicast": bool(octs[0] & 0x01),
                    "locally_administered": bool(octs[0] & 0x02),
                },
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
        host = f"{rng.choice(SWITCHES)}{rng.randint(1, 99)}"
        mode = rng.choice(["missing_mac", "missing_style", "missing_both"])
        if mode == "missing_mac":
            inp = {"context": f"{host} hwaddr (incomplete)", "canonical_style": "colon_lower"}
            missing = ["mac_text"]
        elif mode == "missing_style":
            mac = ":".join(f"{rng.randint(0, 255):02X}" for _ in range(6))
            inp = {"context": f"{host} hwaddr {mac}", "mac_text": mac}
            missing = ["canonical_style"]
        else:
            inp = {"context": f"{host} blank"}
            missing = ["canonical_style", "mac_text"]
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
