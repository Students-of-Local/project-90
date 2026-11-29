#!/usr/bin/env python3
"""Deterministic generator for idna-to-ascii (IDNA2008 RFC 5891 + UTS #46 non-transitional)."""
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

_spec = importlib.util.spec_from_file_location("_idna_chk", Path(__file__).with_name("check.py"))
assert _spec and _spec.loader
_chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_chk)
to_ascii_idna2008 = _chk.to_ascii_idna2008

FAMILY_ID = "idna-to-ascii"
SOURCE_URL = "https://www.rfc-editor.org/rfc/rfc5891"
SOURCE_VERSION = "RFC 5891; UTS #46 non-transitional; RFC 3492; idna==3.20"
STANDARD_REF = "RFC 5891; UTS #46 (non-transitional); RFC 3492"
LICENSE_STR = "MIT (synthetic generator + idna BSD-3-Clause; RFC 2606 domains)"

LABELS_VALID = [
    "münchen", "bücher", "straße", "groß", "faß", "café", "résumé", "naïve", "über",
    "crème", "garçon", "niño", "españa", "são", "kraków", "łódź", "zürich", "göteborg",
    "malmö", "århus", "københavn", "reykjavík", "praha", "český",
    "αθήνα", "βόλος", "λόγος", "τεστ",
    "пример", "москва", "тест", "почта", "книга",
    "例え", "東京", "大阪", "テスト", "日本語",
    "테스트", "서울", "한글",
    "例子", "测试", "北京", "上海",
    "مثال", "تجربة",
]
INVALID_LABELS = [
    "bad_underscore", "-leadinghyphen", "trailinghyphen-", "ab--cd", "emoji😀", "space test", "foo/bar",
]
TLDS = ["example.com", "example.org", "example.net", "example", "test"]
DNS_TAGS = ["DNS", "TLS", "Cert", "Zone", "Mail", "Vhost"]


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
        is_bad = rng.random() < 0.14
        tld = rng.choice(TLDS)
        if is_bad:
            lbl = rng.choice(INVALID_LABELS)
            dom = f"{lbl}{rng.randint(1, 999)}.{tld}"
            exp = to_ascii_idna2008(dom)
            if exp["valid"]:
                continue
            diff = "hard"
        else:
            lbl = rng.choice(LABELS_VALID)
            sub = f"{lbl}-{rng.randint(1, 999)}" if rng.random() < 0.7 else f"{lbl}{rng.randint(1, 99)}"
            if rng.random() < 0.25:
                sub = sub.upper()  # tests UTS #46 case mapping
            dom = f"{sub}.{tld}"
            exp = to_ascii_idna2008(dom)
            if not exp["valid"]:
                continue
            diff = "hard" if ("ß" in lbl or "ς" in lbl) else ("medium" if not lbl.isascii() else "easy")

        tag = f"{rng.choice(DNS_TAGS)} #{rng.randint(100, 99999)}"
        inp = {"context": f"{tag} host {dom}", "domain": dom, "uts46_mode": "non_transitional"}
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
        tag = f"{rng.choice(DNS_TAGS)} #{rng.randint(100, 99999)}"
        mode = rng.choice(["missing_domain", "missing_mode", "missing_both"])
        if mode == "missing_domain":
            inp = {"context": f"{tag} host blank", "uts46_mode": "non_transitional"}
            missing = ["domain"]
        elif mode == "missing_mode":
            dom = f"{rng.choice(LABELS_VALID)}-{rng.randint(1, 999)}.example.com"
            inp = {"context": f"{tag} host {dom}", "domain": dom}
            missing = ["uts46_mode"]
        else:
            inp = {"context": f"{tag} empty"}
            missing = ["domain", "uts46_mode"]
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
