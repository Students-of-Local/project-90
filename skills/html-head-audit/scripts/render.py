#!/usr/bin/env python3
"""Deterministic renderer for html-head-audit.

Accepts a model card containing `img_alts` (one string per <img> element, "" when
absent/empty) and deterministically computes `images_missing_alt` plus whitespace
normalization on text fields, emitting the exact 7-key audit JSON expected by check.py.
Also passes through an already-rendered 7-key audit JSON unchanged.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

FINAL_KEYS = (
    "title",
    "description",
    "canonical",
    "h1_count",
    "images_missing_alt",
    "has_viewport",
    "og_title",
)
CARD_KEYS = (
    "title",
    "description",
    "canonical",
    "h1_count",
    "img_alts",
    "has_viewport",
    "og_title",
)


def _norm_text(val: Any) -> str | None:
    if val is None:
        return None
    if not isinstance(val, str):
        return None
    collapsed = re.sub(r"\s+", " ", val).strip()
    return collapsed if collapsed else None


def _extract_json(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    if not text:
        return None
    candidates = [text]
    for block in re.findall(r"```(?:json)?\s*(.*?)```", text, re.DOTALL):
        candidates.append(block.strip())
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        candidates.append(text[start : end + 1])
    for cand in candidates:
        try:
            obj = json.loads(cand)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(obj, dict):
            return obj
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")

    data = _extract_json(raw)
    if data is None:
        print("FIX: Output one raw JSON object with the 7 required keys.")
        return 1

    # Pass-through if already final 7-key shape (e.g., direct checker test or bare mode)
    if "images_missing_alt" in data and "img_alts" not in data:
        if all(k in data for k in FINAL_KEYS):
            print(json.dumps(data, ensure_ascii=False))
            return 0

    missing = [k for k in CARD_KEYS if k not in data]
    if missing:
        print(f"FIX: Missing required keys: {', '.join(missing)}.")
        return 1

    for txt_key in ("title", "description", "canonical", "og_title"):
        v = data[txt_key]
        if v is not None and not isinstance(v, str):
            print(f"FIX: `{txt_key}` must be a string or null.")
            return 1

    h1 = data["h1_count"]
    if isinstance(h1, bool) or not isinstance(h1, int) or h1 < 0:
        print("FIX: `h1_count` must be a non-negative integer.")
        return 1

    hv = data["has_viewport"]
    if not isinstance(hv, bool):
        print("FIX: `has_viewport` must be true or false.")
        return 1

    alts = data["img_alts"]
    if not isinstance(alts, list) or not all(isinstance(a, str) for a in alts):
        print("FIX: `img_alts` must be a JSON array of strings (one per <img> tag, empty string if missing).")
        return 1

    images_missing_alt = sum(1 for a in alts if not a.strip())
    out = {
        "title": _norm_text(data["title"]),
        "description": _norm_text(data["description"]),
        "canonical": _norm_text(data["canonical"]),
        "h1_count": h1,
        "images_missing_alt": images_missing_alt,
        "has_viewport": hv,
        "og_title": _norm_text(data["og_title"]),
    }
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
