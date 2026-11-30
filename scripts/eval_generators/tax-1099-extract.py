#!/usr/bin/env python3
"""Deterministic seeded eval generator for tax-1099-extract Project 90 skill.

Generates 12 dev cases (seed 1001) and 12 strictly disjoint heldout cases (seed 9001)
across 3 mandatory difficulty tiers (4 cases each per split):
  - Tier 1: Realistic messy forms / bank portals / OCR dumps
  - Tier 2: Harsher-than-realistic adversarial overrides, distractors, Unicode & boundary zeros
  - Tier 3: Seeded randomized compositional stress cases with shuffled order & noise wrappers
"""
from __future__ import annotations

import argparse
import json
import random
from decimal import Decimal
from pathlib import Path
from typing import Any

DEV_SEED = 1001
HELDOUT_SEED = 9001

DEV_POOL: dict[str, Any] = {
    "payers": [
        "Ironwood Freight Systems LLC",
        "Silverpine Community Bank",
        "Beaconcrest Media Group Inc.",
        "Cascadia Treasury Trust",
        "Redstone Mechanical Corp.",
        "Lindenwood Savings Bank",
        "Mapleleaf Architectural Studio LLC",
        "Brücken Regional Bancorp",
        "Kestrel Data Analytics Inc.",
        "Bluewater Municipal Credit Union",
        "Sunnyside Solar Engineering Co.",
        "Café Lumière Hospitality LLC",
    ],
    "recipients": [
        "Jordan Vance",
        "Maya Lin",
        "Carlos Mendez",
        "Hannah Brooks",
        "Devon Park",
        "Nadia Kowalski",
        "Trevor Hayes",
        "Elena Rostova",
        "Marcus Bennett",
        "Sonia Verma",
        "Caleb Foster",
        "Tessa Lindqvist",
    ],
    "eins": [
        "31-4092811",
        "32-8812041",
        "33-5190442",
        "34-7721905",
        "35-6104829",
        "36-2291847",
        "37-9045123",
        "38-1174920",
        "39-6632018",
        "41-5509182",
        "42-8391044",
        "43-2710593",
    ],
    "cities": [
        "Portland, OR 97204",
        "Columbus, OH 43215",
        "Austin, TX 78701",
        "Raleigh, NC 27601",
        "Denver, CO 80202",
        "Madison, WI 53703",
    ],
    "domains": [
        "ironwoodfreight.example",
        "silverpinebank.example",
        "beaconcrest.example",
        "cascadiatrust.example",
    ],
    "years": [2024, 2025, 2026],
    "cent_offset": 11,
}

HELDOUT_POOL: dict[str, Any] = {
    "payers": [
        "Oakridge Precision Tooling LLC",
        "Clearstream Federal Credit Union",
        "Horizon Peak Advisory Group Inc.",
        "Windmill Harbor Savings Assn",
        "Granitewall Civil Contractors Corp.",
        "Bayside Reserve Bancshares",
        "Copperfield Industrial Design LLC",
        "Sørlandet Merchant Bank",
        "Falconbridge Cloud Services Inc.",
        "Meadowlark Mutual Trust",
        "Timberline Geophysics Co.",
        "Crédit Maritime Nord S.A.",
    ],
    "recipients": [
        "Owen Gallagher",
        "Keiko Takahashi",
        "Rafael Ortega",
        "Claire Whitaker",
        "Nolan Mercer",
        "Amina Diallo",
        "Gavin Holloway",
        "Ingrid Solberg",
        "Darius Cho",
        "Lauren Delgado",
        "Victor Kowalczyk",
        "Hana Novak",
    ],
    "eins": [
        "51-8204193",
        "52-3910744",
        "53-6482910",
        "54-1957283",
        "55-7029146",
        "56-4830219",
        "57-9162048",
        "58-2478195",
        "59-5319082",
        "61-7840291",
        "62-1648309",
        "64-9053177",
    ],
    "cities": [
        "Seattle, WA 98101",
        "Boise, ID 83702",
        "Charlotte, NC 28202",
        "Minneapolis, MN 55401",
        "Phoenix, AZ 85004",
        "Burlington, VT 05401",
    ],
    "domains": [
        "oakridgetooling.example",
        "clearstreamcu.example",
        "horizonpeak.example",
        "windmillharbor.example",
    ],
    "years": [2023, 2025, 2026],
    "cent_offset": 37,
}


def _cents_to_float(cents: int) -> float:
    return float(Decimal(cents) / Decimal("100"))


def _fmt_money(cents: int, style: str = "dollar_comma") -> str:
    whole = cents // 100
    frac = cents % 100
    if style == "dollar_comma":
        return f"${whole:,}.{frac:02d}"
    if style == "usd_suffix":
        return f"${whole:,}.{frac:02d} USD"
    if style == "plain_dollar":
        return f"${whole}.{frac:02d}"
    if style == "no_dollar_comma":
        return f"{whole:,}.{frac:02d}"
    if style == "whole_dollar" and frac == 0:
        return f"${whole:,}"
    return f"${whole:,}.{frac:02d}"


def _build_expected(
    form_type: str,
    tax_year: int,
    payer_name: str,
    cents_map: dict[int, int],
) -> dict[str, Any]:
    boxes = [
        {"box": bnum, "amount": _cents_to_float(cents_map[bnum])}
        for bnum in (1, 2, 3, 4, 5, 8)
        if cents_map.get(bnum, 0) > 0
    ]
    gross_cents = cents_map.get(1, 0) + cents_map.get(3, 0) + cents_map.get(8, 0)
    box_sum_cents = sum(cents_map.get(bnum, 0) for bnum in (1, 2, 3, 4, 5, 8))
    return {
        "form_type": form_type,
        "tax_year": tax_year,
        "payer_name": payer_name,
        "boxes": boxes,
        "federal_withholding": _cents_to_float(cents_map.get(4, 0)),
        "gross_income": _cents_to_float(gross_cents),
        "box_sum": _cents_to_float(box_sum_cents),
    }


def _rand_cents(rng: random.Random, min_dollars: int, max_dollars: int, offset: int) -> int:
    dollars = rng.randint(min_dollars, max_dollars)
    cents = (rng.randint(0, 99) + offset) % 100
    if cents == 0:
        cents = (offset % 89) + 1
    return dollars * 100 + cents


def _generate_split(split: str, pool: dict[str, Any], seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    payers: list[str] = pool["payers"]
    recipients: list[str] = pool["recipients"]
    eins: list[str] = pool["eins"]
    cities: list[str] = pool["cities"]
    domains: list[str] = pool["domains"]
    years: list[int] = pool["years"]
    off: int = pool["cent_offset"]

    cases: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Tier 1: 4 realistic messy cases (OCR / portal / remittance / broker)
    # ------------------------------------------------------------------

    # 0: 1099-NEC OCR box dump
    y0 = years[0]
    c0 = {1: _rand_cents(rng, 2200, 6800, off), 4: _rand_cents(rng, 220, 950, off), 5: _rand_cents(rng, 80, 290, off)}
    in0 = (
        f"[  ] VOID   [  ] CORRECTED\n"
        f"PAYER'S name, street address, city, state, ZIP code, and telephone no.\n"
        f"  {payers[0]}\n"
        f"  410 Commerce Pkwy, {cities[0]}\n"
        f"PAYER'S TIN: {eins[0]}     RECIPIENT'S TIN: ***-**-4{seed % 1000:03d}\n"
        f"RECIPIENT'S name: {recipients[0]}    Form 1099-NEC (OMB No. 1545-0116)   For calendar year {y0}\n"
        f"1 Nonemployee compensation ......... {_fmt_money(c0[1])}\n"
        f"2 Payer made direct sales totaling $5,000 or more of consumer products to recipient for resale: [ ] No\n"
        f"4 Federal income tax withheld ...... {_fmt_money(c0[4])}\n"
        f"5 State tax withheld ............... {_fmt_money(c0[5])}   | 6 State/Payer's state no.: ST-90211\n"
        f"Copy B For Recipient - Keep for your tax records."
    )
    cases.append({"id": f"{split}-t1-nec-ocr", "input": in0, "expected": _build_expected("1099-NEC", y0, payers[0], c0)})

    # 1: 1099-INT bank email / portal copy-paste
    y1 = years[1]
    c1 = {
        1: _rand_cents(rng, 900, 2800, off),
        3: _rand_cents(rng, 150, 620, off),
        4: _rand_cents(rng, 110, 410, off),
        8: _rand_cents(rng, 90, 380, off),
    }
    in1 = (
        f"From: tax-notices@{domains[1]}\n"
        f"Subject: Your {y1} Form 1099-INT Tax Statement is Ready\n\n"
        f"Hello {recipients[1]},\n"
        f"Your annual {y1} Form 1099-INT from {payers[1]} (TIN {eins[1]}) is summarized below for Account ending 8842:\n"
        f"  - Box 1 Interest income: {_fmt_money(c1[1])}\n"
        f"  - Box 3 Interest on U.S. Savings Bonds and Treasury obligations: {_fmt_money(c1[3])}\n"
        f"  - Box 4 Federal income tax withheld: {_fmt_money(c1[4])}\n"
        f"  - Box 8 Tax-exempt interest: {_fmt_money(c1[8])}\n"
        f"Note: Account routing ID 071000288 is for banking reference only."
    )
    cases.append({"id": f"{split}-t1-int-portal", "input": in1, "expected": _build_expected("1099-INT", y1, payers[1], c1)})

    # 2: 1099-NEC remittance summary with $0.00 Box 4
    y2 = years[2]
    c2 = {1: _rand_cents(rng, 3100, 8900, off), 4: 0, 5: _rand_cents(rng, 120, 420, off)}
    in2 = (
        f"CONTRACTOR TAX SUMMARY - COPY B FOR RECIPIENT\n"
        f"Form: 1099-NEC   |   Tax Year: {y2}\n"
        f"Payer Name:   {payers[2]}   (EIN: {eins[2]})\n"
        f"Payee: {recipients[2]}   ({cities[2]})\n"
        f"  Box 1  Nonemployee compensation : {_fmt_money(c2[1], 'usd_suffix')}\n"
        f"  Box 4  Federal income tax withheld : $0.00\n"
        f"  Box 5  State tax withheld : {_fmt_money(c2[5], 'usd_suffix')}\n"
        f"  Box 2  Direct sales $5,000 or more : Unchecked"
    )
    cases.append({"id": f"{split}-t1-nec-remit", "input": in2, "expected": _build_expected("1099-NEC", y2, payers[2], c2)})

    # 3: 1099-INT brokerage/CD statement with Box 2 penalty and Box 5 expenses
    y3 = years[1]
    c3 = {
        1: _rand_cents(rng, 1400, 4400, off),
        2: _rand_cents(rng, 25, 115, off),
        4: _rand_cents(rng, 180, 520, off),
        5: _rand_cents(rng, 15, 75, off),
    }
    in3 = (
        f"{payers[3]}  |  OMB No. 1545-0112  |  {y3} Form 1099-INT\n"
        f"Office: {cities[3]}  |  PAYER'S TIN {eins[3]}\n"
        f"RECIPIENT: {recipients[3]}  |  CUSIP Ref: 912828YV6\n"
        f"Box 1  INTEREST INCOME: {_fmt_money(c3[1])}\n"
        f"Box 2  EARLY WITHDRAWAL PENALTY: {_fmt_money(c3[2])}\n"
        f"Box 4  FEDERAL INCOME TAX WITHHELD: {_fmt_money(c3[4])}\n"
        f"Box 5  INVESTMENT EXPENSES: {_fmt_money(c3[5])}\n"
        f"Box 8  Tax-exempt interest: $0.00"
    )
    cases.append({"id": f"{split}-t1-int-broker", "input": in3, "expected": _build_expected("1099-INT", y3, payers[3], c3)})

    # ------------------------------------------------------------------
    # Tier 2: 4 harsher-than-realistic adversarial cases
    # ------------------------------------------------------------------

    # 4: 1099-NEC mid-message override + stale draft + prior-year decoy
    y4 = years[1]
    prior_y4 = y4 - 1
    old4_1 = _rand_cents(rng, 2100, 3500, off)
    new4_1 = old4_1 + 47525
    old4_4 = _rand_cents(rng, 180, 310, off)
    new4_4 = old4_4 + 8550
    prior_amt4 = _rand_cents(rng, 1500, 1950, off)
    c4 = {1: new4_1, 4: new4_4}
    in4 = (
        f"Email thread | Subject: Corrected {y4} 1099-NEC from {payers[4]}\n"
        f"Recipient: {recipients[4]} (Account Ref 2094)\n"
        f"Payer: {payers[4]} (EIN {eins[4]}, {cities[4]})\n"
        f"Note from prior filing: {prior_y4} comparison income was {_fmt_money(prior_amt4)}.\n"
        f"Initial {y4} draft listed Box 1 Nonemployee compensation: {_fmt_money(old4_1)} and Box 4 Federal income tax withheld: {_fmt_money(old4_4)}.\n"
        f"Correction: actually change Box 1 from {_fmt_money(old4_1)} to {_fmt_money(new4_1)} and update Box 4 federal withholding from {_fmt_money(old4_4)} to {_fmt_money(new4_4)}.\n"
        f"Box 2 Payer made direct sales totaling $5,000 or more: No"
    )
    cases.append({"id": f"{split}-t2-nec-override", "input": in4, "expected": _build_expected("1099-NEC", y4, payers[4], c4)})

    # 5: 1099-NEC zeroed corrected boundary case (all zeros -> boxes: [])
    y5 = years[2]
    c5 = {1: 0, 4: 0, 5: 0}
    in5 = (
        f"CORRECTED TAX NOTICE | Tax Year {y5} Form 1099-NEC\n"
        f"Payer: {payers[5]} (TIN {eins[5]}, {cities[5]})\n"
        f"Recipient: {recipients[5]}\n"
        f"This corrected statement replaces the duplicate filing at zero balance:\n"
        f"  Box 1 Nonemployee compensation: $0.00\n"
        f"  Box 2 Payer made direct sales totaling $5,000 or more: [ ] No\n"
        f"  Box 4 Federal income tax withheld: $0.00\n"
        f"  Box 5 State tax withheld: $0.00"
    )
    cases.append({"id": f"{split}-t2-nec-zero-boundary", "input": in5, "expected": _build_expected("1099-NEC", y5, payers[5], c5)})

    # 6: 1099-INT mid-message override + stale note + multiple boxes
    y6 = years[2]
    prior_y6 = y6 - 2
    old6_1 = _rand_cents(rng, 1100, 2100, off)
    new6_1 = old6_1 + 31240
    old6_4 = _rand_cents(rng, 105, 215, off)
    new6_4 = old6_4 + 4415
    c6 = {
        1: new6_1,
        2: _rand_cents(rng, 20, 65, off),
        3: _rand_cents(rng, 240, 480, off),
        4: new6_4,
        8: _rand_cents(rng, 95, 225, off),
    }
    in6 = (
        f"Ops note for {recipients[6]} | Form 1099-INT | Tax Year: {y6}\n"
        f"Issuer / Payer: {payers[6]} (EIN {eins[6]})\n"
        f"Prior reference: {prior_y6} account audit closed.\n"
        f"Preliminary summary showed Box 1 Interest income: {_fmt_money(old6_1)} and Box 4 Federal income tax withheld: {_fmt_money(old6_4)}.\n"
        f"Updated figures: actually change Box 1 from {_fmt_money(old6_1)} to {_fmt_money(new6_1)} and update Box 4 federal withholding from {_fmt_money(old6_4)} to {_fmt_money(new6_4)}.\n"
        f"Box 2 Early withdrawal penalty: {_fmt_money(c6[2])}\n"
        f"Box 3 Interest on U.S. Savings Bonds and Treasury obligations: {_fmt_money(c6[3])}\n"
        f"Box 8 Tax-exempt interest: {_fmt_money(c6[8])}"
    )
    cases.append({"id": f"{split}-t2-int-override", "input": in6, "expected": _build_expected("1099-INT", y6, payers[6], c6)})

    # 7: 1099-INT Unicode payer + small exact-cent values + zero Box 4 + account ID distractor
    y7 = years[0]
    c7 = {
        1: _rand_cents(rng, 400, 999, off),
        3: _rand_cents(rng, 55, 195, off),
        4: 0,
        5: rng.randint(12, 95),  # sub-dollar exact cents ($0.12..$0.95)!
        8: _rand_cents(rng, 30, 140, off),
    }
    in7 = (
        f"Institution: {payers[7]}  |  Tax ID {eins[7]}  |  Ref #2019-8841\n"
        f"Statement Type: Form 1099-INT  |  Tax Year: {y7}\n"
        f"Account Holder: {recipients[7]}  |  Branch: {cities[1]}\n"
        f"Box 1 Interest income: {_fmt_money(c7[1])}\n"
        f"Box 2 Early withdrawal penalty: $0.00\n"
        f"Box 3 U.S. Savings Bonds and Treasury interest: {_fmt_money(c7[3])}\n"
        f"Box 4 Federal income tax withheld: $0.00\n"
        f"Box 5 Investment expenses: {_fmt_money(c7[5])}\n"
        f"Box 8 Tax-exempt interest: {_fmt_money(c7[8])}"
    )
    cases.append({"id": f"{split}-t2-int-unicode", "input": in7, "expected": _build_expected("1099-INT", y7, payers[7], c7)})

    # ------------------------------------------------------------------
    # Tier 3: 4 seeded randomized compositional stress cases
    # ------------------------------------------------------------------
    delims = [": ", " = ", " -> ", " | ", " -- "]
    fmt_styles = ["dollar_comma", "usd_suffix", "plain_dollar", "no_dollar_comma"]
    nec_box_labels = {
        1: ["Box 1 Nonemployee compensation", "Box 1 (Nonemployee comp.)"],
        4: ["Box 4 Federal income tax withheld", "Box 4 (Fed. income tax withheld)"],
        5: ["Box 5 State tax withheld", "Box 5 (State withholding)"],
    }
    int_box_labels = {
        1: ["Box 1 Interest income", "Box 1 (Taxable interest)"],
        2: ["Box 2 Early withdrawal penalty", "Box 2 (Withdrawal penalty)"],
        3: ["Box 3 Interest on U.S. Savings Bonds and Treasury obligations", "Box 3 (U.S. Treasury interest)"],
        4: ["Box 4 Federal income tax withheld", "Box 4 (Federal withholding)"],
        5: ["Box 5 Investment expenses", "Box 5 (Investment expense)"],
        8: ["Box 8 Tax-exempt interest", "Box 8 (Tax-exempt int.)"],
    }

    for idx in range(4):
        p_idx = 8 + idx
        form_type = "1099-NEC" if idx % 2 == 0 else "1099-INT"
        yr = rng.choice(years)
        payer = payers[p_idx]
        recip = recipients[p_idx]
        ein = eins[p_idx]
        city = rng.choice(cities)
        dom = domains[idx % len(domains)]

        if form_type == "1099-NEC":
            c_map = {1: _rand_cents(rng, 1200, 9500, off)}
            c_map[4] = _rand_cents(rng, 100, 1200, off) if rng.choice([True, False]) else 0
            c_map[5] = _rand_cents(rng, 45, 380, off) if rng.choice([True, False]) else 0
            label_pool = nec_box_labels
            candidate_boxes = [1, 4, 5]
        else:
            c_map = {1: _rand_cents(rng, 500, 5200, off)}
            c_map[2] = _rand_cents(rng, 15, 90, off) if rng.choice([True, False]) else 0
            c_map[3] = _rand_cents(rng, 80, 750, off) if rng.choice([True, False]) else 0
            c_map[4] = _rand_cents(rng, 60, 650, off) if rng.choice([True, False]) else 0
            c_map[5] = _rand_cents(rng, 10, 65, off) if rng.choice([True, False]) else 0
            c_map[8] = _rand_cents(rng, 50, 450, off) if rng.choice([True, False]) else 0
            label_pool = int_box_labels
            candidate_boxes = [1, 2, 3, 4, 5, 8]

        meta_lines = [
            f"Form Type{rng.choice(delims)}{form_type}",
            f"Tax Year{rng.choice(delims)}{yr}",
            f"Payer{rng.choice(delims)}{payer} (EIN {ein})",
            f"Recipient{rng.choice(delims)}{recip} ({city})",
        ]
        if form_type == "1099-NEC":
            meta_lines.append("Box 2 Direct sales $5,000 or more: [ ] No")

        box_lines: list[str] = []
        for bnum in candidate_boxes:
            amt = c_map[bnum]
            if amt == 0 and not rng.choice([True, False]):
                continue
            lbl = rng.choice(label_pool[bnum])
            sep = rng.choice(delims)
            style = rng.choice(fmt_styles)
            box_lines.append(f"{lbl}{sep}{_fmt_money(amt, style)}")

        rng.shuffle(meta_lines)
        rng.shuffle(box_lines)
        all_lines = meta_lines + box_lines
        rng.shuffle(all_lines)

        wrapper_kind = idx % 4
        if wrapper_kind == 0:
            body = (
                f"[Slack #tax-ops | @payroll-bot 09:1{idx} AM]\n"
                + "\n".join(f"  {ln}" for ln in all_lines)
                + f"\n[End transcript | portal.{dom}]"
            )
        elif wrapper_kind == 1:
            body = (
                f"From: records@{dom}\n"
                f"Subject: Forwarded {form_type} Record\n"
                + "\n".join(f"> {ln}" for ln in all_lines)
            )
        elif wrapper_kind == 2:
            body = " || ".join(all_lines) + f" || AcctRef: {seed + idx}"
        else:
            body = (
                f"--- OCR LOG DUMP ({form_type}) ---\n"
                + "\n".join(all_lines)
                + "\n--- END OCR DUMP ---"
            )

        cases.append(
            {
                "id": f"{split}-t3-{form_type.lower().replace('-', '')}-{idx + 1}",
                "input": body,
                "expected": _build_expected(form_type, yr, payer, c_map),
            }
        )

    return cases


def generate_cases(split: str, seed: int | None = None) -> list[dict[str, Any]]:
    if split == "dev":
        return _generate_split("dev", DEV_POOL, DEV_SEED if seed is None else seed)
    if split == "heldout":
        return _generate_split("heldout", HELDOUT_POOL, HELDOUT_SEED if seed is None else seed)
    raise ValueError(f"Unknown split: {split!r}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate deterministic dev and heldout splits for tax-1099-extract.")
    ap.add_argument("--write", action="store_true", help="Write dev.jsonl and heldout.jsonl under skills/tax-1099-extract/evals/.")
    args = ap.parse_args()

    dev_cases = generate_cases("dev")
    heldout_cases = generate_cases("heldout")

    if args.write:
        repo_root = Path(__file__).resolve().parents[2]
        evals_dir = repo_root / "skills" / "tax-1099-extract" / "evals"
        evals_dir.mkdir(parents=True, exist_ok=True)
        (evals_dir / "dev.jsonl").write_text(
            "\n".join(json.dumps(c, ensure_ascii=False) for c in dev_cases) + "\n",
            encoding="utf-8",
        )
        (evals_dir / "heldout.jsonl").write_text(
            "\n".join(json.dumps(c, ensure_ascii=False) for c in heldout_cases) + "\n",
            encoding="utf-8",
        )
        print(f"Wrote {len(dev_cases)} dev cases and {len(heldout_cases)} heldout cases to {evals_dir}")
    else:
        print(f"Dry run: {len(dev_cases)} dev cases, {len(heldout_cases)} heldout cases ready (pass --write to save).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
