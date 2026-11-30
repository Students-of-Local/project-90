#!/usr/bin/env python3
"""Deterministic eval-case generator for the chmod-symbolic-calc Project 90 skill.

No randomness: the same (base, rules) -> expected octal+rwx mapping is recomputed
with the same stdlib evaluator the checker uses, so dev/heldout files are stable and
each `expected` is provably the canonical rendered answer. stdlib only.
"""
from __future__ import annotations

from typing import Any

PERM_BITS = {"r": 4, "w": 2, "x": 1}
WHO = set("ugoa")


def _bits_to_rwx(bits: int) -> str:
    return ("r" if bits & 4 else "-") + ("w" if bits & 2 else "-") + ("x" if bits & 1 else "-")


def _apply(base: str, rules: str) -> str:
    """Return the canonical "<octal> <rwx>" result of applying `rules` to `base`."""
    bits = {"u": int(base[0]), "g": int(base[1]), "o": int(base[2])}
    for tok in [t.strip() for t in rules.split(",") if t.strip()]:
        i = 0
        who: set[str] = set()
        while i < len(tok) and tok[i] in WHO:
            who.add(tok[i])
            i += 1
        if not who or i >= len(tok) or tok[i] not in "=+-":
            raise ValueError(f"malformed rule {tok!r}")
        op = tok[i]
        mask = 0
        for ch in tok[i + 1 :]:
            if ch not in PERM_BITS:
                raise ValueError(f"bad perm in {tok!r}")
            mask |= PERM_BITS[ch]
        targets = {"u", "g", "o"} if "a" in who else who
        for t in targets:
            if op == "=":
                bits[t] = mask
            elif op == "+":
                bits[t] |= mask
            else:
                bits[t] &= ~mask
    octal = f"{bits['u']:o}{bits['g']:o}{bits['o']:o}"
    rwx = _bits_to_rwx(bits["u"]) + _bits_to_rwx(bits["g"]) + _bits_to_rwx(bits["o"])
    return f"{octal} {rwx}"


# Fixed, disjoint pools. dev and heldout never reuse a (base, rules) pair.
DEV: list[dict[str, str]] = [
    {"tier": "realistic", "base": "644", "rules": "u+x"},
    {"tier": "realistic", "base": "644", "rules": "g+w"},
    {"tier": "realistic", "base": "600", "rules": "o+r"},
    {"tier": "realistic", "base": "755", "rules": "o=x"},
    {"tier": "adversarial", "base": "777", "rules": "ug=r,o=r"},
    {"tier": "adversarial", "base": "664", "rules": "g-w,o-r"},
    {"tier": "adversarial", "base": "640", "rules": "a+x"},
    {"tier": "adversarial", "base": "750", "rules": "u=rwx,g=rx,o="},
    {"tier": "stress", "base": "000", "rules": "ug=rwx,o=r"},
    {"tier": "stress", "base": "777", "rules": "a=rw"},
    {"tier": "stress", "base": "751", "rules": "g+x,o-x"},
    {"tier": "stress", "base": "664", "rules": "u+x,g-w,o-w"},
]

HELDOUT: list[dict[str, str]] = [
    {"tier": "realistic", "base": "640", "rules": "u+x"},
    {"tier": "realistic", "base": "751", "rules": "g+w"},
    {"tier": "realistic", "base": "606", "rules": "g=rwx"},
    {"tier": "realistic", "base": "555", "rules": "u=w"},
    {"tier": "adversarial", "base": "777", "rules": "ug=w"},
    {"tier": "adversarial", "base": "640", "rules": "a-r"},
    {"tier": "adversarial", "base": "751", "rules": "ug=w,o=x"},
    {"tier": "adversarial", "base": "000", "rules": "ug=rw,g+x,o=r"},
    {"tier": "stress", "base": "321", "rules": "a=rwx"},
    {"tier": "stress", "base": "777", "rules": "a=,u=rwx"},
    {"tier": "stress", "base": "740", "rules": "g+w,o+r"},
    {"tier": "stress", "base": "765", "rules": "u-x,o-w"},
]


def generate_cases(split: str) -> list[dict[str, Any]]:
    pool = DEV if split == "dev" else HELDOUT
    cases: list[dict[str, Any]] = []
    for idx, spec in enumerate(pool, start=1):
        inp = f"Base: {spec['base']}\nRules: {spec['rules']}"
        cases.append(
            {
                "id": f"{split}-{spec['tier']}-{idx:02d}",
                "tier": spec["tier"],
                "input": inp,
                "expected": _apply(spec["base"], spec["rules"]),
            }
        )
    return cases
