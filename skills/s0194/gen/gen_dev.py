#!/usr/bin/env python3
"""Development case generator for family s0194 (donor thank-you letters)."""
import argparse
import hashlib
import json
import sys

FAMILY = "s0194"

FIRST = ["Eleanor", "Tomas", "Priya", "Marcus", "Ada", "Lena", "Omar", "Grace", "Hiro", "Ines"]
LAST = ["Vance", "Reyes", "Holt", "Nandakumar", "Okafor", "Lindqvist", "Area", "Byrne", "Tanaka", "Quinn"]
ORGS = ["Riverside Literacy Foundation", "Harbor Youth Center", "Cedar Hill Food Bank",
        "Northgate Arts Trust", "Maple Valley Clinic", "Lakeshore Library Friends"]
SENDER_TITLES = ["Development Officer", "Major Gifts Manager", "Annual Fund Coordinator",
                 "Director of Advancement"]
DESIG = {
    "general_fund": ["general fund", "unrestricted"],
    "capital_campaign": ["capital campaign", "building"],
    "scholarship": ["scholarship", "student aid"],
    "program": ["program", "initiative"],
}
DESIG_KEYS = list(DESIG.keys())
SALUT = {
    "formal": ["formal", "Dear Mr", "Dear Ms"],
    "informal": ["informal", "first name"],
}
SALUT_KEYS = ["formal", "informal"]


def pick(seed, n, tag, options):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()
    return options[int.from_bytes(h[:4], "big") % len(options)]


def num(seed, n, tag, lo, hi):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()
    return lo + int.from_bytes(h[:8], "big") % (hi - lo + 1)


def fmt_amount(amount, n, seed):
    # amount is integer dollars plus optional cents handled as str
    whole = int(amount)
    if whole >= 1000 and num(seed, n, "comma", 0, 1) == 0:
        s = f"{whole:,}"
    else:
        s = str(whole)
    cents = amount - whole
    if cents:
        s += f".{int(round(cents * 100)):02d}"
    return "$" + s


def make_date(seed, n):
    y = 2026
    m = num(seed, n, "m", 1, 12)
    d = num(seed, n, "d", 1, 28)
    return y, m, d, f"{y:04d}-{m:02d}-{d:02d}"


def build(seed, n):
    donor_name = f"{pick(seed, n, 'fn', FIRST)} {pick(seed, n, 'ln', LAST)}"
    org = pick(seed, n, "org", ORGS)
    sender_name = f"{pick(seed, n, 'sfn', FIRST)} {pick(seed, n, 'sln', LAST)}"
    sender_title = pick(seed, n, "st", SENDER_TITLES)
    style = pick(seed, n, "style", SALUT_KEYS)
    desig = pick(seed, n, "desig", DESIG_KEYS)
    cents = num(seed, n, "cents", 0, 1)
    whole = num(seed, n, "amt", 25, 5000)
    amount = whole + (0.5 if cents else 0.0)
    y, m, d, date_s = make_date(seed, n)
    cue_style = pick(seed, n, "cs", SALUT[style])
    cue_desig = pick(seed, n, "cd", DESIG[desig])
    amt_str = fmt_amount(amount, n, seed)
    delivery_hint = pick(seed, n, "dh", ["mail", "email"])

    facts = {
        "donor": {"name": donor_name, "salutation_style": style},
        "gift": {"amount": float(amount), "date": date_s, "designation": desig},
        "organization": org,
        "sender": {"name": sender_name, "title": sender_title},
    }

    style_mode = num(seed, n, "smode", 0, 2)
    if style_mode == 0:
        head = f"Donor record for {donor_name}."
    elif style_mode == 1:
        head = f"Gift acknowledgement request from {org}; donor {donor_name}."
    else:
        head = f"Thank-you workflow, donor name {donor_name}, organization {org}."

    lines = [
        head,
        f"Gift received on {date_s} in the amount of {amt_str}.",
        f"Designation: {cue_desig}.",
        f"Salutation preference: {cue_style} salutation.",
        f"Thanks to be signed by {sender_name}, {sender_title}, for {org}.",
        f"Preferred delivery channel: {delivery_hint}.",
    ]
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    out = sys.stdout
    for n in range(args.per_task):
        text, facts = build(seed, n)
        row = {
            "id": f"d-s{seed}-t194-{n:02d}",
            "sample_no": 194,
            "input": text,
            "facts": facts,
        }
        out.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
