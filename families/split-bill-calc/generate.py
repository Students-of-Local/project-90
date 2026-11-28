"""Synthetic generator for split-bill-calc (promoted from f2f04a7b; model-needed messy dinner receipt split)."""
from __future__ import annotations

import random
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import build_instance, make_sendback_expected, normalize_input_key  # noqa: E402

FAMILY_ID = "split-bill-calc"
STANDARD_REF = "Exact integer-cent proportional bill splitting with largest-remainder penny allocation (alphabetical tie-break)"
SOURCE_URL = "https://www.iso.org/iso-4217-currency-codes.html"
SOURCE_VERSION = "Exact cent arithmetic + Hamilton/largest-remainder rounding (promoted from f2f04a7b)"
LICENSE_STR = "MIT (synthetic group receipt generator)"

PUB_DINERS = ["Alex", "Jordan", "Maya", "Sam", "Nora", "Liam"]
SEAL_DINERS = ["Claire", "Devon", "Hana", "Owen", "Priya", "Victor"]
PUB_ITEMS = ["nachos", "burger", "ramen", "salad", "tacos", "pasta", "wings", "soup"]
SEAL_ITEMS = ["dumplings", "steak", "risotto", "flatbread", "curry", "pho", "sliders", "tart"]


def _largest_remainder(exact_shares: dict[str, Fraction], total_cents: int) -> dict[str, int]:
    floors = {k: int(v) for k, v in exact_shares.items()}
    rem = total_cents - sum(floors.values())
    order = sorted(exact_shares.keys(), key=lambda k: (-(exact_shares[k] - floors[k]), k))
    for k in order[:rem]:
        floors[k] += 1
    return dict(sorted(floors.items()))


def compute_split(line_items: list[tuple[list[str], int]], tax_cents: int, tip_cents: int) -> dict[str, Any]:
    pre: dict[str, Fraction] = {}
    subtotal = 0
    for diners, cents in line_items:
        subtotal += cents
        share = Fraction(cents, len(diners))
        for d in diners:
            pre[d] = pre.get(d, Fraction(0)) + share
    grand = subtotal + tax_cents + tip_cents
    exact_final = {d: pre[d] * Fraction(grand, subtotal) for d in pre}
    shares = _largest_remainder(exact_final, grand)
    return {
        "shares": shares,
        "subtotal_cents": subtotal,
        "tax_cents": tax_cents,
        "tip_cents": tip_cents,
        "grand_total_cents": grand,
    }


def _usd(cents: int) -> str:
    return f"${cents // 100}.{cents % 100:02d}"


def generate_split(split: str, count: int, seed: int, exclude_norm_inputs: set[str] | None = None) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    used = set(exclude_norm_inputs or set())
    is_sealed = split == "sealed"
    diners_pool = SEAL_DINERS if is_sealed else PUB_DINERS
    items_pool = SEAL_ITEMS if is_sealed else PUB_ITEMS

    n_inc = max(2, round(count * 0.08))
    rows: list[dict[str, Any]] = []
    idx = 0
    attempts = 0
    while len(rows) < count:
        attempts += 1
        if attempts > count * 40:
            raise RuntimeError(f"{FAMILY_ID}: too many attempts")
        is_inc = len(rows) < n_inc
        d_list = sorted(rng.sample(diners_pool, 3))
        it_names = rng.sample(items_pool, 4)
        c0 = rng.randint(10, 28) * 100 + rng.choice([0, 50])
        c1 = rng.randint(10, 28) * 100 + rng.choice([0, 50])
        c2 = rng.randint(10, 28) * 100 + rng.choice([0, 50])
        c_sh = rng.randint(12, 30) * 100
        line_items = [([d_list[0]], c0), ([d_list[1]], c1), ([d_list[2]], c2), (list(d_list), c_sh)]
        sub = c0 + c1 + c2 + c_sh
        tax = round(sub * rng.choice([0.07, 0.08, 0.085]))
        tip = round(sub * rng.choice([0.18, 0.20]))

        style = rng.choice(["structured", "prose"])
        if style == "structured":
            note = (
                f"ITEM|{d_list[0]}|{c0}\nITEM|{d_list[1]}|{c1}\nITEM|{d_list[2]}|{c2}\n"
                f"SHARED|{','.join(d_list)}|{c_sh}"
            )
            diff = "easy"
        else:
            if not is_sealed:
                note = (
                    f"Dinner note: {d_list[0]} ordered {it_names[0]} ({_usd(c0)}), "
                    f"{d_list[1]} had {it_names[1]} ({_usd(c1)}), {d_list[2]} got {it_names[2]} ({_usd(c2)}), "
                    f"and all three ({', '.join(d_list)}) split the {_usd(c_sh)} {it_names[3]}."
                )
            else:
                note = (
                    f"Group tab summary: {it_names[0]} {_usd(c0)} for {d_list[0]}; "
                    f"{it_names[1]} {_usd(c1)} for {d_list[1]}; {it_names[2]} {_usd(c2)} for {d_list[2]}; "
                    f"shared {it_names[3]} {_usd(c_sh)} across {', '.join(d_list)}."
                )
            diff = "hard"

        if is_inc:
            miss = rng.choice([["tip_cents"], ["tax_cents"], ["receipt_note"]])
            inp: dict[str, Any] = {
                "receipt_note": None if "receipt_note" in miss else note,
                "tax_cents": None if "tax_cents" in miss else tax,
                "tip_cents": None if "tip_cents" in miss else tip,
            }
            exp: Any = make_sendback_expected(miss)
            diff = "hard"
        else:
            inp = {"receipt_note": note, "tax_cents": tax, "tip_cents": tip}
            exp = compute_split(line_items, tax, tip)
        nk = normalize_input_key(inp)
        if nk in used:
            continue
        used.add(nk)
        idx += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID, split=split, idx=idx, inp=inp, expected=exp,
                incomplete=is_inc, difficulty=diff, standard_ref=STANDARD_REF,
                generator_path=Path(__file__), seed=seed, source_url=SOURCE_URL,
                source_version=SOURCE_VERSION, license_str=LICENSE_STR,
            )
        )
    return rows
