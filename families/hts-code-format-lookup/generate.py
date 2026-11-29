"""Generator for hts-code-format-lookup (USITC HTS 2026 Revision 23)."""
from __future__ import annotations

import gzip
import json
import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import DATA_DIR, build_instance, make_sendback_expected, normalize_input_key  # noqa: E402

FAMILY_ID = "hts-code-format-lookup"
STANDARD_REF = "USITC Harmonized Tariff Schedule of the United States (2026 Revision 23)"
SOURCE_URL = "https://hts.usitc.gov/"
SOURCE_VERSION = "2026HTSRev23 (Revision 23 (2026), effective 2026-11-10)"
LICENSE_STR = "Public Domain (USITC Harmonized Tariff Schedule of the United States)"


def _load_hts() -> dict[str, str]:
    return json.loads(gzip.decompress((DATA_DIR / "hts-2026-rev23.json.gz").read_bytes()))


def _loose_form(code: str, rng: random.Random) -> str:
    d = code.replace(".", "")
    forms = [
        code,
        f"{d[:4]}.{d[4:6]}.{d[6:]}",   # 4.2.4 common customs form e.g. 8471.30.0100
        f"{d[:6]} {d[6:]}",            # 6 + 4 space
        d,                             # raw 10 digits
        f"{d[:4]}-{d[4:6]}-{d[6:8]}-{d[8:]}",
        f"  {d[:4]} {d[4:6]} {d[6:]} ",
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
    hts = _load_hts()

    # Disjoint chapters: public chapters 01..59, sealed chapters 60..99
    if is_sealed:
        pool = [(k, v) for k, v in hts.items() if int(k[:2]) >= 60]
    else:
        pool = [(k, v) for k, v in hts.items() if int(k[:2]) < 60]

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
                "hts_text": rng.choice([None, "", "  "]),
                "edition": "2026HTSRev23",
                "entry_ref": f"{'S' if is_sealed else 'P'}-{rng.randint(10000,99999)}",
            }
            expected: Any = make_sendback_expected(["hts_text"])
            diff = "hard"
        else:
            if rng.random() < 0.78:
                code, desc = rng.choice(pool)
                raw = _loose_form(code, rng)
                expected = {
                    "hts_code": code,
                    "digits_10": code.replace(".", ""),
                    "description": desc,
                    "exists": True,
                }
                diff = "easy" if raw == code else "medium"
            else:
                # Non-existent 10-digit number or truncated 8-digit code
                if rng.random() < 0.7:
                    ch = rng.randint(60, 97) if is_sealed else rng.randint(1, 59)
                    cand_d = f"{ch:02d}{rng.randint(80,99)}{rng.randint(80,99)}{rng.randint(80,99)}{rng.randint(81,99)}"
                    cand_fmt = f"{cand_d[:4]}.{cand_d[4:6]}.{cand_d[6:8]}.{cand_d[8:]}"
                    if cand_fmt in hts:
                        continue
                    raw = _loose_form(cand_fmt, rng)
                    expected = {"hts_code": cand_fmt, "digits_10": cand_d, "description": None, "exists": False}
                else:
                    code, _ = rng.choice(pool)
                    raw = code[:10]  # 8 digits only (missing statistical suffix)
                    expected = {"hts_code": None, "digits_10": None, "description": None, "exists": False}
                diff = "hard"
            inp = {"hts_text": raw, "edition": "2026HTSRev23"}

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
