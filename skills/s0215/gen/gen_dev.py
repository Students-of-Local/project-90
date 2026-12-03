import argparse
import hashlib
import json

NAMES = ["Harbor Supply Co", "Mill Street Deli", "Cedar Ridge Market", "Lakeview Grocers", "Northgate Wholesale", "Bluebird Cafe", "Riverside Outfitters", "Pine Hollow Bakery", "Summit Provisions", "Oakmont Trading", "Willow Creek Diner", "Granite Bay Imports", "Maple Court Foods", "Eastside Distributors", "Juniper Kitchen"]

TYPE_CUES = {
    "retail": ["retail"],
    "wholesale": ["wholesale"],
    "food_service": ["food service", "food-service"],
    "other": ["other"],
}
TYPES = list(TYPE_CUES.keys())

FEE_BY_TYPE = {"retail": 250, "wholesale": 500, "food_service": 400, "other": 150}


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def money(v, commas):
    if commas and v >= 1000:
        return f"{v:,}"
    return str(v)


def build(seed, sample_no, idx):
    count = 2 + h(seed, idx, 0) % 4
    currency = ["USD", "USD", "CAD", "EUR"][h(seed, idx, 1) % 4]
    commas = h(seed, idx, 2) % 2 == 0
    licenses = []
    used = set()
    for j in range(count):
        ltype = TYPES[h(seed, idx, 10 + j) % len(TYPES)]
        base = FEE_BY_TYPE[ltype] + (h(seed, idx, 20 + j) % 8) * 125
        due = base
        mode = h(seed, idx, 30 + j) % 4
        if mode == 0:
            paid = due
        elif mode == 1:
            paid = 0
        elif mode == 2:
            paid = due // 2
        else:
            paid = due - 75 if due > 75 else due
        name = NAMES[h(seed, idx, 40 + j) % len(NAMES)]
        while name in used and len(used) < len(NAMES):
            name = NAMES[(NAMES.index(name) + 1) % len(NAMES)]
        used.add(name)
        lid = f"LIC-{seed}{sample_no:03d}{idx:02d}{j}"
        licenses.append({
            "license_id": lid,
            "applicant": name,
            "license_type": ltype,
            "fee_due": due,
            "amount_paid": paid,
        })
    facts = {"schedule_currency": currency, "licenses": licenses}

    style = h(seed, idx, 99) % 3
    lines = []
    lines.append(f"License fee register, fees stated in {currency}.")
    if style == 0:
        lines.append(f"Schedule currency: {currency}.")
    else:
        lines.append(f"All amounts below are in {currency} (schedule currency).")
    lines.append("Applications in filing order:")
    for k, lic in enumerate(licenses):
        ltext = lic["license_type"]
        cue = TYPE_CUES[ltext][h(seed, idx, 60 + k) % len(TYPE_CUES[ltext])]
        due_s = money(lic["fee_due"], commas)
        paid_s = money(lic["amount_paid"], commas)
        if k % 2 == 0:
            lines.append(f"- {lic['license_id']} | {lic['applicant']} | category: {cue} | fee due {due_s} | paid {paid_s}")
        else:
            lines.append(f"{lic['applicant']} filed {lic['license_id']} under {cue} license; fee due {due_s}, amount paid {paid_s}.")
    lines.append("Compute the fee due and collected for each license, and total the fees collected.")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    for sample_no in [215]:
        for n in range(args.per_task):
            text, facts = build(seed, sample_no, n)
            row = {
                "id": f"d-s{seed}-t{sample_no}-{n:02d}",
                "sample_no": sample_no,
                "input": text,
                "facts": facts,
            }
            print(json.dumps(row))


if __name__ == "__main__":
    main()
