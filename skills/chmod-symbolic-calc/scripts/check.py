#!/usr/bin/env python3
"""Deterministic two-layer checker for the chmod-symbolic-calc Project 90 skill.

Layer 1 (`runtime`): case-blind verification of syntax, formatting, and octal/rwx consistency.
Layer 2 (`grade`):   recomputes exact octal+rwx from case["input"] and matches case["expected"]. stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

WHO = set("ugoa")
PERM_BITS = {"r": 4, "w": 2, "x": 1}


def _bits_to_rwx(bits: int) -> str:
    return ("r" if bits & 4 else "-") + ("w" if bits & 2 else "-") + ("x" if bits & 1 else "-")


def _parse_rules(input_text: str) -> dict[str, int] | None:
    """Return {u,g,o} bits after applying the symbolic rules, or None if malformed."""
    bits = {"u": 0, "g": 0, "o": 0}

    base_m = re.search(r"Base\s*[:=]\s*([0-7]{3})", input_text, re.I)
    if base_m:
        digits = base_m.group(1)
    else:
        loose = re.search(r"\b([0-7]{3})\b", input_text)
        digits = loose.group(1) if loose else "000"
    bits["u"] = int(digits[0])
    bits["g"] = int(digits[1])
    bits["o"] = int(digits[2])

    rules_m = re.search(r"Rules?\s*[:=]\s*([^\n]+)", input_text, re.I)
    if not rules_m:
        return None
    rules = [tok.strip() for tok in rules_m.group(1).split(",") if tok.strip()]

    for tok in rules:
        i = 0
        who: set[str] = set()
        while i < len(tok) and tok[i] in WHO:
            who.add(tok[i])
            i += 1
        if not who:
            return None
        if i >= len(tok) or tok[i] not in "=+-":
            return None
        op = tok[i]
        i += 1
        perms = tok[i:]
        mask = 0
        for ch in perms:
            if ch not in PERM_BITS:
                return None
            mask |= PERM_BITS[ch]
        targets = {"u", "g", "o"} if "a" in who else who
        for t in targets:
            if op == "=":
                bits[t] = mask
            elif op == "+":
                bits[t] |= mask
            else:
                bits[t] &= ~mask
    return bits


def _ground_truth(input_text: str) -> tuple[str, str] | None:
    bits = _parse_rules(input_text)
    if bits is None:
        return None
    octal = f"{bits['u']:o}{bits['g']:o}{bits['o']:o}"
    rwx = _bits_to_rwx(bits["u"]) + _bits_to_rwx(bits["g"]) + _bits_to_rwx(bits["o"])
    return octal, rwx


def _parse_candidate(output_text: str) -> dict[str, Any]:
    """Best-effort parse of a candidate into octal and rwx, with FIX guidance."""
    text = output_text.strip()
    fixes: list[str] = []
    if not text:
        return {"ok": False, "fixes": ["FIX: Output is empty. Output the 3-digit octal followed by the rwx string."]}
    if "```" in text:
        fixes.append("FIX: Remove markdown code fences. Output only the final permissions line.")

    octal_m = re.search(r"\b([0-7]{3})\b", text)
    rwx_m = re.search(r"(?<![rwx-])[rwx-]{9}(?![rwx-])", text)

    octal = octal_m.group(1) if octal_m else None
    rwx = rwx_m.group(0) if rwx_m else None

    if octal is None or rwx is None:
        missing = "3-digit octal (0-7 digits)" if octal is None else "9-character rwx string"
        fixes.append(f"FIX: I could not find the {missing}. Output exactly `<octal> <rwx>`, for example `754 rwxr-xr--`.")
        return {"ok": False, "fixes": fixes}

    octal_bits = None
    if octal is not None:
        octal_bits = {"u": int(octal[0]), "g": int(octal[1]), "o": int(octal[2])}
        derived_rwx = _bits_to_rwx(octal_bits["u"]) + _bits_to_rwx(octal_bits["g"]) + _bits_to_rwx(octal_bits["o"])
        if rwx != derived_rwx:
            fixes.append(
                f"FIX: Octal {octal!r} does not match rwx {rwx!r}. They must describe the same permissions "
                f"(octal {octal} == {derived_rwx})."
            )

    return {"ok": not fixes, "octal": octal, "rwx": rwx, "fixes": fixes}


def check_runtime(output: str) -> list[str]:
    """Case-blind runtime check: verify syntax, formatting, and octal/rwx consistency only."""
    return list(_parse_candidate(output)["fixes"])


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(output)
    gt = _ground_truth(str(case["input"]))
    if gt is None:
        return errors + ["FAIL: could not parse Base and Rules from the case input, so the answer cannot be graded."]
    cand = _parse_candidate(output)
    gt_octal, gt_rwx = gt
    if cand["ok"] and (cand["octal"] != gt_octal or cand["rwx"] != gt_rwx):
        errors.append(
            f"FAIL: rules compute {gt_octal} {gt_rwx}, but got {cand['octal']} {cand['rwx']}"
        )
    expected = str(case.get("expected", "")).strip()
    rendered = " ".join(gt)
    if expected and expected != rendered:
        errors.append(f"FAIL: expected {expected!r} but the rules compute {rendered!r}")
    if cand["ok"] and output.strip() != rendered:
        errors.append(f"FAIL: output must be exactly {rendered!r}, one line, with no extra text (got {output.strip()!r})")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = (
        check_runtime(output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
