#!/usr/bin/env python3
"""Deterministic generator for lei-validate-extract (REAL GLEIF CC0-1.0 LEIs + corrupted)."""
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

FAMILY_ID = "lei-validate-extract"
SOURCE_URL = "https://api.gleif.org/api/v1/lei-records"
SOURCE_VERSION = "ISO 17442-1:2020; GLEIF Golden Copy 2026-11-28T00:00:00Z"
STANDARD_REF = "ISO 17442-1:2020; ISO/IEC 7064 MOD 97-10"
LICENSE_STR = "CC0-1.0 (GLEIF LEI Data Terms of Use)"

LABELS = ["KYC", "Onboarding", "Counterparty", "EMIR", "MiFID", "Trade"]


def _lei_valid(lei: str) -> bool:
    exp = "".join(str(ord(c) - 55) if c.isalpha() else c for c in lei)
    return int(exp) % 97 == 1


def _load_records(split: str) -> list[dict[str, Any]]:
    if split == "sealed":
        p = get_sealed_pools_dir() / "gleif-leis-sealed.json"
        return json.loads(p.read_text(encoding="utf-8"))["records"]
    p = DATA_DIR / "gleif-leis-public.json"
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
    inc_target = max(2, round(count * 0.06))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    pool = list(_load_records(split))
    rng.shuffle(pool)

    for rec in pool:
        if len(rows) >= complete_target:
            break
        lei = rec["lei"].upper()
        name = rec["name"]
        jur = rec.get("jurisdiction", "")
        corrupt = rng.random() < 0.30
        if corrupt:
            old_cd = int(lei[-2:])
            new_cd = (old_cd + rng.randint(1, 95)) % 97
            if new_cd == old_cd:
                new_cd = (new_cd + 1) % 97
            shown_lei = f"{lei[:-2]}{new_cd:02d}"
            valid = _lei_valid(shown_lei)
            diff = "medium"
        else:
            shown_lei = lei
            valid = _lei_valid(shown_lei)
            if not valid:
                continue
            diff = "easy"
        shown_text = shown_lei.lower() if rng.random() < 0.25 else shown_lei
        tag = f"{rng.choice(LABELS)} #{rng.randint(1000, 99999)}"
        text = f"{tag}: {name} ({jur}) LEI {shown_text}"
        inp = {"context": text, "counterparty_text": text, "validation_mode": "iso17442_mod97"}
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
                expected={"lei": shown_lei, "valid": valid},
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
        tag = f"{rng.choice(LABELS)} #{rng.randint(1000, 99999)}"
        mode = rng.choice(["missing_text", "missing_mode", "missing_both"])
        if mode == "missing_text":
            inp = {"context": f"{tag}: pending", "validation_mode": "iso17442_mod97"}
            missing = ["counterparty_text"]
        elif mode == "missing_mode":
            rec = rng.choice(pool)
            txt = f"{tag}: {rec['name']} LEI {rec['lei']}"
            inp = {"context": txt, "counterparty_text": txt}
            missing = ["validation_mode"]
        else:
            inp = {"context": f"{tag}: blank"}
            missing = ["counterparty_text", "validation_mode"]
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
