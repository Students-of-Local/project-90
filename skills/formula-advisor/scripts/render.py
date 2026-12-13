#!/usr/bin/env python3
"""Deterministic renderer for the formula-advisor skill.

The model writes one JSON card. This renderer extracts that card from the raw reply
(plain JSON, a fenced block, or JSON with a sentence around it), normalizes the
formula text, coerces the result token to its JSON type, and prints the canonical
card {"formula", "result", "explanation"} on one line. It never invents a formula,
a result, or an explanation. On a card it cannot render it prints FIX lines and
exits non-zero, so the checker judges the raw reply itself.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED = ("formula", "result", "explanation")
NUMBER_RE = re.compile(r"^[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)$")


def extract_object(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    if not text:
        return None
    candidates = [text]
    fenced = re.findall(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    candidates.extend(part.strip() for part in fenced)
    start = text.find("{")
    if start >= 0:
        depth = 0
        in_string = False
        escaped = False
        for idx in range(start, len(text)):
            ch = text[idx]
            if in_string:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_string = False
                continue
            if ch == '"':
                in_string = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    candidates.append(text[start : idx + 1])
                    break
    for candidate in candidates:
        try:
            data = json.loads(candidate)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(data, dict) and any(key in data for key in REQUIRED):
            return data
    return None


def clean_formula(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    text = (
        text.replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2018", "'")
        .replace("\u2019", "'")
    )
    text = re.sub(r"^\s*formula\s*[:=]\s*", "", text, flags=re.IGNORECASE)
    if not text:
        return None
    if not text.startswith("="):
        text = "=" + text
    text = re.sub(r"\s+", "", text)
    return text


def clean_result(value: Any) -> Any:
    if isinstance(value, bool) or isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        text = value.strip().replace(",", "")
        if text.upper() == "TRUE":
            return True
        if text.upper() == "FALSE":
            return False
        if NUMBER_RE.match(text):
            number = float(text)
            if math.isfinite(number):
                return int(number) if number.is_integer() else number
        return value.strip()
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    data = extract_object(raw)
    if data is None:
        print(
            "FIX: Output one raw JSON object with keys formula, result, and explanation."
        )
        return 1
    missing = [key for key in REQUIRED if key not in data]
    if missing:
        print(
            f"FIX: Missing keys: {', '.join(missing)}. Output exactly formula, result, and explanation."
        )
        return 1
    formula = clean_formula(data.get("formula"))
    result = clean_result(data.get("result"))
    explanation = data.get("explanation")
    if formula is None:
        print("FIX: `formula` must be a spreadsheet formula string starting with `=`.")
        return 1
    if result is None:
        print("FIX: `result` must be a number, string, or boolean.")
        return 1
    if not isinstance(explanation, str) or not explanation.strip():
        print("FIX: `explanation` must be one short non-empty sentence.")
        return 1
    card = {
        "formula": formula,
        "result": result,
        "explanation": " ".join(explanation.split()),
    }
    print(json.dumps(card, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
