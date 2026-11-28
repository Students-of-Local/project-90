#!/usr/bin/env python3
"""Deterministic generator for url-normalize (RFC 3986 §6.2.2 + §5.2.4)."""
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

_spec = importlib.util.spec_from_file_location("_urln_chk", Path(__file__).with_name("check.py"))
assert _spec and _spec.loader
_chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_chk)
normalize_url_rfc3986 = _chk.normalize_url_rfc3986

FAMILY_ID = "url-normalize"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc3986"
SOURCE_VERSION = "RFC 3986 §6.2.2 + §5.2.4 (January 2005)"
STANDARD_REF = "RFC 3986 §6.2.2; §5.2.4"
LICENSE_STR = "MIT (synthetic generator; RFC 2606 reserved domains only)"

SCHEMES = ["HTTP", "HTTPS", "Http", "hTtPs", "FTP"]
HOSTS = ["Example.COM", "API.Example.ORG", "Docs.Example.NET", "Sub.Example.COM", "WWW.EXAMPLE.ORG"]
SEGS = ["v1", "users", "docs", "items", "reports", "assets", "files", "search", "orders", "billing"]
UNRES_ENC = [("%7e", "~"), ("%7E", "~"), ("%41", "A"), ("%61", "a"), ("%2d", "-"), ("%5f", "_"), ("%2e", ".")]
RES_ENC = ["%2f", "%3a", "%3f", "%23", "%20", "%2b", "%3d"]
TAGS = ["Crawler", "CDN", "Cache", "Proxy", "Link", "Index"]


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(exclude_norm_inputs or set())
    gen_path = Path(__file__)
    inc_target = max(2, round(count * 0.06))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    attempts = 0
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        scheme = rng.choice(SCHEMES)
        host = rng.choice(HOSTS)
        port = rng.choice(["", ":8080", ":8443", ":80"])  # §6.2.2 preserves explicit ports!
        s1, s2, s3 = rng.sample(SEGS, 3)
        dot_pat = rng.choice([
            f"/{s1}/./{s2}/../{s3}",
            f"/{s1}/{s2}/../../{s3}/.",
            f"/./{s1}/{s2}/../{s3}",
            f"/{s1}/{s2}/{s3}",
        ])
        unres_tok, _ = rng.choice(UNRES_ENC)
        res_tok = rng.choice(RES_ENC)
        suffix = f"/{unres_tok}item{rng.randint(1, 999)}"
        q = f"?k={res_tok}{rng.randint(1, 99)}&u={unres_tok}" if rng.random() < 0.65 else ""
        frag = f"#sec{res_tok}{rng.randint(1, 9)}" if rng.random() < 0.3 else ""
        raw_url = f"{scheme}://{host}{port}{dot_pat}{suffix}{q}{frag}"
        exp = normalize_url_rfc3986(raw_url)
        ref = f"{rng.choice(TAGS)} #{rng.randint(100, 99999)}"
        inp = {"context": f"{ref} {raw_url}", "url": raw_url, "normalization_level": "rfc3986_syntax"}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        diff = "hard" if (".." in dot_pat and port == ":80") else ("medium" if ".." in dot_pat else "easy")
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
        ref = f"{rng.choice(TAGS)} #{rng.randint(100, 99999)}"
        mode = rng.choice(["missing_url", "missing_level", "missing_both"])
        if mode == "missing_url":
            inp = {"context": f"{ref} url blank", "normalization_level": "rfc3986_syntax"}
            missing = ["url"]
        elif mode == "missing_level":
            u = f"HTTP://Example.COM/a/../b/{rng.randint(1, 999)}"
            inp = {"context": f"{ref} {u}", "url": u}
            missing = ["normalization_level"]
        else:
            inp = {"context": f"{ref} empty"}
            missing = ["normalization_level", "url"]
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
