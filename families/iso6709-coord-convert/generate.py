#!/usr/bin/env python3
"""Deterministic generator for iso6709-coord-convert (ISO 6709:2022 decimal degrees, 6 dp)."""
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

FAMILY_ID = "iso6709-coord-convert"
SOURCE_URL = "https://www.iso.org/standard/75147.html"
SOURCE_VERSION = "ISO 6709:2022 (decimal degrees output, 6 dp)"
STANDARD_REF = "ISO 6709:2022"
LICENSE_STR = "MIT (synthetic generator)"

SITES = ["Site", "Tower", "Buoy", "Station", "Depot", "Waypoint", "Survey"]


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
        lat_h = rng.choice(["N", "S"])
        lon_h = rng.choice(["E", "W"])
        lat_d = rng.randint(0, 89)
        lon_d = rng.randint(0, 179)
        style = rng.choice(["dms_prime", "dms_ascii", "ddm", "dms_dec_sec"])
        if style == "ddm":
            lat_m = round(rng.uniform(0.01, 59.98), 3)
            lon_m = round(rng.uniform(0.01, 59.98), 3)
            lat_val = lat_d + lat_m / 60.0
            lon_val = lon_d + lon_m / 60.0
            raw = f"{lat_d}°{lat_m:.3f}′{lat_h} {lon_d}°{lon_m:.3f}′{lon_h}"
            diff = "medium"
        elif style == "dms_dec_sec":
            lat_m, lon_m = rng.randint(0, 59), rng.randint(0, 59)
            lat_s = round(rng.uniform(0.0, 59.9), 1)
            lon_s = round(rng.uniform(0.0, 59.9), 1)
            lat_val = lat_d + lat_m / 60.0 + lat_s / 3600.0
            lon_val = lon_d + lon_m / 60.0 + lon_s / 3600.0
            raw = f"{lat_d}° {lat_m}′ {lat_s:.1f}″ {lat_h}, {lon_d}° {lon_m}′ {lon_s:.1f}″ {lon_h}"
            diff = "hard"
        else:
            lat_m, lon_m = rng.randint(0, 59), rng.randint(0, 59)
            lat_s, lon_s = rng.randint(0, 59), rng.randint(0, 59)
            lat_val = lat_d + lat_m / 60.0 + lat_s / 3600.0
            lon_val = lon_d + lon_m / 60.0 + lon_s / 3600.0
            if style == "dms_prime":
                raw = f"{lat_d}°{lat_m:02d}′{lat_s:02d}″{lat_h} {lon_d}°{lon_m:02d}′{lon_s:02d}″{lon_h}"
            else:
                raw = f"{lat_d}d {lat_m}' {lat_s}\" {lat_h}, {lon_d}d {lon_m}' {lon_s}\" {lon_h}"
            diff = "easy"

        lat_out = round(-lat_val if lat_h == "S" else lat_val, 6)
        lon_out = round(-lon_val if lon_h == "W" else lon_val, 6)
        tag = f"{rng.choice(SITES)}-{rng.randint(100, 99999)}"
        inp = {"context": f"{tag} GPS {raw}", "coord_text": raw, "precision_dp": 6}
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
                expected={"lat": lat_out, "lon": lon_out},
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
        tag = f"{rng.choice(SITES)}-{rng.randint(100, 99999)}"
        mode = rng.choice(["missing_coord", "missing_prec", "missing_both"])
        if mode == "missing_coord":
            inp = {"context": f"{tag} GPS fix lost", "precision_dp": 6}
            missing = ["coord_text"]
        elif mode == "missing_prec":
            raw = f"{rng.randint(1,80)}°{rng.randint(0,59):02d}′{rng.randint(0,59):02d}″N {rng.randint(1,170)}°{rng.randint(0,59):02d}′{rng.randint(0,59):02d}″W"
            inp = {"context": f"{tag} GPS {raw}", "coord_text": raw}
            missing = ["precision_dp"]
        else:
            inp = {"context": f"{tag} blank"}
            missing = ["coord_text", "precision_dp"]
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
