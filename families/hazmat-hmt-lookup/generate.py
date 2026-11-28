"""Generator for hazmat-hmt-lookup (49 CFR 172.101 HMT + 49 CFR 172.202 basic description)."""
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

FAMILY_ID = "hazmat-hmt-lookup"
STANDARD_REF = "49 CFR 172.101 Hazardous Materials Table & 49 CFR 172.202 Basic Description Order"
SOURCE_URL = "https://www.ecfr.gov/current/title-49/subtitle-B/chapter-I/subchapter-C/part-172/subpart-B/section-172.101"
SOURCE_VERSION = "eCFR Title 49 up_to_date_as_of 2026-11-25 (amended 2026-11-12)"
LICENSE_STR = "Public Domain (17 U.S.C. 105, U.S. Code of Federal Regulations via eCFR)"


def _load_hmt() -> tuple[list[dict[str, str]], list[tuple[str, list[dict[str, str]]]]]:
    rows = json.loads(gzip.decompress((DATA_DIR / "cfr49-172-101-hmt.json.gz").read_bytes()))
    by_un: dict[str, list[dict[str, str]]] = {}
    for r in rows:
        # Exclude rows with footnote symbols or ambiguous special characters in PG
        pg = r["packing_group"].strip()
        if pg not in {"", "I", "II", "III"}:
            continue
        by_un.setdefault(r["un"], []).append({
            "un": r["un"],
            "proper_shipping_name": r["proper_shipping_name"],
            "hazard_class": r["hazard_class"],
            "packing_group": pg or None,
        })
    singles: list[dict[str, str]] = []
    multis_by_pg: list[tuple[str, list[dict[str, str]]]] = []
    for un, ents in sorted(by_un.items()):
        if not un.startswith("UN"):
            continue
        if len(ents) == 1:
            singles.append(ents[0])
        else:
            # Multi-entry UNs where packing_group uniquely discriminates every entry
            pgs = [e["packing_group"] for e in ents]
            if all(pgs) and len(pgs) == len(set(pgs)):
                multis_by_pg.append((un, ents))
    return singles, multis_by_pg


def _fmt_bd(e: dict[str, Any]) -> str:
    parts = [e["un"], e["proper_shipping_name"], e["hazard_class"]]
    if e["packing_group"]:
        parts.append(f"PG {e['packing_group']}")
    return ", ".join(parts)


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    used = set(exclude_norm_inputs or set())
    is_sealed = split == "sealed"
    singles, multis = _load_hmt()

    # Disjoint UN number ranges between public (< 2200) and sealed (>= 2200)
    if is_sealed:
        s_pool = [e for e in singles if int(e["un"][2:]) >= 2200]
        m_pool = [(u, es) for u, es in multis if int(u[2:]) >= 2200]
    else:
        s_pool = [e for e in singles if int(e["un"][2:]) < 2200]
        m_pool = [(u, es) for u, es in multis if int(u[2:]) < 2200]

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
            # Multi-entry UN with missing packing_group_basis OR missing shipping_paper_text
            if rng.random() < 0.75:
                un, _ = rng.choice(m_pool)
                txt = (
                    f"Freight order #{rng.randint(1000,9999)}: drums tagged {un} ready for ground dispatch."
                    if is_sealed
                    else f"BOL #{rng.randint(1000,9999)} — pallet contains material {un}, 4 x 55-gal drums."
                )
                inp: dict[str, Any] = {"shipping_paper_text": txt, "packing_group_basis": None}
                expected: Any = make_sendback_expected(["packing_group_basis"])
            else:
                inp = {"shipping_paper_text": None, "packing_group_basis": "PG II"}
                expected = make_sendback_expected(["shipping_paper_text"])
            diff = "hard"
        else:
            use_multi = rng.random() < 0.35
            if use_multi:
                un, ents = rng.choice(m_pool)
                e = rng.choice(ents)
                pg_basis = f"PG {e['packing_group']}"
                diff = "medium"
            else:
                e = rng.choice(s_pool)
                un = e["un"]
                pg_basis = "unique_table_entry"
                diff = "easy"

            un_display = un if rng.random() < 0.6 else f"UN {un[2:]}"
            qty = f"{rng.choice([20, 50, 120, 200, 450])} {rng.choice(['kg', 'L'])}"
            if not is_sealed:
                templates = [
                    f"Shipping paper ref {rng.randint(100,999)}: {un_display}, quantity {qty}, ground carrier.",
                    f"Dock manifest line: {qty} sealed steel drums bearing ID {un_display}.",
                    f"Hazmat tender ({rng.randint(10,99)}A): product coded {un_display} ({qty}) for highway transit.",
                ]
            else:
                templates = [
                    f"Waybill {rng.randint(1000,9999)}: consignment {un_display}, total net {qty}, road freight.",
                    f"Warehouse release {rng.randint(10,99)}Z: {qty} fiberboard boxes marked {un_display}.",
                    f"Carrier pick-up ticket: hazardous lot {un_display}, volume/mass {qty}.",
                ]
            inp = {"shipping_paper_text": rng.choice(templates), "packing_group_basis": pg_basis}
            expected = {
                "un": e["un"],
                "proper_shipping_name": e["proper_shipping_name"],
                "hazard_class": e["hazard_class"],
                "packing_group": e["packing_group"],
                "basic_description": _fmt_bd(e),
            }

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
