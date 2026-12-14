#!/usr/bin/env python3
"""Canonical renderer for the media-triage card.

The student copies adapter evidence into one card. This renderer owns the mechanical part:
strict JSON, exactly the five item keys in order, exactly the two card keys, and a count
recomputed from the item list. Anything the model can get wrong in shape is repaired or
rejected here with a FIX line; semantics (label, confidence, reason, match) are never changed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ITEM_KEYS = ("file", "label", "confidence", "reason", "match")


def _reject_constant(token: str) -> Any:
    raise ValueError(f"non-finite JSON constant {token!r} is not allowed")


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def _boolean(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        folded = value.strip().casefold()
        if folded == "true":
            return True
        if folded == "false":
            return False
    return None


def render_card(raw_text: str) -> tuple[dict[str, Any] | None, list[str]]:
    """Canonical card, or FIX lines when the student output cannot be made into one."""
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON card with items and count."
        ]
    if "```" in raw:
        return None, ["FIX: Remove the code fence. Output ONLY the raw JSON card."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be one JSON object starting with { and ending with }."
        ]
    try:
        data = json.loads(raw, parse_constant=_reject_constant)
    except (json.JSONDecodeError, ValueError):
        return None, [
            "FIX: Invalid JSON. Output strictly valid JSON with double-quoted keys and strings."
        ]
    if not isinstance(data, dict):
        return None, [
            "FIX: The top-level JSON value must be an object with items and count."
        ]
    missing = [key for key in ("items",) if key not in data]
    if missing:
        return None, [f"FIX: Add the missing top-level key(s): {', '.join(missing)}."]
    items = data["items"]
    if not isinstance(items, list):
        return None, ["FIX: `items` must be a JSON array."]

    rendered: list[dict[str, Any]] = []
    for index, item in enumerate(items):
        prefix = f"items[{index}]"
        if not isinstance(item, dict):
            return None, [f"FIX: {prefix} must be a JSON object."]
        missing = [key for key in ITEM_KEYS if key not in item]
        if missing:
            return None, [f"FIX: {prefix} is missing the key(s): {', '.join(missing)}."]
        file = item["file"]
        label = item["label"]
        reason = item["reason"]
        if not isinstance(file, str) or not file.strip():
            return None, [
                f"FIX: {prefix}.file must copy the exact request file path string."
            ]
        if not isinstance(label, str) or not label.strip():
            return None, [
                f"FIX: {prefix}.label must copy the evidence label string exactly."
            ]
        if not isinstance(reason, str) or not reason.strip():
            return None, [
                f"FIX: {prefix}.reason must copy the evidence caption text verbatim."
            ]
        raw_confidence = item["confidence"]
        if isinstance(raw_confidence, (int, float)) and not isinstance(
            raw_confidence, bool
        ):
            confidence: float | int | None = raw_confidence
        else:
            confidence = _number(raw_confidence)
        if confidence is None:
            return None, [f"FIX: {prefix}.confidence must be a JSON number."]
        if not 0.0 <= confidence <= 1.0:
            return None, [
                f"FIX: {prefix}.confidence must be between 0 and 1."
            ]
        match = _boolean(item["match"])
        if match is None:
            return None, [
                f"FIX: {prefix}.match must be true or false with no quotes."
            ]
        rendered.append(
            {
                "file": file,
                "label": label,
                "confidence": confidence,
                "reason": reason,
                "match": match,
            }
        )
    return {"items": rendered, "count": len(rendered)}, []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    card, fixes = render_card(raw)
    if card is None:
        for line in fixes:
            print(line)
        return 1
    print(json.dumps(card, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
