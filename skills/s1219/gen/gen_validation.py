#!/usr/bin/env python3
"""Blind validation cases for paying or arranging freight, insurance, and other charges."""

import argparse
import hashlib
import json
import sys


PAYEES = [
    "Cedar Quay Carriers",
    "Pellam Dock Services",
    "Red Lantern Terminal",
    "Marlow Gate Logistics",
    "Ashford Bonded Warehouse",
    "Kestrel Marine Brokers",
    "Sable River Forwarding",
    "Orion Pier Agency",
    "Harrow Lane Stevedores",
    "Bramble Customs Desk",
]
PREFIXES = ["SHP", "HBL", "FWB", "AWB", "BKG", "CNS", "MBL", "FIL", "REF", "LOT"]
MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
]
CLERKS = [
    "Elena Voss",
    "Mark Pell",
    "Nina Cho",
    "Oscar Brent",
    "Paul Ike",
    "Ruth Dale",
    "Sam York",
    "Thea Quinn",
    "Uma Pell",
    "Wes Aron",
]
PORTS = [
    "Graymole Reach",
    "Eastmole",
    "Cantwell Spur",
    "Millford Cut",
    "Stonewharf",
    "Lowden Basin",
    "Bayport Lane",
    "Redcliff Gate",
    "Humber Stair",
    "Quarry Reach",
]
VESSELS = [
    "Northern Lark",
    "Quiet Heron",
    "Maple Current",
    "Silver Causeway",
    "Bold Lantern",
    "Even Keel",
    "Slow Cart",
    "Bright Mole",
    "Calm Reach",
    "Paper Route",
]
CARGOES = [
    "boxed pumps",
    "used lathes",
    "ceramic tile",
    "paper rolls",
    "copper fittings",
    "wool bales",
    "glass jars",
    "maple flooring",
    "spare motors",
    "tea chests",
]
SLIP_A = [
    "amber",
    "birch",
    "coral",
    "delta",
    "ember",
    "flint",
    "grove",
    "hazel",
    "ivory",
    "jasper",
]
SLIP_B = [
    "heron",
    "maple",
    "inlet",
    "orbit",
    "petal",
    "quartz",
    "raven",
    "spruce",
    "thistle",
    "willow",
]

# Row index fixes the document, the verbs, and the charge mix.
# A charge is (type, cue, tax spec, prepaid mode, wordy percent).
PLANS = [
    (
        "wire",
        "wire transfer",
        [
            ("freight", "freight charge", "0", "partial", False),
            ("insurance", "cargo insurance", "5", "zero", True),
        ],
    ),
    (
        "ach",
        "ACH",
        [
            ("insurance", "insurance fee", "8.5", "zero", True),
        ],
    ),
    (
        "check",
        "cheque",
        [
            ("other", "demurrage", "0", "zero", True),
        ],
    ),
    (
        "wire",
        "by wire",
        [
            ("freight", "linehaul", "0", "partial", False),
        ],
    ),
    (
        "check",
        "check",
        [
            ("other", "handling fee", "6", "full", False),
            ("insurance", "insurance premium", "0", "zero", True),
        ],
    ),
    (
        "ach",
        "electronic debit",
        [
            ("other", "documentation fee", "4.5", "partial", True),
            ("freight", "air freight", "0", "partial", False),
        ],
    ),
    (
        "wire",
        "wire transfer",
        [
            ("freight", "ocean freight", "8.25", "partial", False),
            ("other", "other charge", "0", "zero", True),
            ("insurance", "insurance fee", "5", "partial", True),
        ],
    ),
    (
        "ach",
        "ACH",
        [
            ("freight", "freight charge", "7.5", "zero", True),
            ("insurance", "insurance premium", "0", "full", True),
            ("other", "handling fee", "10", "partial", False),
        ],
    ),
    (
        "check",
        "cheque",
        [
            ("other", "other charge", "6", "over", False),
            ("insurance", "cargo insurance", "0", "zero", False),
        ],
    ),
    (
        "wire",
        "by wire",
        [
            ("freight", "air freight", "5", "partial", False),
            ("other", "documentation fee", "0", "credit", False),
            ("insurance", "insurance premium", "8.5", "zero", True),
        ],
    ),
]


def dig(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def num(seed, n, lo, hi):
    span = hi - lo + 1
    return lo + int.from_bytes(dig(seed, n)[:4], "big") % span


def cents_to_number(cents):
    neg = cents < 0
    whole, frac = divmod(abs(int(cents)), 100)
    if frac == 0:
        val = whole
    elif frac % 10 == 0:
        val = json.loads(f"{whole}.{frac // 10}")
    else:
        val = json.loads(f"{whole}.{frac:02d}")
    if neg:
        return -val
    return val


def money_text(cents):
    neg = cents < 0
    whole, frac = divmod(abs(int(cents)), 100)
    body = f"{whole:,}.{frac:02d}"
    if neg:
        return "-" + body + " dollars"
    return "$" + body


def tax_number(spec):
    if "." in spec:
        return json.loads(spec)
    return int(spec)


def tax_text(spec, wordy):
    if wordy:
        return spec + " percent"
    return spec + "%"


def slip_for(i):
    extra = ""
    if i >= 10:
        extra = " " + SLIP_A[(i // 10) % len(SLIP_A)]
    return SLIP_A[i % 10] + " " + SLIP_B[i % 10] + extra


def ref_for(seed, i):
    serial = 30000 + i * 17 + num(seed, f"{i}-ref", 0, 9)
    return PREFIXES[i % 10] + "-" + str(serial)


def banned_cents(day):
    banned = set()
    for quarter in (0, 25, 50, 75):
        banned.add(2026 * 100 + quarter)
        banned.add(day * 100 + quarter)
    return banned


def take_cents(seed, tag, lo, hi, quarters, used, banned):
    for bump in range(48):
        dollars = num(seed, f"{tag}-d-{bump}", lo, hi)
        if quarters:
            extra = num(seed, f"{tag}-q-{bump}", 0, 3) * 25
        else:
            extra = 0
        cents = dollars * 100 + extra
        if cents not in used and cents not in banned and cents != 0:
            used.add(cents)
            return cents
    cents = lo * 100
    while cents in used or cents in banned or cents == 0:
        cents += 100
    used.add(cents)
    return cents


def line_amounts(seed, i, j, mode, used, banned):
    tag = f"{i}-c{j}"
    if mode == "credit":
        base_c = -take_cents(seed, tag, 25, 90, False, used, banned)
        return base_c, 0
    base_c = take_cents(seed, tag, 80, 12000, True, used, banned)
    if mode == "zero":
        return base_c, 0
    if mode == "full":
        return base_c, base_c
    if mode == "over":
        room_lo = (base_c // 100) + 2
        pre_c = take_cents(seed, tag + "o", room_lo, room_lo + 40, False, used, banned)
        return base_c, pre_c
    room = base_c // 100
    pre_c = take_cents(seed, tag + "p", 1, max(1, room - 1), False, used, banned)
    if pre_c >= base_c:
        used.discard(pre_c)
        pre_c = 100
        steps = 0
        while pre_c in used or pre_c >= base_c:
            pre_c += 100
            steps += 1
            if steps > room + 5:
                pre_c = 100
                break
        used.add(pre_c)
    return base_c, pre_c


def block_text(style, lines):
    if style == 0:
        rows = ["Description    Billed figure    Levy    Already remitted"]
        for ln in lines:
            rows.append(
                ln["cue"]
                + "    "
                + ln["base"]
                + "    "
                + ln["pct"]
                + "    "
                + ln["pre"]
            )
        return "\n".join(rows)
    if style == 4:
        rows = ["Prior disbursement    Row name    Tax on the row    Register dollars"]
        for ln in lines:
            rows.append(
                ln["pre"]
                + "    "
                + ln["cue"]
                + "    "
                + ln["pct"]
                + "    "
                + ln["base"]
            )
        return "\n".join(rows)
    parts = []
    for n, ln in enumerate(lines, 1):
        cue = ln["cue"]
        base = ln["base"]
        pct = ln["pct"]
        pre = ln["pre"]
        if style == 1:
            parts.append(
                "Binder line "
                + str(n)
                + ". Credit already posted "
                + pre
                + ". Tax stated "
                + pct
                + ". Principal shown "
                + base
                + ". The binder calls it "
                + cue
                + "."
            )
        elif style == 2:
            parts.append(
                "Invoice line "
                + str(n)
                + " is "
                + cue
                + ". Levy rate "
                + pct
                + ". On account "
                + pre
                + ". Invoice figure "
                + base
                + "."
            )
        elif style == 3:
            parts.append(
                "Letter line "
                + str(n)
                + ". Carrier figure "
                + base
                + ". The line is named "
                + cue
                + ". Shipper advance "
                + pre
                + ". Tax on the line "
                + pct
                + "."
            )
        elif style == 5:
            parts.append(
                "Posted line "
                + str(n)
                + ". Tax factor "
                + pct
                + ". Line title "
                + cue
                + ". Collected earlier "
                + pre
                + ". Posted dollars "
                + base
                + "."
            )
        elif style == 6:
            parts.append(
                "Settlement line "
                + str(n)
                + " carries "
                + cue
                + ". Deposit held "
                + pre
                + ". Settlement figure "
                + base
                + ". Tax column "
                + pct
                + "."
            )
        elif style == 7:
            parts.append(
                "Hold line "
                + str(n)
                + ". Funds in hand "
                + pre
                + ". Hold figure "
                + base
                + ". The hold titles it "
                + cue
                + ". Tax noted "
                + pct
                + "."
            )
        elif style == 8:
            parts.append(
                "Window line "
                + str(n)
                + ". Tax on the slip "
                + pct
                + ". Previously tendered "
                + pre
                + ". The slip lists "
                + cue
                + ". Slip amount "
                + base
                + "."
            )
        else:
            parts.append(
                "Order line "
                + str(n)
                + ". Advance held "
                + pre
                + ". Order figure "
                + base
                + ". Tax called "
                + pct
                + ". The invoice quotes "
                + cue
                + "."
            )
    return "\n".join(parts)


def shell_for(style):
    shells = []
    shells.append(
        "\n".join(
            [
                "ACCOUNTS PAYABLE VOUCHER",
                "Lakeshore disbursement desk",
                "Slip {slip}",
                "Prepared {when} by {clerk}",
                "",
                "Treasury is to pay the freight and the insurance on the open carrier bill.",
                "This paper is a payment instruction from the file room, not a rate quote.",
                "Cargo on the file is {cargo}.",
                "The booked vessel is {vessel}, calling {port}.",
                "Put the paid copy on the house file and a duplicate on the audit shelf.",
                "The fees and charges sit on the carrier lines below.",
                "",
                "Vendor to receive funds: {payee}",
                "Shipment reference: {ref}",
                "",
                "Carrier bill lines",
                "{block}",
                "",
                "Release the settlement as a {mc}.",
                "The bank advice should quote the shipment reference.",
                "Two clerks initial the voucher before it leaves the desk.",
                "Apply only the lines written above.",
            ]
        )
    )
    shells.append(
        "\n".join(
            [
                "TREASURY QUEUE NOTE",
                "Night binder desk",
                "Queue tag {slip}",
                "Written {when}",
                "",
                "Debit rail for this note: {mc}.",
                "Please arrange for payment of the insurance on the open binder line.",
                "Do not release funds on this date.",
                "The goods are {cargo}, moving on {vessel} via {port}.",
                "{clerk} reviewed the binder and left a single open line.",
                "If the binder is amended before morning, hold the arrangement.",
                "The fees and charges sit on the binder line below.",
                "",
                "{block}",
                "",
                "Vendor named on the binder: {payee}",
                "House file: {ref}",
                "",
                "The morning clerk matches the posted debit back to the house file.",
                "This note is the arrangement and does not add a further line.",
            ]
        )
    )
    shells.append(
        "\n".join(
            [
                "TERMINAL CASHIER COPY",
                "North stair office",
                "Gate tag {slip}",
                "Invoice day {when}",
                "",
                "Settle this copy by {mc}.",
                "The gate cashier will not take a card.",
                "We need to pay the other terminal charge on this invoice so the yard will release the boxes.",
                "Cargo on the dock is {cargo}.",
                "The connecting vessel is {vessel}.",
                "The gate is {port}.",
                "{clerk} matched the free-time sheet to the house file.",
                "The fees and charges sit on the invoice line below.",
                "",
                "Invoice party: {payee}",
                "Shipment reference on the gate pass: {ref}",
                "",
                "{block}",
                "",
                "Write the shipment reference on the stub and leave the packet with the gate cashier before the afternoon cutoff.",
                "A missing stamp means the yard holds the boxes.",
            ]
        )
    )
    shells.append(
        "\n".join(
            [
                "ARRANGEMENT LETTER",
                "Value desk",
                "Letter tag {slip}",
                "Date {when}",
                "",
                "We arrange for payment of the freight to the vendor named in this letter.",
                "Release funds on the value date and not before.",
                "The movement is {cargo} aboard {vessel}, loading at {port}.",
                "{clerk} set the value date as the second business morning after this letter.",
                "The fees and charges sit on the letter line below.",
                "",
                "Payable party: {payee}",
                "Waybill file: {ref}",
                "",
                "{block}",
                "",
                "Funds move {mc}.",
                "If the sailing rolls, treasury holds the arrangement and asks the file clerk for a new value date.",
                "The letter covers only the line written above.",
            ]
        )
    )
    shells.append(
        "\n".join(
            [
                "DISBURSEMENT REGISTER",
                "Afternoon book",
                "Book tag {slip}",
                "Entry {when}",
                "",
                "Action for the duty manager: pay the insurance and the other register rows now.",
                "Draw a {mc}.",
                "Do not fold these rows into the morning batch.",
                "Goods are noted as {cargo}.",
                "Carriage is talked through {vessel} at {port}.",
                "Entered by {clerk}.",
                "The fees and charges sit on the register rows below.",
                "",
                "{block}",
                "",
                "Order of the {mc}: {payee}",
                "Bill of lading file: {ref}",
                "",
                "Two signatures go on the {mc}.",
                "The register copy stays in the afternoon book, and the paid stub is pinned to the house file.",
            ]
        )
    )
    shells.append(
        "\n".join(
            [
                "FILE CONTROL MEMO",
                "Payments desk",
                "Memo tag {slip}",
                "Sent {when}",
                "",
                "Kindly arrange for payment of the freight and the other posted lines.",
                "Pull the debit on Thursday morning.",
                "The account holder already approved the release.",
                "Cargo is {cargo}.",
                "The flight truck connects with {vessel} through {port}.",
                "Memo writer: {clerk}.",
                "The fees and charges sit on the posted lines below.",
                "",
                "Posted vendor: {payee}",
                "Master file: {ref}",
                "",
                "{block}",
                "",
                "Use {mc} for this arrangement.",
                "Confirm the debit with the vendor accounts desk before cutoff.",
                "If a line is disputed, hold every line until the file is clean.",
                "No second vendor is named.",
            ]
        )
    )
    shells.append(
        "\n".join(
            [
                "CARRIER SETTLEMENT PACKET",
                "Outbound clerk {clerk}",
                "Packet tag {slip}",
                "Packet date {when}",
                "",
                "The outbound desk must pay the freight, the insurance, and the other settlement lines in this packet.",
                "The packet covers one house file and one vendor.",
                "Goods in the packet are {cargo}.",
                "Carriage is on {vessel}, and the discharge port is {port}.",
                "The fees and charges sit on the settlement lines below.",
                "",
                "Settlement channel for this packet: {mc}.",
                "",
                "Settlement party: {payee}",
                "House bill: {ref}",
                "",
                "{block}",
                "",
                "Staple the bank advice to this packet after release.",
                "Quote the house bill on the advice.",
                "The outbound desk keeps the packet until the advice comes back.",
                "Do not add a line that is not written here.",
            ]
        )
    )
    shells.append(
        "\n".join(
            [
                "PAYMENT CALENDAR HOLD",
                "Arrangements clerk {clerk}",
                "Hold tag {slip}",
                "Hold opened {when}",
                "",
                "Arrange for payment of the freight, the insurance, and the other lines on this hold.",
                "The hold keeps the debit off today's batch and places it on the Friday cycle.",
                "Booking {cargo} with {vessel} at {port}.",
                "Do not ask the vendor for a new invoice.",
                "The fees and charges sit on the hold lines below.",
                "",
                "Vendor on the hold: {payee}",
                "Job number: {ref}",
                "",
                "{block}",
                "",
                "The Friday cycle runs on {mc}.",
                "Leave the hold in the calendar until the debit posts, then mark the house file.",
                "If Friday is a holiday, roll the arrangement one business day.",
            ]
        )
    )
    shells.append(
        "\n".join(
            [
                "CASHIER WINDOW SLIP",
                "Walk-up window",
                "Window tag {slip}",
                "Window day {when}",
                "",
                "The window is to pay the insurance and the other lines today and will do so by {mc}.",
                "A teller stamp goes on this slip.",
                "Goods are {cargo}.",
                "Related movement is {vessel}.",
                "Location is {port}.",
                "The slip was prepared by {clerk}.",
                "The fees and charges sit on the window lines below.",
                "",
                "Name to print on the {mc}: {payee}",
                "",
                "{block}",
                "",
                "Job file on the slip: {ref}",
                "",
                "Hand the {mc} to the vendor messenger and keep the pink copy.",
                "The window closes with the afternoon watch.",
                "A missing stamp means the slip is unpaid.",
            ]
        )
    )
    shells.append(
        "\n".join(
            [
                "STANDING ORDER",
                "Banking desk",
                "Order tag {slip}",
                "Order date {when}",
                "",
                "Arrange for payment of the freight, the insurance, and the other lines under this standing order.",
                "The order stays in force until the banking desk marks it complete.",
                "The file covers {cargo} on {vessel}, via {port}.",
                "{clerk} compared the vendor invoice with the house file.",
                "One invoice line is a credit against the file.",
                "The banking desk must not add a cost of its own.",
                "The fees and charges sit on the order lines below.",
                "",
                "Vendor named in the order: {payee}",
                "Shipment reference: {ref}",
                "",
                "Execute the order {mc} on the morning after this date.",
                "",
                "{block}",
                "",
                "When the bank confirms, pin the confirmation to the house file.",
                "The order covers only the lines written here.",
            ]
        )
    )
    return shells[style]


def fill(template, mapping):
    out = template
    for key, val in mapping.items():
        if key == "block":
            continue
        out = out.replace("{" + key + "}", val)
    return out.replace("{block}", mapping["block"])


def build_row(seed, i):
    style = i % 10
    method, method_cue, specs = PLANS[style]
    day = 3 + (i % 20)
    when = str(day) + " " + MONTHS[i % 10] + " 2026"
    banned = banned_cents(day)
    used = set()
    fact_charges = []
    line_bits = []
    for j, (typ, cue, tax_spec, mode, wordy) in enumerate(specs):
        base_c, pre_c = line_amounts(seed, i, j, mode, used, banned)
        fact_charges.append(
            {
                "charge_type": typ,
                "base_amount": cents_to_number(base_c),
                "tax_rate_percent": tax_number(tax_spec),
                "prepaid_amount": cents_to_number(pre_c),
            }
        )
        line_bits.append(
            {
                "cue": cue,
                "base": money_text(base_c),
                "pct": tax_text(tax_spec, wordy),
                "pre": money_text(pre_c),
            }
        )
    payee = PAYEES[i % len(PAYEES)]
    if i >= len(PAYEES):
        payee = payee + " " + SLIP_A[(i // len(PAYEES)) % len(SLIP_A)].title()
    ref = ref_for(seed, i)
    text = fill(
        shell_for(style),
        {
            "slip": slip_for(i),
            "when": when,
            "clerk": CLERKS[i % len(CLERKS)],
            "cargo": CARGOES[(i + 3) % len(CARGOES)],
            "vessel": VESSELS[(i + 4) % len(VESSELS)],
            "port": PORTS[(i + 6) % len(PORTS)],
            "payee": payee,
            "ref": ref,
            "mc": method_cue,
            "block": block_text(style, line_bits),
        },
    )
    body = "1219-" + f"{i:02d}"
    if len(body) > 40:
        body = dig(seed, f"{i}-id").hex()[:32]
    return {
        "id": "v-" + body,
        "sample_no": 1219,
        "input": text,
        "facts": {
            "shipment_ref": ref,
            "payee": payee,
            "charges": fact_charges,
            "payment_method": method,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        sys.exit(2)
    for i in range(args.per_task):
        sys.stdout.write(json.dumps(build_row(args.seed, i)) + "\n")


if __name__ == "__main__":
    main()
