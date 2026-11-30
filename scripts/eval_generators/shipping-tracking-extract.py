#!/usr/bin/env python3
"""Seeded deterministic eval generator for shipping-tracking-extract.

Generates 12 dev cases (seed 1001) and 12 strictly disjoint heldout cases (seed 9001)
across 3 difficulty tiers (4 realistic messy, 4 harsher-than-realistic adversarial,
4 seeded randomized compositional stress).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SKILL_EVALS_DIR = ROOT / "skills" / "shipping-tracking-extract" / "evals"


@dataclass(frozen=True)
class Entity:
    merchant: str
    domain: str
    customer: str
    order_id: str
    item: str
    sku: str
    city: str
    addon: str


DEV_POOL: tuple[Entity, ...] = (
    Entity("Northbay Hardware", "northbayhardware.example", "Alex Rivera", "NB-4018", "Brass Cabinet Pulls", "HW-902", "Portland, OR", "Mounting Screws Pack"),
    Entity("Copperline Coffee Roasters", "copperlinecoffee.example", "Priya Nair", "CL-7723", "Single Origin Espresso", "CF-214", "Seattle, WA", "Paper Filter Sleeve"),
    Entity("Granite Peak Outfitters", "granitepeak.example", "Marcus Holloway", "GP-3190", "Merino Trail Socks", "GP-508", "Denver, CO", "Boot Lace Pair"),
    Entity("Bluebell Ceramics Studio", "bluebellceramics.example", "Hannah Brooks", "BC-6402", "Stoneware Mug Pair", "BC-119", "Munich, DE", "Cork Coaster Duo"),
    Entity("Ironwood Toolworks", "ironwoodtools.example", "Elena Rostova", "IW-2805", "Chisel Roll 4-Piece", "IW-774", "Chicago, IL", "Honing Oil Bottle"),
    Entity("Zürich Precision Goods", "zurichprecision.example", "Lukas Weber", "ZP-9184", "Digital Caliper 150mm", "ZP-331", "Zurich, CH", "Spare Battery Cell"),
    Entity("Kōhī Tea & Matcha", "kohitea.example", "Kenji Sato", "KT-5517", "Bamboo Whisk Set", "KT-612", "San Jose, CA", "Matcha Scoop"),
    Entity("Sunburst Lighting Co.", "sunburstlighting.example", "Devon Morales", "0004819", "Warm Brass Desk Lamp", "SL-845", "Austin, TX", "LED Filament Bulb"),
    Entity("Harborline Marine Supply", "harborlinemarine.example", "Tessa Gallagher", "HM-1940", "Dock Cleat Stainless", "HM-209", "Boston, MA", "Marine Sealant Tube"),
    Entity("Fernwood Home & Bath", "fernwoodhome.example", "Samuel Okafor", "FH-4729", "Waffle Cotton Towel", "FH-683", "Atlanta, GA", "Linen Laundry Bag"),
    Entity("Quarry Stone & Tile", "quarrystone.example", "Claire Beaumont", "QS-6051", "Travertine Coaster Set", "QS-410", "Montreal, QC", "Stone Sealer Spray"),
    Entity("SignalBox Electronics", "signalbox.example", "Victor Chen", "SB-7392", "Shielded Patch Cable", "SB-955", "Raleigh, NC", "Velcro Tie Roll"),
)

HELDOUT_POOL: tuple[Entity, ...] = (
    Entity("Alderwood Kitchen Co.", "alderwoodkitchen.example", "Maya Lin", "AK-1184", "Walnut Cutting Board", "AK-301", "Minneapolis, MN", "Board Conditioning Wax"),
    Entity("Beacon Ridge Optics", "beaconridge.example", "Jonas Lindqvist", "BR-2295", "Lens Cleaning Kit", "BR-412", "Boulder, CO", "Microfiber Pouch"),
    Entity("Cinderblock Workshop", "cinderblockshop.example", "Fatima Al-Mansoor", "CW-3306", "Canvas Tool Apron", "CW-523", "Detroit, MI", "Pencil Holster"),
    Entity("Driftwood Surf & Gear", "driftwoodgear.example", "Caleb Mercer", "DS-4417", "Neoprene Leash 8ft", "DS-634", "Dublin, IE", "Surf Wax Bar"),
    Entity("Keystone Garden Supply", "keystonegarden.example", "Derrick Vance", "KG-7740", "Forged Bypass Pruners", "KG-745", "Columbus, OH", "Blade Sharpening Stone"),
    Entity("März & Söhne Timber", "marztimber.example", "Sabine Hofmann", "MS-5528", "Beechwood Planer", "MS-856", "Berlin, DE", "Replacement Blade"),
    Entity("Café Lumière Roastery", "cafelumiere.example", "Lucie Bernard", "LR-6639", "Ceramic Pour-Over Dripper", "LR-967", "Burlington, VT", "Glass Carafe Lid"),
    Entity("Meadowbrook Apothecary", "meadowbrookapoth.example", "Sonia Kapoor", "0007392", "Cedarwood Hand Balm", "MA-178", "Nashville, TN", "Lip Salve Tin"),
    Entity("Oakcrest Leathercraft", "oakcrestleather.example", "Gavin Fletcher", "OL-9962", "Saddle Stitched Belt", "OL-289", "Madison, WI", "Brass Buckle Polish"),
    Entity("Pebble Beach Stationery", "pebblestationery.example", "Rachel Kim", "PB-1473", "Fountain Pen Ink Bottle", "PB-390", "Sacramento, CA", "Blotting Paper Pad"),
    Entity("Riverbend Tackle & Bait", "riverbendtackle.example", "Travis Boone", "RT-2584", "Braided Fishing Line", "RT-401", "Boise, ID", "Swivel Pack"),
    Entity("Timberline Pet Provisions", "timberlinepet.example", "Miriam Alvarez", "TP-3695", "Rope Fetch Toy", "TP-512", "Phoenix, AZ", "Treat Travel Tin"),
)

UPS_CHARS = "0123456789ABCDEFGHJKLMNPRSTUVWXYZ"


def _gen_ups(rng: random.Random, tag_digit: str) -> str:
    body = "".join(rng.choice(UPS_CHARS) for _ in range(14))
    return f"1Z{tag_digit}{rng.choice('ABCDEFGHJKLMNPRSTUVWXYZ')}{body}"


def _gen_fedex_12(rng: random.Random, lead: str) -> str:
    return lead + "".join(str(rng.randint(0, 9)) for _ in range(11))


def _gen_fedex_15(rng: random.Random, lead: str) -> str:
    return lead + "".join(str(rng.randint(0, 9)) for _ in range(14))


def _gen_usps_22(rng: random.Random, prefix: str) -> str:
    return prefix + "".join(str(rng.randint(0, 9)) for _ in range(18))


def _gen_usps_intl(rng: random.Random, prefix: str) -> str:
    return prefix + "".join(str(rng.randint(0, 9)) for _ in range(9)) + "US"


def _gen_dhl_10(rng: random.Random, lead: str) -> str:
    return lead + "".join(str(rng.randint(0, 9)) for _ in range(9))


def _gen_dhl_jjd(rng: random.Random, mid: str) -> str:
    return "JJD" + mid + "".join(str(rng.randint(0, 9)) for _ in range(16))


def _chunk_spaces(code: str, sizes: tuple[int, ...]) -> str:
    parts: list[str] = []
    pos = 0
    for sz in sizes:
        if pos >= len(code):
            break
        parts.append(code[pos : pos + sz])
        pos += sz
    if pos < len(code):
        parts.append(code[pos:])
    return " ".join(parts)


def _chunk_hyphens(code: str, sizes: tuple[int, ...]) -> str:
    return "-".join(_chunk_spaces(code, sizes).split(" "))


def _make_case(
    case_id: str,
    text: str,
    merchant: str,
    order_id: str,
    carrier: str,
    tracking_number: str,
    eta_date: str | None,
) -> dict[str, Any]:
    return {
        "id": case_id,
        "input": text,
        "expected": {
            "merchant": merchant,
            "order_id": order_id,
            "carrier": carrier,
            "tracking_number": tracking_number,
            "eta_date": eta_date,
        },
    }


def generate_cases(split: str) -> list[dict[str, Any]]:
    if split not in {"dev", "heldout"}:
        raise ValueError(f"Unsupported split: {split!r}")

    is_dev = split == "dev"
    rng = random.Random(1001 if is_dev else 9001)
    pool = DEV_POOL if is_dev else HELDOUT_POOL
    yr = 2026 if is_dev else 2027
    leap_yr = 2024 if is_dev else 2028
    tag_digit = "8" if is_dev else "6"
    lead_fx12 = "7" if is_dev else "5"
    lead_fx15 = "6" if is_dev else "4"
    usps_pfx = "9400" if is_dev else "9205"
    usps_decoy_pfx = "9205" if is_dev else "9405"
    usps_intl_pfx = "EA" if is_dev else "EC"
    dhl_lead = "3" if is_dev else "5"
    dhl_decoy_lead = "2" if is_dev else "4"
    jjd_mid = "04" if is_dev else "07"

    cases: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Tier 1: 4 Realistic messy cases
    # ------------------------------------------------------------------
    e0 = pool[0]
    trk0 = _gen_ups(rng, tag_digit)
    eta0 = date(yr, 3, 14 if is_dev else 18)
    ord0_date = date(yr, 3, 11 if is_dev else 15)
    body0 = (
        f'From: "{e0.merchant}" <shipping@{e0.domain}>\n'
        f"To: {e0.customer} <buyer@inbox.example>\n"
        f"Subject: Your {e0.merchant} order #{e0.order_id} has shipped!\n\n"
        f"Hi {e0.customer},\n"
        f"Great news - we packed your {e0.item} (SKU: {e0.sku}) in {e0.city}.\n"
        f"Order Placed: {ord0_date.strftime('%m/%d/%Y')}   |   Order #{e0.order_id}\n"
        f"Carrier: United Parcel Service (UPS Ground)\n"
        f"Tracking #: {_chunk_spaces(trk0, (2, 3, 3, 2, 4, 4))}\n"
        f"Estimated Delivery: {eta0.strftime('%m/%d/%Y')}\n"
        f"Questions? Reply to support@{e0.domain}."
    )
    cases.append(_make_case(f"{split}-messy-01", body0, e0.merchant, e0.order_id, "UPS", trk0, eta0.isoformat()))

    e1 = pool[1]
    trk1 = _gen_fedex_12(rng, lead_fx12)
    eta1 = date(yr, 4, 17 if is_dev else 22)
    ord1_date = date(yr, 4, 13 if is_dev else 18)
    inv1 = f"INV-{rng.randint(8000, 9999)}"
    acct1 = f"ACCT-{rng.randint(200, 799)}"
    body1 = (
        f"=== Shipment Update from **{e1.merchant}** ===\n"
        f"Customer: {e1.customer} ({acct1})   |   Invoice #: {inv1}\n"
        f"Order Number:   #{e1.order_id}\n"
        f"Order Date: {ord1_date.strftime('%B %d, %Y')}\n"
        f"Items: 1 x {e1.item} ({e1.sku})\n"
        f"Shipped via:   Federal Express Home Delivery\n"
        f"Tracking #:  {_chunk_hyphens(trk1, (4, 4, 4))}\n"
        f"Expected Arrival: {eta1.strftime('%A, %b %d, %Y')}\n"
    )
    cases.append(_make_case(f"{split}-messy-02", body1, e1.merchant, e1.order_id, "FedEx", trk1, eta1.isoformat()))

    e2 = pool[2]
    trk2 = _gen_usps_22(rng, usps_pfx)
    eta2 = date(yr, 5, 22 if is_dev else 26)
    ship2 = date(yr, 5, 19 if is_dev else 21)
    body2 = (
        f"{e2.merchant.upper()} DISPATCH NOTICE\n"
        f"Confirmation for Order #{e2.order_id} - {e2.customer}\n"
        f"Package Contents: {e2.item} + {e2.addon}\n"
        f"Shipper: US Postal Service - Priority Mail\n"
        f"Tracking Number: {_chunk_spaces(trk2, (4, 4, 4, 4, 4, 2))}\n"
        f"Track online: https://track.{e2.domain}/status\n"
        f"Shipped On: {ship2.isoformat()}   |   Estimated Arrival: {eta2.isoformat()}\n"
        f"Thank you for shopping with {e2.merchant}!"
    )
    cases.append(_make_case(f"{split}-messy-03", body2, e2.merchant, e2.order_id, "USPS", trk2, eta2.isoformat()))

    e3 = pool[3]
    trk3 = _gen_dhl_10(rng, dhl_lead)
    eta3 = date(yr, 6, 19 if is_dev else 24)
    ship3 = date(yr, 6, 16 if is_dev else 20)
    body3 = (
        f"From: {e3.merchant} <dispatch@{e3.domain}>\n"
        f"Recipient: {e3.customer} ({e3.city})\n"
        f"Order ID: {e3.order_id.lower()}\n"
        f"Courier: DHL Express Worldwide\n"
        f"Waybill #: {_chunk_hyphens(trk3, (3, 3, 4))}\n"
        f"Total Paid: €84.50 (incl. VAT)\n"
        f"Dispatched: {ship3.strftime('%d.%m.%Y')} | ETA: {eta3.strftime('%d.%m.%Y')}\n"
    )
    cases.append(_make_case(f"{split}-messy-04", body3, e3.merchant, e3.order_id, "DHL", trk3, eta3.isoformat()))

    # ------------------------------------------------------------------
    # Tier 2: 4 Harsher-than-realistic adversarial cases
    # ------------------------------------------------------------------
    e4 = pool[4]
    decoy_trk4 = _gen_usps_22(rng, usps_decoy_pfx)
    trk4 = _gen_fedex_15(rng, lead_fx15)
    decoy_eta4 = date(yr, 7, 14 if is_dev else 15)
    eta4 = date(yr, 7, 18 if is_dev else 21)
    body4 = (
        f"Merchant: {e4.merchant} <fulfillment@{e4.domain}>\n"
        f"Initial dispatch log: Order #{e4.order_id} | Carrier: USPS | Tracking: {decoy_trk4} | Original ETA: {decoy_eta4.isoformat()}\n"
        f"Customer: {e4.customer} | Item: {e4.item}\n\n"
        f"UPDATE / CORRECTION: Please disregard the voided USPS label above - it was cancelled before pickup.\n"
        f"Order #{e4.order_id} actually ships via FedEx with replacement tracking {_chunk_hyphens(trk4, (4, 4, 4, 3))}, "
        f"and the updated ETA is {eta4.strftime('%B %d, %Y')}."
    )
    cases.append(_make_case(f"{split}-adv-01", body4, e4.merchant, e4.order_id, "FedEx", trk4, eta4.isoformat()))

    e5 = pool[5]  # Unicode merchant
    decoy_dhl5 = _gen_dhl_10(rng, dhl_decoy_lead)
    trk5 = _gen_dhl_jjd(rng, jjd_mid)
    eta5 = date(leap_yr, 2, 29)  # Leap day!
    decoy_ret5 = f"RET-{rng.randint(1100, 4999)}"
    body5 = (
        f"[Note: prior return #{decoy_ret5} via DHL {decoy_dhl5} closed 12/01/{leap_yr}]\n"
        f'Merchant: "{e5.merchant}" | Contact: service@{e5.domain}\n'
        f"Buyer: {e5.customer} ({e5.city})\n"
        f"Order #{e5.order_id} - {e5.item}\n"
        f"Carrier: DHL eCommerce\n"
        f"Tracking: {_chunk_spaces(trk5, (3, 4, 4, 4, 4, 2))}\n"
        f"Estimated Delivery: {eta5.strftime('%d/%m/%Y')}\n"
    )
    cases.append(_make_case(f"{split}-adv-02", body5, e5.merchant, e5.order_id, "DHL", trk5, eta5.isoformat()))

    e6 = pool[6]  # Unicode merchant + TBD ETA + zero/negative credit distractors
    trk6 = _gen_usps_intl(rng, usps_intl_pfx)
    ord6_date = date(yr, 9, 10 if is_dev else 12)
    body6 = (
        f"From: {e6.merchant} <orders@{e6.domain}>\n"
        f"Order Date: {ord6_date.isoformat()} | Order #{e6.order_id} | Customer: {e6.customer}\n"
        f"Invoice: INV-{rng.randint(1000, 3999)} | Promo Credit: -$12.50 | Shipping: $0.00 | Tax: $0.00\n"
        f"Warehouse Ref: WH-00 | Item: {e6.item}\n"
        f"Carrier: United States Postal Service\n"
        f"Tracking #: {trk6}\n"
        f"Estimated Delivery: Pending carrier scan (TBD)\n"
    )
    cases.append(_make_case(f"{split}-adv-03", body6, e6.merchant, e6.order_id, "USPS", trk6, None))

    e7 = pool[7]  # Zero-padded order ID override + quoted merchant + decoy tracking
    decoy_oid7 = f"TMP-{rng.randint(100, 999)}"
    decoy_ups7 = _gen_ups(rng, "1" if is_dev else "2")
    trk7 = _gen_ups(rng, "4" if is_dev else "5")
    decoy_eta7 = date(yr, 10, 20 if is_dev else 19)
    eta7 = date(yr, 10, 24 if is_dev else 27)
    body7 = (
        f"Re: Order confirmation from '{e7.merchant}' ({e7.domain})\n"
        f"Customer: {e7.customer} | Item: {e7.item}\n"
        f"Earlier draft listed wrong order #{decoy_oid7}, voided tracking {decoy_ups7}, and old ETA {decoy_eta7.isoformat()}.\n"
        f"Correction: actually change Order ID to #{e7.order_id} and use active UPS tracking {_chunk_spaces(trk7, (2, 3, 3, 2, 4, 4))}.\n"
        f"Delivery window confirmed for {eta7.strftime('%d %b %Y')}."
    )
    cases.append(_make_case(f"{split}-adv-04", body7, e7.merchant, e7.order_id, "UPS", trk7, eta7.isoformat()))

    # ------------------------------------------------------------------
    # Tier 3: 4 Seeded randomized compositional stress cases
    # ------------------------------------------------------------------
    carriers_tier3 = ["UPS", "FedEx", "USPS", "DHL"]
    rng.shuffle(carriers_tier3)

    carrier_aliases: dict[str, tuple[str, ...]] = {
        "UPS": ("UPS", "UPS Ground", "United Parcel Service", "UPS 2nd Day Air"),
        "FedEx": ("FedEx", "FedEx Ground", "Federal Express", "FedEx 2Day"),
        "USPS": ("USPS", "USPS Priority Mail", "US Postal Service", "USPS Ground Advantage"),
        "DHL": ("DHL", "DHL Express", "DHL Parcel", "DHL eCommerce"),
    }

    eta_days = [
        date(yr, 11, 14 if is_dev else 15),
        date(yr, 11, 23 if is_dev else 25),
        date(yr, 12, 16 if is_dev else 18),
        None,
    ]
    rng.shuffle(eta_days)

    wrappers = ["slack", "crm", "mail_log", "fwd"]
    rng.shuffle(wrappers)

    for idx in range(4):
        ent = pool[8 + idx]
        car = carriers_tier3[idx]
        if car == "UPS":
            raw_trk = _gen_ups(rng, "7" if is_dev else "9")
            disp_trk = rng.choice([raw_trk, _chunk_spaces(raw_trk, (2, 3, 3, 2, 4, 4)), _chunk_hyphens(raw_trk, (2, 3, 3, 10)).lower()])
        elif car == "FedEx":
            raw_trk = _gen_fedex_12(rng, "8" if is_dev else "6") if idx % 2 == 0 else _gen_fedex_15(rng, "5" if is_dev else "3")
            disp_trk = _chunk_spaces(raw_trk, (4, 4, 4, 3)) if rng.random() < 0.5 else _chunk_hyphens(raw_trk, (4, 4, 4, 3))
        elif car == "USPS":
            raw_trk = _gen_usps_22(rng, "9405" if is_dev else "9300")
            disp_trk = _chunk_spaces(raw_trk, (4, 4, 4, 4, 4, 2))
        else:
            raw_trk = _gen_dhl_10(rng, "6" if is_dev else "7") if idx % 2 == 0 else _gen_dhl_jjd(rng, "11" if is_dev else "22")
            disp_trk = _chunk_hyphens(raw_trk, (3, 4, 4, 4, 6)) if raw_trk.startswith("JJD") else _chunk_spaces(raw_trk, (3, 3, 4))

        eta_obj = eta_days[idx]
        if eta_obj is None:
            eta_disp = rng.choice(["N/A - awaiting pickup", "TBD", "Pending scan"])
            eta_iso = None
        else:
            eta_iso = eta_obj.isoformat()
            eta_disp = rng.choice([
                eta_obj.isoformat(),
                eta_obj.strftime("%m/%d/%Y"),
                eta_obj.strftime("%d.%m.%Y"),
                eta_obj.strftime("%b %d, %Y"),
                eta_obj.strftime("%d %b %Y"),
            ])

        merch_disp = rng.choice([ent.merchant, f'"{ent.merchant}"', f"**{ent.merchant}**"])
        oid_disp = rng.choice([f"#{ent.order_id}", ent.order_id, ent.order_id.lower()])
        car_disp = rng.choice(carrier_aliases[car])
        sep = rng.choice([": ", " -> ", " :: "])

        field_lines = [
            f"{rng.choice(['Merchant', 'Seller', 'Store'])}{sep}{merch_disp}",
            f"{rng.choice(['Order ID', 'Order No.', 'Order #'])}{sep}{oid_disp}",
            f"{rng.choice(['Carrier', 'Courier', 'Shipped via'])}{sep}{car_disp}",
            f"{rng.choice(['Tracking #', 'Tracking Number', 'Waybill'])}{sep}{disp_trk}",
            f"{rng.choice(['ETA', 'Estimated Arrival', 'Expected Delivery'])}{sep}{eta_disp}",
        ]
        rng.shuffle(field_lines)

        placed_iso = date(yr, 11, 2 if is_dev else 3).isoformat()
        q1 = rng.randint(1, 3)
        p1 = rng.choice((14.0, 18.5, 22.0, 29.5))
        p2 = rng.choice((6.5, 8.5, 11.0))
        promo = rng.choice((0.0, 4.0, 5.0))
        tot = q1 * p1 + p2 - promo
        noise_lines = [
            f"Items: {q1}x {ent.item} (${q1 * p1:.2f}) | 1x {ent.addon} (${p2:.2f}) | Promo: -${promo:.2f} | Total: ${tot:.2f}",
            f"Billing Ref: INV-{rng.randint(5000, 7999)} | Customer: {ent.customer} ({ent.city}) | Created: {placed_iso}T14:22:00Z",
        ]
        rng.shuffle(noise_lines)

        joined_fields = rng.choice(["\n", " | \n", "\n"]).join(field_lines)
        wrap = wrappers[idx]
        if wrap == "slack":
            text = (
                f"[Slack #ops-fulfillment] @bot-dispatch posted ({ent.domain}):\n"
                f"{noise_lines[0]}\n{joined_fields}\n{noise_lines[1]}"
            )
        elif wrap == "crm":
            text = (
                f"CRM Ticket #TKT-{rng.randint(4100, 8900)} | Queue: Shipping-Alerts\n"
                f"--- BEGIN PARSED RECORD ---\n{joined_fields}\n--- END PARSED RECORD ---\n"
                f"{noise_lines[0]}\n{noise_lines[1]}"
            )
        elif wrap == "mail_log":
            text = (
                f"[mail-ingest] domain={ent.domain} status=dispatched\n"
                f"{field_lines[0]}\n{noise_lines[0]}\n" + "\n".join(field_lines[1:]) + f"\n{noise_lines[1]}"
            )
        else:
            text = (
                f"Fwd: Shipping Notice ({ent.domain})\n"
                f"Hey {ent.customer}, forwarding your dispatch summary:\n"
                f"{joined_fields}\n\nSummary:\n{noise_lines[0]}\n{noise_lines[1]}"
            )

        cases.append(_make_case(f"{split}-stress-{idx + 1:02d}", text, ent.merchant, ent.order_id, car, raw_trk, eta_iso))

    return cases


def write_splits() -> None:
    SKILL_EVALS_DIR.mkdir(parents=True, exist_ok=True)
    for split in ("dev", "heldout"):
        rows = generate_cases(split)
        out_path = SKILL_EVALS_DIR / f"{split}.jsonl"
        payload = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"
        out_path.write_text(payload, encoding="utf-8")
        print(f"Wrote {len(rows)} {split} cases -> {out_path}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="Write dev.jsonl and heldout.jsonl")
    args = ap.parse_args()
    if args.write:
        write_splits()
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
