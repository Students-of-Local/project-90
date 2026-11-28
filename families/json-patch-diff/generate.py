#!/usr/bin/env python3
"""Deterministic generator for json-patch-diff (RFC 6902; RFC 6901; jsonpatch==1.48)."""
from __future__ import annotations

import copy
import random
import sys
from pathlib import Path
from typing import Any

import jsonpatch

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    build_instance,
    make_sendback_expected,
    normalize_input_key,
)

FAMILY_ID = "json-patch-diff"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc6902"
SOURCE_VERSION = "RFC 6902; RFC 6901; jsonpatch==1.48"
STANDARD_REF = "RFC 6902; RFC 6901"
LICENSE_STR = "MIT (synthetic generator + jsonpatch BSD-3-Clause)"

KEYS_NORMAL = ["name", "status", "count", "enabled", "region", "tier", "limit"]
KEYS_SPECIAL = ["a/b", "m~n", "x~0/y"]
STATUSES = ["active", "paused", "pending", "archived"]
REGIONS = ["us-east", "us-west", "eu-central", "ap-south"]


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(exclude_norm_inputs or set())
    gen_path = Path(__file__)
    inc_target = max(2, round(count * 0.06))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    attempts = 0
    is_sealed = split == "sealed"
    st_list = ["enabled", "draining", "queued", "retired"] if is_sealed else STATUSES
    rg_list = ["ca-central", "eu-west", "ap-north", "sa-east"] if is_sealed else REGIONS
    k_st = "phase" if is_sealed else "status"
    k_lim = "quota" if is_sealed else "limit"
    k_tags = "labels" if is_sealed else "tags"
    k_meta = "cfg" if is_sealed else "meta"
    k_reg = "zone" if is_sealed else "region"
    k_ret = "attempts" if is_sealed else "retries"
    k_own = "group" if is_sealed else "owner"
    tag_pool = ["gamma", "delta", "stage", "r1", "r2", "edge"] if is_sealed else ["alpha", "beta", "prod", "v1", "v2", "core"]
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        before: dict[str, Any] = {
            "seq" if is_sealed else "id": rng.randint(100, 99999),
            k_st: rng.choice(st_list),
            k_lim: rng.randint(10, 500),
            k_tags: rng.sample(tag_pool, rng.choice([2, 3])),
            k_meta: {k_reg: rng.choice(rg_list), k_ret: rng.randint(1, 5)},
        }
        has_special = rng.random() < 0.35
        if has_special:
            sk = rng.choice(["p/q", "u~v", "k~0/m"] if is_sealed else KEYS_SPECIAL)
            before[sk] = rng.randint(1, 20)

        after = copy.deepcopy(before)
        after[k_st] = rng.choice([s for s in st_list if s != before[k_st]])
        if rng.random() < 0.7:
            after[k_lim] = before[k_lim] + rng.randint(5, 100)
        if rng.random() < 0.6:
            after[k_meta][k_ret] = before[k_meta][k_ret] + 1
            after[k_meta][k_own] = f"squad-{rng.randint(1, 9)}" if is_sealed else f"team-{rng.randint(1, 9)}"
        if rng.random() < 0.6:
            after[k_tags].append(f"z{rng.randint(1, 99)}" if is_sealed else f"r{rng.randint(1, 99)}")
        if rng.random() < 0.5 and len(after[k_tags]) > 1:
            after[k_tags].pop(0)
        if has_special:
            for sk in (["p/q", "u~v", "k~0/m"] if is_sealed else KEYS_SPECIAL):
                if sk in after:
                    after[sk] = after[sk] + 10
        if rng.random() < 0.4:
            after.pop(k_lim, None)

        patch = list(jsonpatch.make_patch(before, after))
        if not patch:
            continue
        inp = {"context": f"Config diff #{rng.randint(100, 99999)}", "before": before, "after": after}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        diff = "hard" if has_special else ("medium" if len(patch) >= 4 else "easy")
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
        doc = {"id": cid, "status": "active"}
        if mode == "missing_after":
            inp = {"context": f"Diff #{cid}", "before": doc}
            missing = ["after"]
        elif mode == "missing_before":
            inp = {"context": f"Diff #{cid}", "after": doc}
            missing = ["before"]
        else:
            inp = {"context": f"Diff #{cid} blank"}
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
