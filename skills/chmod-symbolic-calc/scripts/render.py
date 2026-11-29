#!/usr/bin/env python3
"""Deterministic renderer for the chmod-symbolic-calc Project 90 skill.

The model transcribes the base octal and the symbolic rule string into a small
JSON card; this script does the actual permission math (the part a <=3B model gets
wrong) and renders the canonical "<octal> <rwx>" line. stdlib only.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

WHO = set("ugoa")
PERM_BITS = {"r": 4, "w": 2, "x": 1}


def _bits_to_rwx(bits: int) -> str:
    return ("r" if bits & 4 else "-") + ("w" if bits & 2 else "-") + ("x" if bits & 1 else "-")


def _apply(base: str, rules: str) -> dict | None:
    """Return {u,g,o} bits after applying `rules` to `base`, or None if malformed."""
    bits = {"u": int(base[0]), "g": int(base[1]), "o": int(base[2])}
    for tok in [t.strip() for t in rules.split(",") if t.strip()]:
        i = 0
        who: set[str] = set()
        while i < len(tok) and tok[i] in WHO:
            who.add(tok[i])
            i += 1
        if not who or i >= len(tok) or tok[i] not in "=+-":
            return None
        op = tok[i]
        mask = 0
        for ch in tok[i + 1 :]:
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


def _extract_card(raw: str) -> dict | None:
    text = raw.strip()
    if not text:
        return None
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            return None
        try:
            obj = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return None
    return obj if isinstance(obj, dict) else None


def main() -> int:
    args = [a for a in sys.argv[1:]]
    input_path = None
    for idx, a in enumerate(args):
        if a == "--input" and idx + 1 < len(args):
            input_path = args[idx + 1]
    if input_path is None:
        print("FIX: Missing --input argument.")
        return 1

    raw = Path(input_path).read_text(encoding="utf-8")
    if "```" in raw:
        print("FIX: Remove markdown code fences. Output ONLY the raw JSON object.")
        return 1

    card = _extract_card(raw)
    if card is None:
        print('FIX: Output must be one JSON object with keys base and rules. Example: {"base": "644", "rules": "u+x"}')
        return 1

    extra = set(card) - {"base", "rules"}
    if extra:
        print(f'FIX: Output object has unexpected key(s): {", ".join(sorted(extra))}. Emit only base and rules.')
        return 1

    base = card.get("base")
    rules = card.get("rules")
    if not isinstance(base, str) or not re.fullmatch(r"[0-7]{3}", base.strip()):
        print('FIX: "base" must be exactly 3 octal digits (0-7 each), e.g. "644".')
        return 1
    if not isinstance(rules, str):
        print('FIX: "rules" must be a symbolic chmod string such as "u+x,g=r".')
        return 1

    bits = _apply(base.strip(), rules)
    if bits is None:
        print('FIX: "rules" is not valid symbolic chmod syntax. Use who (u/g/o/a) + operator (=/+/-) + perms (r/w/x), comma-separated.')
        return 1

    octal = f"{bits['u']:o}{bits['g']:o}{bits['o']:o}"
    rwx = _bits_to_rwx(bits["u"]) + _bits_to_rwx(bits["g"]) + _bits_to_rwx(bits["o"])
    print(f"{octal} {rwx}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
