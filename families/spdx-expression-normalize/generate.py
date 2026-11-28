#!/usr/bin/env python3
"""Deterministic generator for spdx-expression-normalize (SPDX v3.0.1 Annex + SPDX List v3.29.0)."""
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

FAMILY_ID = "spdx-expression-normalize"
SOURCE_URL = "https://spdx.github.io/spdx-spec/v3.0.1/annexes/spdx-license-expressions/"
SOURCE_VERSION = "SPDX v3.0.1; SPDX License List v3.29.0 (2026-09-16)"
STANDARD_REF = "SPDX v3.0.1 License Expressions; List v3.29.0"
LICENSE_STR = "MIT (synthetic generator) + CC0-1.0 SPDX License List"

SINGLE_PHRASES: list[tuple[str, str]] = [
    ("MIT License", "MIT"),
    ("Expat / MIT", "MIT"),
    ("Apache 2", "Apache-2.0"),
    ("Apache License version 2.0", "Apache-2.0"),
    ("Apache v2.0", "Apache-2.0"),
    ("3-clause BSD", "BSD-3-Clause"),
    ("New BSD (3-clause)", "BSD-3-Clause"),
    ("2-clause BSD", "BSD-2-Clause"),
    ("Simplified BSD (2-clause)", "BSD-2-Clause"),
    ("Zero-Clause BSD", "0BSD"),
    ("ISC License", "ISC"),
    ("Mozilla Public License 2.0", "MPL-2.0"),
    ("MPL v2.0", "MPL-2.0"),
    ("GNU GPLv2 only", "GPL-2.0-only"),
    ("GPL v2 or later", "GPL-2.0-or-later"),
    ("GPLv3 only", "GPL-3.0-only"),
    ("GPL v3 or any later version", "GPL-3.0-or-later"),
    ("LGPL 2.1 only", "LGPL-2.1-only"),
    ("LGPL v2.1 or later", "LGPL-2.1-or-later"),
    ("LGPLv3 or later", "LGPL-3.0-or-later"),
    ("AGPL 3.0 only", "AGPL-3.0-only"),
    ("AGPLv3 or later", "AGPL-3.0-or-later"),
    ("Creative Commons Zero 1.0", "CC0-1.0"),
    ("CC BY 4.0", "CC-BY-4.0"),
    ("CC BY-SA 4.0", "CC-BY-SA-4.0"),
    ("The Unlicense", "Unlicense"),
    ("zlib License", "Zlib"),
    ("Boost Software License 1.0", "BSL-1.0"),
    ("Eclipse Public License 2.0", "EPL-2.0"),
    ("EUPL 1.2", "EUPL-1.2"),
    ("PostgreSQL License", "PostgreSQL"),
]
REPOS = ["pkg", "crate", "wheel", "module", "lib", "sdk"]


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
    while len(rows) < complete_target and attempts < count * 60:
        attempts += 1
        kind = rng.choices(["single", "dual_or", "conj_and", "triple"], weights=[35, 35, 20, 10])[0]
        if kind == "single":
            p1, s1 = rng.choice(SINGLE_PHRASES)
            text = (f"Terms: {p1}." if split == "sealed" else rng.choice([f"Licensed under {p1}.", f"License: {p1}", f"Released under the {p1}."]))
            exp = s1
            diff = "easy"
        elif kind == "dual_or":
            (p1, s1), (p2, s2) = rng.sample(SINGLE_PHRASES, 2)
            if s1 == s2:
                continue
            text = (f"Choose {p1} or {p2}." if split == "sealed" else rng.choice([
                f"Dual-licensed under {p1} or {p2}.",
                f"{p1} / {p2} (your choice)",
                f"Available under either {p1} or {p2}.",
            ]))
            exp = f"{s1} OR {s2}"
            diff = "medium"
        elif kind == "conj_and":
            (p1, s1), (p2, s2) = rng.sample(SINGLE_PHRASES, 2)
            if s1 == s2:
                continue
            text = (f"Requires {p1} together with {p2}." if split == "sealed" else rng.choice([
                f"Combines code under {p1} and {p2}.",
                f"Both {p1} and {p2} apply.",
            ]))
            exp = f"{s1} AND {s2}"
            diff = "medium"
        else:
            (p1, s1), (p2, s2), (p3, s3) = rng.sample(SINGLE_PHRASES, 3)
            if len({s1, s2, s3}) < 3:
                continue
            text = (f"Core: {p1} or {p2}; extra file: {p3}." if split == "sealed" else f"Main code: {p1} or {p2}; bundled asset under {p3}.")
            exp = f"({s1} OR {s2}) AND {s3}"
            diff = "hard"

        tag = f"{rng.choice(['dep', 'art', 'mod', 'bin'] if split == 'sealed' else REPOS)}-{rng.randint(10, 9999)}"
        inp = {"context": f"Audit {tag}" if split == "sealed" else f"SBOM {tag}", "license_text": text, "spdx_version": "3.29.0"}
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
        tag = f"{rng.choice(REPOS)}-{rng.randint(10, 9999)}"
        mode = rng.choice(["missing_text", "missing_ver", "missing_both"])
        if mode == "missing_text":
            inp = {"context": f"SBOM {tag} no LICENSE file", "spdx_version": "3.29.0"}
            missing = ["license_text"]
        elif mode == "missing_ver":
            p1, _ = rng.choice(SINGLE_PHRASES)
            inp = {"context": f"SBOM {tag}", "license_text": f"Licensed under {p1}."}
            missing = ["spdx_version"]
        else:
            inp = {"context": f"SBOM {tag} blank"}
            missing = ["license_text", "spdx_version"]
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
