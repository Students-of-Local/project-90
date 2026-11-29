"""Generator for icd10cm-code-validate (CMS/CDC ICD-10-CM FY2027 order file, effective 2026-10-01)."""
from __future__ import annotations

import gzip
import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import DATA_DIR, build_instance, make_sendback_expected, normalize_input_key  # noqa: E402

FAMILY_ID = "icd10cm-code-validate"
STANDARD_REF = "CMS/CDC ICD-10-CM FY2027 Official Order File (effective 2026-10-01)"
SOURCE_URL = "https://www.cms.gov/files/zip/2027-code-descriptions-tabular-order.zip"
SOURCE_VERSION = "ICD-10-CM FY2027 (effective 2026-10-01)"
LICENSE_STR = "Public Domain (CMS/CDC U.S. Government work)"


def _load_table() -> tuple[list[tuple[str, bool]], set[str]]:
    raw = gzip.decompress((DATA_DIR / "icd10cm-fy2027-order.tsv.gz").read_bytes()).decode("utf-8")
    items: list[tuple[str, bool]] = []
    all_codes: set[str] = set()
    for line in raw.splitlines():
        if not line:
            continue
        c, f = line.split("\t")
        items.append((c, f == "1"))
        all_codes.add(c)
    return items, all_codes


def _fmt(nodot: str) -> str:
    return f"{nodot[:3]}.{nodot[3:]}" if len(nodot) > 3 else nodot


def _messy_code(nodot: str, rng: random.Random) -> str:
    dotted = _fmt(nodot)
    forms = [
        dotted,
        dotted.lower(),
        nodot,
        nodot.lower(),
        f"  {dotted.lower()} ",
        f"{nodot[:3]} {nodot[3:]}" if len(nodot) > 3 else f" {nodot} ",
        f"{nodot[:3]}-{nodot[3:]}" if len(nodot) > 3 else dotted.lower(),
    ]
    return rng.choice(forms)


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    used = set(exclude_norm_inputs or set())
    is_sealed = split == "sealed"
    items, all_codes = _load_table()

    # Partition strictly by first letter so public (A-M) and sealed (N-Z) are 100% disjoint
    if is_sealed:
        pool = [x for x in items if x[0][0] >= "N"]
    else:
        pool = [x for x in items if x[0][0] <= "M"]

    billable_pool = [c for c, b in pool if b]
    header_pool = [c for c, b in pool if not b]

    n_incomplete = max(2, round(count * 0.08))
    rows: list[dict[str, Any]] = []
    idx = 0
    attempts = 0

    while len(rows) < count:
        attempts += 1
        if attempts > count * 40:
            raise RuntimeError(f"{FAMILY_ID}: too many attempts for {split}")

        is_inc = len(rows) < n_incomplete
        if is_inc:
            inp: dict[str, Any] = {
                "code_text": rng.choice([None, "", "   "]),
                "fiscal_year": "FY2027",
                "record_ref": f"{'SEAL' if is_sealed else 'PUB'}-{rng.randint(10000, 99999)}",
            }
            expected: Any = make_sendback_expected(["code_text"])
            diff = "hard"
        else:
            kind = rng.choices(["billable", "header", "invalid"], weights=[52, 26, 22])[0]
            if kind == "billable":
                c = rng.choice(billable_pool)
                raw_txt = _messy_code(c, rng)
                expected = {"code": _fmt(c), "billable": True, "valid": True}
                diff = "easy" if raw_txt == _fmt(c) else "medium"
            elif kind == "header":
                c = rng.choice(header_pool)
                raw_txt = _messy_code(c, rng)
                expected = {"code": _fmt(c), "billable": False, "valid": True}
                diff = "medium"
            else:
                # Realistic invalid code: non-existent suffix, invalid chapter U/O/bad char, or mutated valid code
                base = rng.choice(billable_pool)
                inv_mode = rng.choice(["bad_suffix", "bad_letter", "too_short", "bad_7th"])
                if inv_mode == "bad_suffix":
                    cand = base[:3] + "9999"
                elif inv_mode == "bad_letter":
                    cand = ("U" if not is_sealed else "W") + f"{rng.randint(10, 99)}.{rng.randint(10, 99)}"
                elif inv_mode == "too_short":
                    cand = base[:2]
                else:
                    cand = base[:3] + "99Z"
                nodot_cand = cand.replace(".", "").upper()
                if nodot_cand in all_codes:
                    continue
                raw_txt = cand.lower() if rng.random() < 0.5 else cand
                expected = {"code": None, "billable": False, "valid": False}
                diff = "hard"
            inp = {"code_text": raw_txt, "fiscal_year": "FY2027"}

        nk = normalize_input_key(inp)
        if nk in used:
            continue
        used.add(nk)
        idx += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=idx,
                inp=inp,
                expected=expected,
                incomplete=is_inc,
                difficulty=diff,
                standard_ref=STANDARD_REF,
                generator_path=Path(__file__),
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )
    return rows
