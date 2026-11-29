#!/usr/bin/env python3
"""Deterministic generator for bcp47-tag-canonicalize (RFC 5646 + IANA Registry 2026-11-18)."""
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

_spec = importlib.util.spec_from_file_location("_bcp_chk", Path(__file__).with_name("check.py"))
assert _spec and _spec.loader
_chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_chk)
canonicalize_bcp47 = _chk.canonicalize_bcp47
load_iana_registry = _chk.load_iana_registry

FAMILY_ID = "bcp47-tag-canonicalize"
SOURCE_URL = "https://www.iana.org/assignments/language-subtag-registry/language-subtag-registry"
SOURCE_VERSION = "BCP 47 / RFC 5646; IANA Language Subtag Registry File-Date 2026-11-18"
STANDARD_REF = "RFC 5646 §2.1.1; §4.5"
LICENSE_STR = "MIT (synthetic generator) + IANA Public Registry"

LANGS = ["en", "zh", "es", "fr", "de", "pt", "sr", "uz", "az", "ar", "ja", "ko", "ru", "nl", "it", "sv", "nb", "pl", "tr", "vi"]
SCRIPTS = ["Latn", "Cyrl", "Hans", "Hant", "Arab", "Jpan", "Kore", "Deva", "Grek", "Hebr"]
REGIONS = ["US", "GB", "CA", "CN", "TW", "HK", "BR", "PT", "MX", "ES", "DE", "AT", "CH", "FR", "BE", "RS", "JP", "KR", "419", "001"]
DEPRECATED_PAIRS = [
    ("iw", "IL"), ("in", "ID"), ("ji", "US"), ("mo", "MD"), ("jw", "ID"),
    ("en", "BU"), ("pt", "TP"), ("de", "DD"), ("fr", "ZR"), ("en", "FX"),
]
GRANDFATHERED = ["i-klingon", "art-lojban", "zh-guoyu", "zh-hakka", "zh-xiang", "sgn-BE-FR", "sgn-BE-NL", "sgn-CH-DE", "no-bok", "no-nyn"]
EXTLANGS = [("zh", "cmn", "Hans", "CN"), ("zh", "yue", "Hant", "HK"), ("ar", "arb", None, "EG"), ("ms", "zsm", None, "MY")]
HEADERS = ["Accept-Language", "Content-Language", "xml:lang", "locale", "lang"]


def _mess_case(rng: random.Random, tag: str) -> str:
    style = rng.choice(["upper", "lower", "underscore", "mixed"])
    if style == "upper":
        return tag.upper()
    if style == "lower":
        return tag.lower()
    if style == "underscore":
        return tag.replace("-", "_")
    return "-".join(p.upper() if i % 2 == 0 else p.lower() for i, p in enumerate(tag.split("-")))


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
        kind = rng.choices(["lang_reg", "lang_script_reg", "deprecated", "grandfathered", "extlang", "ext_sort"], weights=[30, 25, 18, 8, 9, 10])[0]
        if kind == "lang_reg":
            base = f"{rng.choice(LANGS)}-{rng.choice(REGIONS)}"
            diff = "easy"
        elif kind == "lang_script_reg":
            base = f"{rng.choice(LANGS)}-{rng.choice(SCRIPTS)}-{rng.choice(REGIONS)}"
            diff = "medium"
        elif kind == "deprecated":
            l, r = rng.choice(DEPRECATED_PAIRS)
            base = f"{l}-{r}" if rng.random() < 0.7 else l
            diff = "hard"
        elif kind == "grandfathered":
            base = rng.choice(GRANDFATHERED)
            diff = "hard"
        elif kind == "extlang":
            l, e, s, r = rng.choice(EXTLANGS)
            base = f"{l}-{e}-{s}-{r}" if s else f"{l}-{e}-{r}"
            diff = "hard"
        else:
            # Unsorted extension singletons (e.g. u-... before t-...)
            l, r = rng.choice(LANGS), rng.choice(REGIONS)
            base = f"{l}-{r}-u-ca-gregory-a-ext{rng.randint(1, 9)}"
            diff = "hard"

        raw = _mess_case(rng, base)
        exp = canonicalize_bcp47(raw)
        if exp is None:
            continue
        hdr = rng.choice(HEADERS)
        rid = rng.randint(100, 99999)
        inp = {"context": f"req={rid} {hdr}: {raw}", "tag_text": raw, "canonical_form": "rfc5646_canonical"}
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
        rid = rng.randint(100, 99999)
        hdr = rng.choice(HEADERS)
        mode = rng.choice(["missing_tag", "missing_form", "missing_both"])
        if mode == "missing_tag":
            inp = {"context": f"req={rid} {hdr}: (empty)", "canonical_form": "rfc5646_canonical"}
            missing = ["tag_text"]
        elif mode == "missing_form":
            raw = f"{rng.choice(LANGS).upper()}_{rng.choice(REGIONS).lower()}"
            inp = {"context": f"req={rid} {hdr}: {raw}", "tag_text": raw}
            missing = ["canonical_form"]
        else:
            inp = {"context": f"req={rid} blank"}
            missing = ["canonical_form", "tag_text"]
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
