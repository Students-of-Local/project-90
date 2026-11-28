#!/usr/bin/env python3
"""Deterministic generator for semver-precedence-sort (SemVer 2.0.0 §2, §9–§11)."""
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

_spec = importlib.util.spec_from_file_location("_sv_chk", Path(__file__).with_name("check.py"))
assert _spec and _spec.loader
_chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_chk)
sort_semver_list = _chk.sort_semver_list

FAMILY_ID = "semver-precedence-sort"
SOURCE_URL = "https://semver.org/spec/v2.0.0.html"
SOURCE_VERSION = "Semantic Versioning 2.0.0"
STANDARD_REF = "SemVer 2.0.0 §2, §9–§11"
LICENSE_STR = "MIT (synthetic generator)"

PRERELEASES = ["alpha", "alpha.1", "alpha.2", "alpha.10", "alpha.beta", "beta", "beta.2", "beta.11", "rc.1", "rc.2", "0.3.7", "x.7.z.92"]
BAD_VERSIONS = [
    "v1.2.3", "01.2.3", "1.02.3", "1.2", "1.2.3.4", "1.2.3-01", "1.2.3-", "1.2.3+", "1.2.3-alpha..1", "latest",
]
PKGS = ["core-sdk", "http-client", "cli-tool", "auth-lib", "db-driver", "ui-kit"]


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
    is_sealed = split == "sealed"
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        maj = rng.randint(5, 12) if is_sealed else rng.randint(0, 3)
        min_v = rng.randint(13, 29) if is_sealed else rng.randint(0, 12)
        pat = rng.randint(16, 40) if is_sealed else rng.randint(0, 15)
        core = f"{maj}.{min_v}.{pat}"
        valid_pool: list[str] = [core]
        for pre in rng.sample(PRERELEASES, rng.choice([3, 4, 5])):
            v = f"{core}-{pre}"
            if rng.random() < 0.2:
                v += f"+build.{rng.randint(1, 99)}"
            valid_pool.append(v)
        valid_pool.append(f"{maj}.{min_v + 1}.0-alpha.1")
        valid_pool.append(f"{maj}.{min_v + 1}.0")
        inv_pool = rng.sample(BAD_VERSIONS, rng.choice([1, 2]))
        combined = valid_pool + inv_pool
        rng.shuffle(combined)
        exp = sort_semver_list(combined)
        pkg = f"{rng.choice(PKGS)}-{rng.randint(10, 999)}"
        inp = {"context": f"Releases for {pkg}", "versions": combined, "order": "ascending"}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        diff = "hard" if any("+" in x or "beta.11" in x or "alpha.10" in x for x in combined) else "medium"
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
        pkg = f"{rng.choice(PKGS)}-{rng.randint(10, 999)}"
        mode = rng.choice(["missing_order", "missing_versions", "missing_both"])
        if mode == "missing_order":
            inp = {"context": f"Releases for {pkg}", "versions": ["1.0.0", "1.0.0-alpha"]}
            missing = ["order"]
        elif mode == "missing_versions":
            inp = {"context": f"Releases for {pkg} empty", "order": "ascending"}
            missing = ["versions"]
        else:
            inp = {"context": f"Releases for {pkg} blank"}
            missing = ["order", "versions"]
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
