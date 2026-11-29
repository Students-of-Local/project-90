#!/usr/bin/env python3
"""Deterministic generator for ndc-10-to-11 (REAL FDA openFDA NDC Directory records, CC0/Public Domain)."""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    DATA_DIR,
    build_instance,
    get_sealed_pools_dir,
    make_sendback_expected,
    normalize_input_key,
)

FAMILY_ID = "ndc-10-to-11"
SOURCE_URL = "https://api.fda.gov/drug/ndc.json"
SOURCE_VERSION = "FDA NDC Directory via openFDA (last_updated 2026-11-27); 12-digit rule FR 2026-04368 eff. 2033-03-07"
STANDARD_REF = "FDA Format of the National Drug Code (5-4-2)"
LICENSE_STR = "CC0-1.0 / U.S. Government Public Domain (open.fda.gov/license)"

TAGS = ["Rx", "EDI-837", "Formulary", "Dispense", "NCPDP", "PBM"]


def _to_11(ndc10: str) -> str:
    p = ndc10.split("-")
    lens = tuple(len(x) for x in p)
    if lens == (4, 4, 2):
        return f"0{p[0]}-{p[1]}-{p[2]}"
    if lens == (5, 3, 2):
        return f"{p[0]}-0{p[1]}-{p[2]}"
    if lens == (5, 4, 1):
        return f"{p[0]}-{p[1]}-0{p[2]}"
    raise ValueError(f"Bad NDC10: {ndc10}")


def _load_records(split: str) -> list[dict[str, Any]]:
    if split == "sealed":
        p = get_sealed_pools_dir() / "fda-ndc-sealed.json"
        return json.loads(p.read_text(encoding="utf-8"))["records"]
    p = DATA_DIR / "fda-ndc-public.json"
    recs = json.loads(p.read_text(encoding="utf-8"))["records"]
    return recs[:40] if split == "dev" else recs[40:]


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

    pool = list(_load_records(split))
    rng.shuffle(pool)

    for rec in pool:
        if len(rows) >= complete_target:
            break
        ndc10 = rec["ndc10"]
        exp = _to_11(ndc10)
        seg = "-".join(str(len(x)) for x in ndc10.split("-"))
        ref = f"{rng.choice(TAGS)} #{rng.randint(1000, 99999)}"
        name = rec.get("name", "Drug")[:40]
        inp = {
            "context": f"{ref}: {name} NDC {ndc10}",
            "hyphenated_ndc10": ndc10,
            "output_format": "5-4-2",
        }
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        diff = "hard" if seg == "5-4-1" else ("medium" if seg == "5-3-2" else "easy")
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
                kind="real",
            )
        )

    inc_added = 0
    attempts = 0
    while inc_added < inc_target and attempts < count * 20:
        attempts += 1
        ref = f"{rng.choice(TAGS)} #{rng.randint(1000, 99999)}"
        mode = rng.choice(["unhyphenated_missing_seg", "missing_fmt", "missing_both"])
        if mode == "unhyphenated_missing_seg":
            raw10 = "".join(str(rng.randint(0, 9)) for _ in range(10))
            inp = {"context": f"{ref}: unhyphenated {raw10}", "output_format": "5-4-2"}
            missing = ["hyphenated_ndc10"]
        elif mode == "missing_fmt":
            rec = rng.choice(pool)
            inp = {"context": f"{ref}: NDC {rec['ndc10']}", "hyphenated_ndc10": rec["ndc10"]}
            missing = ["output_format"]
        else:
            inp = {"context": f"{ref}: blank"}
            missing = ["hyphenated_ndc10", "output_format"]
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
                kind="real",
            )
        )

    rng.shuffle(rows)
    for i, r in enumerate(rows, start=1):
        r["id"] = f"{FAMILY_ID}-{split}-{i:04d}"
    return rows
