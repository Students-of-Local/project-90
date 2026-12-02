import argparse
import hashlib
import json
import datetime

SAMPLE_NOS = [1219]

CUE = {
    "freight": ["freight", "ocean freight", "air freight"],
    "insurance": ["insurance", "cargo insurance"],
    "other": ["handling", "documentation", "other charge"],
}
PAYCUE = {
    "prepaid": ["prepaid", "paid by shipper"],
    "collect": ["collect", "payable at destination"],
    "third_party": ["third party", "billed to third party"],
}

NAMES = [
    "Northwind Logistics", "Cobalt Freight Co", "Meridian Shipping",
    "Halcyon Cargo", "Pinnacle Transport", "Vantage Forwarding",
    "Ironclad Haulage", "Beacon Freightways",
]
PLACES = [
    "Rotterdam", "Busan", "Halifax", "Valparaiso",
    "Durban", "Auckland", "Gdansk", "Cartagena",
]
VESSELS = ["MV Cormorant", "MV Tidewater", "MV Blue Heron", "MV Sable"]
PREFIX = ["SHP", "WBL", "REF", "AWB", "BKG"]

# (template_index, [(charge_type, payment_method), ...])
PLAN = [
    (0, [("freight", "prepaid"), ("insurance", "collect")]),
    (1, [("other", "third_party")]),
    (2, [("freight", "collect")]),
    (3, [("insurance", "prepaid"), ("other", "third_party")]),
    (4, [("freight", "third_party"), ("other", "prepaid")]),
    (5, [("insurance", "collect")]),
    (0, [("freight", "prepaid"), ("insurance", "third_party"), ("other", "collect")]),
    (1, [("other", "collect"), ("freight", "prepaid")]),
    (2, [("insurance", "third_party"), ("freight", "collect")]),
    (3, [("other", "prepaid")]),
]


def H(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def money(a):
    return f"${a:,}"


def t0(c):
    lines = "\n".join(
        f"  {ch['cue_type'].capitalize()} \u2014 {money(ch['amount'])}, {ch['cue_pay']}."
        for ch in c['charges']
    )
    return (
        f"STATEMENT OF CHARGES \u2014 {c['name']}\n"
        f"Shipment reference: {c['ref']}\n"
        f"Arrived {c['place']} on {c['date']} aboard {c['vessel']}.\n"
        f"Charges assessed against this shipment:\n{lines}\n"
        f"Total due: {money(c['total'])}\n"
        f"Please pay or arrange for payment of the above to {c['name']}, {c['place']}."
    )


def t1(c):
    body = "\n".join(
        f"    Invoice line {k + 1}: {ch['cue_type']} {money(ch['amount'])} ({ch['cue_pay']})"
        for k, ch in enumerate(c['charges'])
    )
    return (
        f"PACKET OF VENDOR INVOICES \u2014 cover work order {c['ref']}\n"
        f"Prepared by {c['name']} for the {c['place']} desk.\n"
        f"{body}\n"
        f"Accounts payable to disburse {money(c['total'])} across the enclosed invoices."
    )


def t2(c):
    rows = "\n".join(
        f"  [{ch['cue_pay']}] {ch['cue_type']} = {money(ch['amount'])}"
        for ch in c['charges']
    )
    return (
        f"ARRIVAL AND DISBURSEMENT LOG\n"
        f"Vessel {c['vessel']} | Port {c['place']} | Ref {c['ref']}\n"
        f"{rows}\n"
        f"Logged by {c['name']}; charges to be paid before cargo release."
    )


def t3(c):
    rows = "\n".join(
        f"  {k + 1}. {ch['cue_type'].capitalize()} {money(ch['amount'])} \u2014 {ch['cue_pay']}"
        for k, ch in enumerate(c['charges'])
    )
    return (
        f"PAYMENT AUTHORIZATION REGISTER\n"
        f"Batch ref {c['ref']} opened {c['date']}\n"
        f"Approved for payment by {c['name']}:\n{rows}\n"
        f"Authorized total {money(c['total'])}."
    )


def t4(c):
    rows = "\n".join(
        f"    {ch['cue_type'].title()} ... {money(ch['amount'])} ... {ch['cue_pay']}"
        for ch in c['charges']
    )
    return (
        f"COMMERCIAL INVOICE {c['ref']}\n"
        f"Shipper {c['name']} | Destination {c['place']}\n"
        f"Charge schedule appended:\n{rows}\n"
        f"Balance to arrange for payment: {money(c['total'])}."
    )


def t5(c):
    rows = "\n".join(
        f"  {ch['cue_type']} | {money(ch['amount'])} | {ch['cue_pay']}"
        for ch in c['charges']
    )
    return (
        f"PURCHASING REGISTER \u2014 SCHEDULE {c['ref']}\n"
        f"Cost centre {c['place']}, keeper {c['name']}\n"
        f"{rows}\n"
        f"Schedule total to pay: {money(c['total'])}."
    )


TEMPLATES = [t0, t1, t2, t3, t4, t5]


def build_row(seed, i, n):
    b = H(seed, i)
    tmpl_idx, charge_plan = PLAN[i % len(PLAN)]

    ref_num = 2000 + i * 137 + (b[0] % 100)
    ref = f"{PREFIX[b[1] % len(PREFIX)]}-{ref_num}"
    name = NAMES[b[2] % len(NAMES)]
    place = PLACES[b[3] % len(PLACES)]
    vessel = VESSELS[b[4] % len(VESSELS)]
    date = datetime.date(
        2000 + (b[5] % 24), 1 + (b[6] % 12), 1 + (b[7] % 28)
    ).isoformat()

    charges = []
    facts_charges = []
    total = 0
    for k, (ctype, pay) in enumerate(charge_plan):
        amt = 50 + (b[8 + 3 * k] % 95000)
        ct = CUE[ctype][b[9 + 3 * k] % len(CUE[ctype])]
        cp = PAYCUE[pay][b[10 + 3 * k] % len(PAYCUE[pay])]
        charges.append({"cue_type": ct, "amount": amt, "cue_pay": cp})
        facts_charges.append(
            {"charge_type": ctype, "amount": amt, "payment_method": pay}
        )
        total += amt

    ctx = {
        "ref": ref, "name": name, "place": place,
        "vessel": vessel, "date": date,
        "charges": charges, "total": total,
    }
    text = TEMPLATES[tmpl_idx](ctx)

    return {
        "id": f"v-t1219-{i:02d}",
        "sample_no": 1219,
        "input": text,
        "facts": {"shipment_ref": ref, "charges": facts_charges},
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", required=True)
    p.add_argument("--per-task", type=int, default=10)
    a = p.parse_args()

    out = []
    for sn in SAMPLE_NOS:
        for i in range(a.per_task):
            out.append(build_row(a.seed, i, a.per_task))

    for row in out:
        print(json.dumps(row))


if __name__ == "__main__":
    main()
