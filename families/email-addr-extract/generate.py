#!/usr/bin/env python3
"""Deterministic generator for email-addr-extract (RFC 5322 §3.4.1; RFC 5321 §4.5.3.1; RFC 2606 domains)."""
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

FAMILY_ID = "email-addr-extract"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc5322"
SOURCE_VERSION = "RFC 5322 §3.4.1; RFC 5321 §4.5.3.1; RFC 2606"
STANDARD_REF = "RFC 5322 §3.4.1; RFC 5321 §4.5.3.1"
LICENSE_STR = "MIT (synthetic generator; RFC 2606 reserved domains only)"

FIRST = ["alice", "bob", "carol", "david", "elena", "frank", "grace", "henry", "iris", "jules", "karen", "liam", "maya", "noah", "olivia", "paul"]
LAST = ["smith", "jones", "chen", "patel", "garcia", "miller", "davis", "wilson", "moore", "taylor", "clark", "lewis", "hall", "young"]
ROLES = ["ops", "billing", "support", "legal", "security", "intake", "press", "admin", "sales", "hr"]
DOMAINS = ["example.com", "example.org", "example.net", "mail.example.com", "sub.example.org", "ops.example.net"]
NOISE_CHUNKS = [
    "call ext 402", "ref ticket #8812", "see annex B", "office hours 9-5",
    "fax unavailable", "do not reply to @handle", "version 2.4.1", "room 3B",
]


def _obfuscate(rng: random.Random, addr: str) -> tuple[str, str]:
    local, dom = addr.split("@")
    dparts = dom.split(".")
    style = rng.choice(["plain", "at_dot", "bracket_at", "paren_at", "spoken_words", "spaced"])
    if style == "plain":
        return addr, "easy"
    if style == "at_dot":
        return f"{local} at {' dot '.join(dparts)}", "medium"
    if style == "bracket_at":
        return f"{local} [at] {' [dot] '.join(dparts)}", "medium"
    if style == "paren_at":
        return f"{local}(at){'(dot)'.join(dparts)}", "hard"
    if style == "spoken_words":
        return f"{local} AT {dparts[0]} DOT {'.'.join(dparts[1:])}", "hard"
    return f"{local} @ {dom}", "hard"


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
        n_addrs = rng.choices([1, 2, 3], weights=[35, 45, 20])[0]
        addrs: list[str] = []
        snippets: list[str] = []
        hardest = "easy"
        for _ in range(n_addrs):
            if rng.random() < 0.6:
                local = f"{rng.choice(FIRST)}.{rng.choice(LAST)}{rng.choice(['', str(rng.randint(1, 99))])}"
            else:
                local = f"{rng.choice(ROLES)}+{rng.randint(10, 999)}"
            dom = rng.choice(DOMAINS)
            addr = f"{local}@{dom}"
            if addr in addrs:
                continue
            addrs.append(addr)
            obf, d = _obfuscate(rng, addr)
            if d == "hard" or (d == "medium" and hardest == "easy"):
                hardest = d
            lead = rng.choice(["Reach", "CC", "Email", "Send to", "Contact", "Reply:"])
            snippets.append(f"{lead} {obf}")
        if not addrs:
            continue
        # Optionally inject invalid noise that MUST be ignored (e.g. >64-char local part or missing TLD)
        if rng.random() < 0.30:
            bad = rng.choice([
                f"{'x' * 68}@example.com",
                "user@localhost",
                "bad..dot@example.org",
            ])
            snippets.append(f"(ignore {bad})")
            hardest = "hard"
        snippets.append(rng.choice(NOISE_CHUNKS))
        text = "; ".join(snippets) + "."
        inp = {"context": f"Msg #{rng.randint(100, 99999)}", "text": text, "deobfuscate": True}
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
                expected=addrs,
                incomplete=False,
                difficulty=hardest,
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
        mid = rng.randint(100, 99999)
        mode = rng.choice(["missing_text", "missing_flag", "missing_both"])
        if mode == "missing_text":
            inp = {"context": f"Msg #{mid} empty body", "deobfuscate": True}
            missing = ["text"]
        elif mode == "missing_flag":
            inp = {"context": f"Msg #{mid}", "text": f"Write {rng.choice(FIRST)} at example dot org."}
            missing = ["deobfuscate"]
        else:
            inp = {"context": f"Msg #{mid} blank"}
            missing = ["deobfuscate", "text"]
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
