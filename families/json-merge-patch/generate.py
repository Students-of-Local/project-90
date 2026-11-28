#!/usr/bin/env python3
"""Deterministic generator for json-merge-patch (RFC 7396)."""
from __future__ import annotations

import copy
import importlib.util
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

_spec = importlib.util.spec_from_file_location("_jmp_chk", Path(__file__).with_name("check.py"))
assert _spec and _spec.loader
_chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_chk)
compute_merge_patch = _chk.compute_merge_patch

FAMILY_ID = "json-merge-patch"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc7396"
SOURCE_VERSION = "RFC 7396 (October 2014)"
STANDARD_REF = "RFC 7396 §2"
LICENSE_STR = "MIT (synthetic generator)"

TIERS = ["free", "starter", "pro", "enterprise"]
MODES = ["sync", "async", "batch", "stream"]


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
        before: dict[str, Any] = {
            "id": rng.randint(100, 99999),
            "tier": rng.choice(TIERS),
            "legacy_flag": True,
            "ports": sorted(rng.sample([80, 443, 8080, 8443, 9000], 2)),
            "settings": {
                "mode": rng.choice(MODES),
                "timeout": rng.choice([10, 30, 60, 120]),
                "debug": rng.choice([True, False]),
            },
        }
        after = copy.deepcopy(before)
        # Note: after never has explicit null values (RFC 7396 cannot express null values in after)
        if rng.random() < 0.7:
            after.pop("legacy_flag")
        after["tier"] = rng.choice([t for t in TIERS if t != before["tier"]])
        if rng.random() < 0.7:
            after["settings"]["timeout"] = before["settings"]["timeout"] + 15
        if rng.random() < 0.5:
            after["settings"].pop("debug")
        if rng.random() < 0.6:
            after["settings"]["region"] = rng.choice(["us", "eu", "ap"])
        if rng.random() < 0.5:
            after["ports"] = [443, rng.choice([8443, 9443])]

        patch = compute_merge_patch(before, after)
        if not patch:
            continue
        inp = {"context": f"PATCH /v1/cfg/{before['id']}", "before": before, "after": after}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        diff = "hard" if ("legacy_flag" not in after and "debug" not in after["settings"]) else "medium"
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=patch,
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
        cid = rng.randint(100, 99999)
        mode = rng.choice(["missing_after", "missing_before", "missing_both"])
        doc = {"id": cid, "tier": "pro"}
        if mode == "missing_after":
            inp = {"context": f"PATCH #{cid}", "before": doc}
            missing = ["after"]
        elif mode == "missing_before":
            inp = {"context": f"PATCH #{cid}", "after": doc}
            missing = ["before"]
        else:
            inp = {"context": f"PATCH #{cid} empty"}
            missing = ["after", "before"]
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
