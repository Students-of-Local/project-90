#!/usr/bin/env python3
"""Deterministic generator for css-color-convert (CSS Color Module Level 4, CRD 2026-11-23)."""
from __future__ import annotations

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

_spec = importlib.util.spec_from_file_location("_css_chk", Path(__file__).with_name("check.py"))
assert _spec and _spec.loader
_chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_chk)
parse_css_color = _chk.parse_css_color
CSS4_NAMED_COLORS = _chk.CSS4_NAMED_COLORS

FAMILY_ID = "css-color-convert"
SOURCE_URL = "https://www.w3.org/TR/2026/CRD-css-color-4-20261123/"
SOURCE_VERSION = "CSS Color Module Level 4 (W3C CRD 23 November 2026)"
STANDARD_REF = "CSS Color Module Level 4 §5–§7"
LICENSE_STR = "MIT (synthetic generator)"

NAMED_LIST = sorted(CSS4_NAMED_COLORS.keys())
TOKENS = ["bg", "fg", "accent", "border", "badge", "link", "surface"]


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
        kind = rng.choice(["hex3", "hex6", "rgb_int", "rgb_pct", "rgb_space", "hsl_comma", "hsl_space", "named"])
        if kind == "hex3":
            raw = "#" + "".join(rng.choice("0123456789ABCDEF") for _ in range(3))
            diff = "easy"
        elif kind == "hex6":
            raw = "#" + "".join(rng.choice("0123456789ABCDEF") for _ in range(6))
            diff = "easy"
        elif kind == "rgb_int":
            raw = f"rgb({rng.randint(0,255)}, {rng.randint(0,255)}, {rng.randint(0,255)})"
            diff = "easy"
        elif kind == "rgb_pct":
            raw = f"rgb({rng.randint(0,100)}%, {rng.randint(0,100)}%, {rng.randint(0,100)}%)"
            diff = "medium"
        elif kind == "rgb_space":
            raw = f"rgb({rng.randint(0,255)} {rng.randint(0,255)} {rng.randint(0,255)})"
            diff = "medium"
        elif kind == "hsl_comma":
            raw = f"hsl({rng.randint(0,359)}, {rng.randint(10,100)}%, {rng.randint(10,90)}%)"
            diff = "hard"
        elif kind == "hsl_space":
            h = rng.choice([0, 30, 60, 120, 180, 210, 240, 270, 300, 330, rng.randint(1, 359)])
            raw = f"hsl({h}deg {rng.randint(15,100)}% {rng.randint(15,85)}%)"
            diff = "hard"
        else:
            raw = rng.choice(NAMED_LIST)
            diff = "medium"

        exp = parse_css_color(raw)
        if exp is None:
            continue
        tok = f"--{rng.choice(TOKENS)}-{rng.randint(1, 999)}"
        inp = {"context": f"CSS {tok}: {raw};", "color_text": raw, "target_space": "srgb_8bit"}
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
        tok = f"--{rng.choice(TOKENS)}-{rng.randint(1, 999)}"
        mode = rng.choice(["missing_color", "missing_space", "missing_both"])
        if mode == "missing_color":
            inp = {"context": f"CSS {tok}: unset;", "target_space": "srgb_8bit"}
            missing = ["color_text"]
        elif mode == "missing_space":
            raw = f"hsl({rng.randint(0,359)}, {rng.randint(10,90)}%, {rng.randint(20,80)}%)"
            inp = {"context": f"CSS {tok}: {raw};", "color_text": raw}
            missing = ["target_space"]
        else:
            inp = {"context": f"CSS {tok}: empty;"}
            missing = ["color_text", "target_space"]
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
