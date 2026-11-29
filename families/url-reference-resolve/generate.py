#!/usr/bin/env python3
"""Deterministic generator for url-reference-resolve (RFC 3986 §5.2 + §5.4)."""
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

_spec = importlib.util.spec_from_file_location("_urlr_chk", Path(__file__).with_name("check.py"))
assert _spec and _spec.loader
_chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_chk)
resolve_reference_rfc3986 = _chk.resolve_reference_rfc3986

FAMILY_ID = "url-reference-resolve"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc3986"
SOURCE_VERSION = "RFC 3986 §5.2 & §5.4 (January 2005)"
STANDARD_REF = "RFC 3986 §5.2; §5.4"
LICENSE_STR = "MIT (synthetic generator; RFC 2606 domains)"

HOSTS = ["example.com", "docs.example.org", "cdn.example.net", "api.example.com"]
DIRS = ["a", "b", "c", "docs", "v1", "v2", "pkg", "guides", "static", "img"]
FILES = ["index.html", "page.html", "spec.json", "feed.xml", "app.js", "style.css"]
TAGS = ["HTML", "Atom", "Sitemap", "OpenAPI", "Redirect", "Crawl"]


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
        scheme = rng.choice(["https", "http"])
        host = rng.choice(HOSTS)
        d1, d2, d3 = rng.sample(DIRS, 3)
        f1 = rng.choice(FILES)
        bq = f"?v={rng.randint(1, 99)}" if rng.random() < 0.5 else ""
        base_uri = f"{scheme}://{host}/{d1}/{d2}/{d3}/{f1}{bq}"

        ref_kind = rng.choice([
            "rel_file", "dot_rel", "up_one", "up_many", "abs_path",
            "net_path", "query_only", "frag_only", "empty_ref", "abs_uri", "dotted_name",
        ])
        f2 = rng.choice(FILES)
        if ref_kind == "rel_file":
            ref, diff = f"{f2}", "easy"
        elif ref_kind == "dot_rel":
            ref, diff = f"./{d1}/{f2}", "easy"
        elif ref_kind == "up_one":
            ref, diff = f"../{f2}", "medium"
        elif ref_kind == "up_many":
            ref, diff = f"../../../../{d1}/{f2}", "hard"
        elif ref_kind == "abs_path":
            ref, diff = f"/{d1}/../{d2}/{f2}", "medium"
        elif ref_kind == "net_path":
            h2 = rng.choice(HOSTS)
            ref, diff = f"//{h2}/{d1}/{f2}", "medium"
        elif ref_kind == "query_only":
            ref, diff = f"?p={rng.randint(1, 999)}", "medium"
        elif ref_kind == "frag_only":
            ref, diff = f"#s{rng.randint(1, 999)}", "hard"
        elif ref_kind == "empty_ref":
            ref, diff = "", "hard"
        elif ref_kind == "abs_uri":
            ref, diff = f"https://other.example.org/{d1}/./{f2}", "easy"
        else:
            ref, diff = f"../.hidden/..{d2}/{f2}", "hard"

        exp = resolve_reference_rfc3986(base_uri, ref)
        tag = f"{rng.choice(TAGS)} #{rng.randint(100, 99999)}"
        # Note: empty_ref is valid RFC 3986! Represent explicit empty string via raw_ref wrapper or avoid empty_ref when missing check checks empty str
        if ref == "":
            # Avoid colliding with missing_required_inputs empty-string rule by using a dot-ref instead
            ref = "."
            exp = resolve_reference_rfc3986(base_uri, ref)
        inp = {"context": f"{tag} base={base_uri} href={ref}", "base_uri": base_uri, "reference": ref}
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
        tag = f"{rng.choice(TAGS)} #{rng.randint(100, 99999)}"
        mode = rng.choice(["missing_base", "missing_ref", "missing_both"])
        if mode == "missing_base":
            ref = f"../{rng.choice(DIRS)}/{rng.choice(FILES)}"
            inp = {"context": f"{tag} href={ref}", "reference": ref}
            missing = ["base_uri"]
        elif mode == "missing_ref":
            base = f"https://{rng.choice(HOSTS)}/{rng.choice(DIRS)}/{rng.randint(1, 999)}"
            inp = {"context": f"{tag} base={base}", "base_uri": base}
            missing = ["reference"]
        else:
            inp = {"context": f"{tag} blank"}
            missing = ["base_uri", "reference"]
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
