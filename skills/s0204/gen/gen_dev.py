import argparse
import datetime
import hashlib
import json

CUES = {
    "residential": ["residential", "single-family"],
    "commercial": ["commercial", "business"],
    "industrial": ["industrial", "manufacturing"],
}
CLASSES = ["residential", "commercial", "industrial"]

NAMES = [
    "R. Lindqvist", "Alder Ridge LLC", "Copperfield Partners", "M. Okafor",
    "Northgate Works", "T. Verhoeven", "Harlan Fabrication Co", "S. Castellanos",
    "Briarwood Holdings", "J. Novak", "Tanaka Family Trust", "Pinecrest Mills Inc",
    "D. Brennan", "Silverlake Foods Ltd", "A. Patel", "Quarry Hill Group",
]
STREETS = ["Maple Ave", "Ridge Rd", "Kiln Street", "Harbor Way", "Old Mill Lane",
           "Cedar Court", "Foundry Blvd", "Lakeview Dr", "Orchard Pl", "Station Rd"]
MUNIS = ["Brookhaven", "Lake Tamarack", "Ridgemont", "Cedar Falls Township",
         "Stonebridge", "Marlow County", "Fernhill", "Port Alder"]

CLS_LBL = ["Customer class", "Rate class", "Account type", "Service class"]
GAL_LBL = ["Metered water use", "Meter usage", "Consumption", "Water used this period"]
BASE_LBL = ["Monthly base sewer charge", "Base charge", "Fixed monthly sewer charge", "Base sewer rate"]
USAGE_LBL = ["Sewer usage rate", "Volume rate", "Usage charge rate", "Variable rate"]
CAP_LBL = ["Capacity fee", "Connection capacity fee", "System capacity charge", "Capacity fee rate"]
ERU_LBL = ["ERUs assigned", "ERU count", "Assigned ERUs", "ERU assignment"]
ACCT_LBL = ["Acct", "Account", "Account no."]


def H(seed, n, k):
    d = hashlib.sha256(f"{seed}-{n}-{k}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def build(seed, n):
    g = lambda k: H(seed, n, k)
    cls = CLASSES[(n + seed) % 3]
    layout = (n // 3 + n + seed) % 3
    var = g(50) % 2
    comma = g(2) % 2 == 0

    if cls == "residential":
        if g(10) % 5 == 0:
            gal = 400 + g(11) % 600
        else:
            gal = 2000 + g(11) % 22000
        base_c = 1500 + g(12) % 2300
        use_c = 400 + g(13) % 500
        cap = 2000 + 25 * (g(14) % 121)
        eru = 1 if g(15) % 5 else 2
    elif cls == "commercial":
        gal = 8000 + g(11) % 342000
        base_c = 4000 + g(12) % 10000
        use_c = 500 + g(13) % 550
        cap = 2500 + 25 * (g(14) % 161)
        eru = 2 + g(15) % 13
    else:
        gal = 150000 + g(11) % 5350000
        base_c = 15000 + g(12) % 45000
        use_c = 600 + g(13) % 800
        cap = 3000 + 25 * (g(14) % 201)
        eru = 8 + g(15) % 53
    base_c = (base_c // 5) * 5
    base = round(base_c / 100, 2)
    usage = round(use_c / 100, 2)
    capf = float(cap) + (0.5 if g(16) % 4 == 0 else 0.0)

    facts = {
        "customer_class": cls,
        "meter_gallons": gal,
        "base_charge_rate": base,
        "usage_rate_per_1000": usage,
        "capacity_fee_per_eru": capf,
        "eru_count": eru,
    }

    def I(v):
        return f"{v:,}" if comma else str(v)

    def M(x):
        return "$" + (f"{x:,.2f}" if comma else f"{x:.2f}")

    lab = lambda lst, k: lst[g(k) % len(lst)]
    cue = CUES[cls][g(40) % 2]
    name = NAMES[g(41) % len(NAMES)]
    addr = f"{100 + g(42) % 8800} {STREETS[g(43) % len(STREETS)]}"
    muni = MUNIS[g(44) % len(MUNIS)]
    acct = f"SW-{10000 + (g(45) % 80000)}"
    acct_lbl = lab(ACCT_LBL, 46)
    unit = "gal" if g(30) % 2 == 0 else "gallons"
    per1k = "1,000" if comma else "1000"

    d1 = datetime.date(2024, 1, 1) + datetime.timedelta(days=g(4) % 330)
    d2 = d1 + datetime.timedelta(days=30)
    if g(5) % 2 == 0:
        d1s, d2s = d1.isoformat(), d2.isoformat()
    else:
        d1s, d2s = d1.strftime("%b %d, %Y"), d2.strftime("%b %d, %Y")
    due = (d2 + datetime.timedelta(days=21))
    dues = due.isoformat() if g(5) % 2 == 0 else due.strftime("%b %d, %Y")
    prev = 10000 + g(6) % 900000
    curr = prev + gal

    cls_l = lab(CLS_LBL, 20)
    gal_l = lab(GAL_LBL, 21)
    base_l = lab(BASE_LBL, 22)
    use_l = lab(USAGE_LBL, 23)
    cap_l = lab(CAP_LBL, 24)
    eru_l = lab(ERU_LBL, 25)

    if layout == 0:
        rows = [
            (cls_l, cue, "per account master"),
            (gal_l, f"{I(gal)} {unit}", f"read {d1s} to {d2s}"),
            (eru_l, str(eru), "connection file"),
            (base_l, M(base), "per month"),
            (use_l, M(usage), f"per {per1k} {unit}"),
            (cap_l, M(capf), "per ERU, one-time"),
            ("Prev / curr register", f"{I(prev)} / {I(curr)}", "meter 1"),
            ("Status", "active", f"bill due {dues}"),
        ]
        order = sorted(range(len(rows)), key=lambda i: g(100 + i))
        lines = [f"{muni} Utilities - Sewer Account Record"]
        if var:
            lines.append(f"{acct_lbl}: {acct} | Holder: {name} | Service address: {addr}")
        else:
            lines.append(f"Holder: {name} | {acct_lbl}: {acct}")
            lines.append(f"Service address: {addr}")
        lines.append("Field | Value | Note")
        for i in order:
            lines.append(" | ".join(rows[i]))
        lines.append("Rate schedule excerpt: items above marked per month / per ERU are from the current ordinance.")
        text = "\n".join(lines)
    elif layout == 1:
        if var:
            text = (
                f"{name} holds the {cue} sewer account ({acct}) at {addr}. "
                f"For the billing period {d1s} to {d2s}, the water meter advanced from {I(prev)} to {I(curr)}, "
                f"which the district logged as {I(gal)} {unit} of metered use. "
                f"The current rate schedule sets a base sewer charge of {M(base)} per month and a usage rate of "
                f"{M(usage)} per {per1k} gallons. The connection carries {eru} ERUs, and the capacity fee is "
                f"{M(capf)} per ERU. Payment is due {dues}. Please assemble the billing inputs for {muni}."
            )
        else:
            text = (
                f"Work order note, {d2s}: Re {addr}, {acct_lbl.lower()} {acct}. Customer type on file: {cue}. "
                f"Water meter showed {I(gal)} {unit} used over the period ({I(prev)} -> {I(curr)}). "
                f"Rate sheet: base sewer fee {M(base)}/mo; usage {M(usage)} per {per1k} {unit}; "
                f"ERU capacity fee {M(capf)}. ERUs on the connection: {eru}. Owner of record: {name}. "
                f"Prepare the data for the {muni} sewer bill."
            )
    else:
        d1txt = (
            f"=== Document 1: Customer account ===\n"
            f"{acct_lbl} {acct}, {name}, {addr}.\n"
            f"{cls_l}: {cue}. {eru_l}: {eru}. Status active, bill due {dues}."
        )
        d2txt = (
            f"=== Document 2: Meter read slip ===\n"
            f"Read dates {d1s} to {d2s}. Previous reading {I(prev)}, current reading {I(curr)}. "
            f"{gal_l}: {I(gal)} {unit}."
        )
        d3txt = (
            f"=== Document 3: Rate schedule excerpt, {muni} Ord. 2023-{10 + g(47) % 80} ===\n"
            f"{base_l}: {M(base)} per month. {use_l}: {M(usage)} per {per1k} gallons. "
            f"{cap_l}: {M(capf)} per ERU."
        )
        docs = [d1txt, d2txt, d3txt] if var else [d2txt, d1txt, d3txt]
        text = "\n\n".join(docs)

    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t204-{n:02d}",
            "sample_no": 204,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
