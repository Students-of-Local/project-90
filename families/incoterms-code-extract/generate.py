"""Synthetic generator for incoterms-code-extract (Incoterms 2020 11 three-letter codes).

Only the 11 public ICC three-letter rule codes and named-place extraction are graded;
copyrighted rule text and risk allocation are out of scope.
"""
from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import build_instance, make_sendback_expected, normalize_input_key  # noqa: E402

FAMILY_ID = "incoterms-code-extract"
STANDARD_REF = "Incoterms 2020 (ICC — 11 public three-letter codes; extraction only)"
SOURCE_URL = "https://iccwbo.org/business-solutions/incoterms-rules/"
SOURCE_VERSION = "Incoterms 2020 (ICC Publication No. 723E; public 11-code set)"
LICENSE_STR = "Factual 11-code identifier set (ICC Incoterms 2020); no copyrighted rule text included"

RULES: list[tuple[str, str, bool]] = [
    ("EXW", "Ex Works", False),
    ("FCA", "Free Carrier", False),
    ("CPT", "Carriage Paid To", False),
    ("CIP", "Carriage and Insurance Paid To", False),
    ("DAP", "Delivered at Place", False),
    ("DPU", "Delivered at Place Unloaded", False),
    ("DDP", "Delivered Duty Paid", False),
    ("FAS", "Free Alongside Ship", True),
    ("FOB", "Free on Board", True),
    ("CFR", "Cost and Freight", True),
    ("CIF", "Cost, Insurance and Freight", True),
]

PUB_PORTS = ["Port of Rotterdam", "Port of Hamburg", "Port of Savannah", "Port of Busan", "Port of Yokohama", "Port of Antwerp", "Port of Valencia", "Port of Tacoma"]
PUB_INLAND = ["Chicago Warehouse 4", "Frankfurt Freight Depot", "Milan Distribution Hub", "Toronto Logistics Park", "Osaka Industrial Park", "Lyon Rail Terminal", "Dallas Hub B", "Munich Plant 2"]

SEAL_PORTS = ["Port of Felixstowe", "Port of Genoa", "Port of Houston", "Port of Singapore", "Port of Kobe", "Port of Gothenburg", "Port of Bilbao", "Port of Seattle"]
SEAL_INLAND = ["Atlanta Depot 9", "Stuttgart Cargo Center", "Bologna Fulfillment Dock", "Montreal Rail Yard", "Nagoya Assembly Plant", "Toulouse Air Park", "Denver Cross-Dock", "Zurich Bonded Store"]

DISTRACTOR_CODES = ["USD", "EUR", "GBP", "JPY", "NET", "PO", "SKU", "ETA"]


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    used = set(exclude_norm_inputs or set())
    is_sealed = split == "sealed"

    ports = SEAL_PORTS if is_sealed else PUB_PORTS
    inlands = SEAL_INLAND if is_sealed else PUB_INLAND

    n_incomplete = max(2, round(count * 0.08))
    rows: list[dict[str, Any]] = []
    idx = 0
    attempts = 0

    while len(rows) < count:
        attempts += 1
        if attempts > count * 40:
            raise RuntimeError(f"{FAMILY_ID}: too many attempts for {split}")

        is_inc = len(rows) < n_incomplete
        code, full_name, is_sea = rng.choice(RULES)
        place = rng.choice(ports if is_sea else inlands)
        ccy = rng.choice(["USD", "EUR", "GBP"])
        amt = rng.randint(12000, 185000)
        po_num = f"{'PO-S' if is_sealed else 'PO-P'}-{rng.randint(10000, 99999)}"
        distract = rng.choice(DISTRACTOR_CODES)

        style = rng.choices(["explicit_code", "prose_spelled", "prose_mixed"], weights=[38, 34, 28])[0]

        if is_inc:
            miss = rng.choice([["place_clause"], ["place_clause"], ["po_text"]])
            po_txt = f"Order {po_num}: total {amt} {ccy}, terms {code} (Incoterms 2020), ref {distract}."
            inp: dict[str, Any] = {
                "po_text": None if "po_text" in miss else po_txt,
                "place_clause": None if "place_clause" in miss else f"Named point: {place}",
            }
            expected: Any = make_sendback_expected(miss)
            diff = "hard"
        else:
            if not is_sealed:
                if style == "explicit_code":
                    po_txt = f"Purchase Order {po_num} ({amt} {ccy}): Shipping terms {code} {place}, Incoterms 2020."
                    p_clause = f"Delivery point: {place}"
                    diff = "easy"
                elif style == "prose_spelled":
                    po_txt = f"Commercial order {po_num} totaling {amt} {ccy} ({distract} 30). Seller ships under {full_name} per Incoterms 2020 rules."
                    p_clause = f"Goods shall be handed over at {place} prior to vessel cutoff."
                    diff = "medium"
                else:
                    po_txt = f"Buyer confirms {po_num} for {amt} {ccy}; trade term agreed as {full_name} (2020 edition) rather than legacy DAT."
                    p_clause = f"Designated destination/port for title handoff is {place} (dock receipts required)."
                    diff = "hard"
            else:
                if style == "explicit_code":
                    po_txt = f"Order Confirmation {po_num} [{amt} {ccy}]: Incoterms 2020 — {code} {place}."
                    p_clause = f"Named location: {place}"
                    diff = "easy"
                elif style == "prose_spelled":
                    po_txt = f"Procurement memo {po_num} ({amt} {ccy}, {distract}): agreed commercial term is {full_name} under the 2020 ICC Incoterms."
                    p_clause = f"Carrier handover scheduled at {place} upon customs release."
                    diff = "medium"
                else:
                    po_txt = f"Contract {po_num} worth {amt} {ccy}: parties elect {full_name} (Incoterms 2020), superseding prior quote."
                    p_clause = f"Specified terminal/site for delivery obligation: {place}, per logistics schedule."
                    diff = "hard"
            inp = {"po_text": po_txt, "place_clause": p_clause}
            expected = {"rule": code, "place": place, "version": "Incoterms 2020"}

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
