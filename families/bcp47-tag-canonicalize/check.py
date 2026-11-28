#!/usr/bin/env python3
"""Deterministic checker for bcp47-tag-canonicalize (BCP 47 / RFC 5646 §2.1.1 & §4.5 + IANA Registry 2026-11-18)."""
from __future__ import annotations

import functools
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    DATA_DIR,
    check_sendback_runtime,
    check_single_line_string,
    checker_cli,
    grade_prefix,
    make_classify,
    parse_abstain,
)

REQUIRED_INPUTS = ["tag_text", "canonical_form"]
REGISTRY_PATH = DATA_DIR / "iana-language-subtag-registry.txt"


@functools.lru_cache(maxsize=1)
def load_iana_registry() -> dict[str, Any]:
    """Parse IANA Language Subtag Registry (File-Date recorded in header)."""
    text = REGISTRY_PATH.read_text(encoding="utf-8")
    records = text.split("\n%%\n")
    file_date = ""
    languages: dict[str, dict[str, Any]] = {}
    extlangs: dict[str, dict[str, Any]] = {}
    scripts: dict[str, dict[str, Any]] = {}
    regions: dict[str, dict[str, Any]] = {}
    variants: dict[str, dict[str, Any]] = {}
    grandfathered: dict[str, dict[str, Any]] = {}
    redundant: dict[str, dict[str, Any]] = {}

    for rec in records:
        fields: dict[str, list[str]] = {}
        cur_k = None
        for line in rec.splitlines():
            if line.startswith("File-Date:"):
                file_date = line.split(":", 1)[1].strip()
                continue
            if line.startswith("  ") and cur_k:
                fields[cur_k][-1] += " " + line.strip()
            elif ":" in line:
                k, v = line.split(":", 1)
                cur_k = k.strip()
                fields.setdefault(cur_k, []).append(v.strip())
        rtype = (fields.get("Type") or [""])[0]
        if not rtype:
            continue
        sub = (fields.get("Subtag") or fields.get("Tag") or [""])[0]
        entry = {
            "subtag": sub,
            "preferred": (fields.get("Preferred-Value") or [None])[0],
            "suppress_script": (fields.get("Suppress-Script") or [None])[0],
            "deprecated": bool(fields.get("Deprecated")),
            "prefix": fields.get("Prefix", []),
        }
        key = sub.lower()
        if rtype == "language":
            languages[key] = entry
        elif rtype == "extlang":
            extlangs[key] = entry
        elif rtype == "script":
            scripts[key] = entry
        elif rtype == "region":
            regions[key] = entry
        elif rtype == "variant":
            variants[key] = entry
        elif rtype == "grandfathered":
            grandfathered[key] = entry
        elif rtype == "redundant":
            redundant[key] = entry

    return {
        "file_date": file_date,
        "language": languages,
        "extlang": extlangs,
        "script": scripts,
        "region": regions,
        "variant": variants,
        "grandfathered": grandfathered,
        "redundant": redundant,
    }


def canonicalize_bcp47(raw_tag: str) -> str | None:
    """Validate and canonicalize a BCP 47 tag per RFC 5646 §2.1.1 (case) & §4.5 (Preferred-Value)."""
    reg = load_iana_registry()
    tag = raw_tag.strip().replace("_", "-")
    if not tag or "--" in tag or tag.startswith("-") or tag.endswith("-"):
        return None
    low = tag.lower()
    if low in reg["grandfathered"]:
        pref = reg["grandfathered"][low]["preferred"]
        return canonicalize_bcp47(pref) if pref else reg["grandfathered"][low]["subtag"]
    if low in reg["redundant"] and reg["redundant"][low]["preferred"]:
        return canonicalize_bcp47(reg["redundant"][low]["preferred"])

    parts = low.split("-")
    idx = 0
    # 1. Primary language (2-3 alpha, or 5-8 alpha)
    lang = parts[idx]
    if not re.match(r"^[a-z]{2,3}$", lang) or lang not in reg["language"]:
        return None
    if reg["language"][lang]["preferred"]:
        lang = reg["language"][lang]["preferred"].lower()
    idx += 1

    # 2. Optional extlang (3 alpha) — RFC 5646 §4.5 replaces lang-extlang with extlang's Preferred-Value
    if idx < len(parts) and re.match(r"^[a-z]{3}$", parts[idx]) and parts[idx] in reg["extlang"]:
        ext = reg["extlang"][parts[idx]]
        if ext["preferred"]:
            lang = ext["preferred"].lower()
        idx += 1

    # 3. Optional script (4 alpha, Title Case)
    script = None
    if idx < len(parts) and re.match(r"^[a-z]{4}$", parts[idx]):
        if parts[idx] not in reg["script"]:
            return None
        sc = reg["script"][parts[idx]]
        s_val = sc["preferred"] or sc["subtag"]
        script = s_val.title()
        idx += 1

    # 4. Optional region (2 alpha or 3 digits, UPPERCASE)
    region = None
    if idx < len(parts) and re.match(r"^([a-z]{2}|\d{3})$", parts[idx]):
        if parts[idx] not in reg["region"]:
            return None
        rg = reg["region"][parts[idx]]
        r_val = rg["preferred"] or rg["subtag"]
        region = r_val.upper()
        idx += 1

    # 5. Optional variants
    out_variants: list[str] = []
    seen_v: set[str] = set()
    while idx < len(parts) and re.match(r"^([a-z0-9]{5,8}|\d[a-z0-9]{3})$", parts[idx]):
        v = parts[idx]
        if v not in reg["variant"] or v in seen_v:
            return None
        seen_v.add(v)
        vp = reg["variant"][v]["preferred"] or v
        out_variants.append(vp.lower())
        idx += 1

    # 6. Optional extensions (singletons) and private-use 'x-...'
    ext_blocks: list[tuple[str, list[str]]] = []
    priv: list[str] = []
    seen_ext: set[str] = set()
    while idx < len(parts):
        tok = parts[idx]
        if tok == "x":
            idx += 1
            if idx >= len(parts):
                return None
            while idx < len(parts):
                if not re.match(r"^[a-z0-9]{1,8}$", parts[idx]):
                    return None
                priv.append(parts[idx].lower())
                idx += 1
        elif len(tok) == 1 and re.match(r"^[0-9a-wy-z]$", tok):
            if tok in seen_ext:
                return None
            seen_ext.add(tok)
            idx += 1
            sub_toks: list[str] = []
            while idx < len(parts) and re.match(r"^[a-z0-9]{2,8}$", parts[idx]):
                sub_toks.append(parts[idx].lower())
                idx += 1
            if not sub_toks:
                return None
            ext_blocks.append((tok, sub_toks))
        else:
            return None

    # RFC 5646 §4.5: sort extension subtags by singleton
    ext_blocks.sort(key=lambda pair: pair[0])

    res = [lang]
    if script:
        res.append(script)
    if region:
        res.append(region)
    res.extend(out_variants)
    for s_key, s_vals in ext_blocks:
        res.append(s_key)
        res.extend(s_vals)
    if priv:
        res.append("x")
        res.extend(priv)
    return "-".join(res)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    raw, errs = check_single_line_string(output)
    if errs or raw is None:
        return errs
    canon = canonicalize_bcp47(raw)
    if canon is None:
        return [f"FIX: {raw!r} is not a valid BCP 47 tag per IANA Language Subtag Registry."]
    if canon != raw:
        return [f"FIX: Tag {raw!r} is not in canonical RFC 5646 form (expected {canon!r})."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    got = output.strip()
    if got != case["expected"]:
        return [f"FAIL: Expected canonical BCP 47 tag {case['expected']!r}, got {got!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
