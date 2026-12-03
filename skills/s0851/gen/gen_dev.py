#!/usr/bin/env python3
"""Development case generator for family s0851.

Prints one JSON object per line: {"id", "sample_no", "input", "facts"}.
No network, no files, stdlib only. Deterministic per seed.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 851
TASK_LABEL = "t773"

FACILITIES = [
    "Harbor View Clinic",
    "Northgate Family Care",
    "Cedar Ridge Medical Group",
    "Riverbend Health Center",
    "Lakeside Pediatrics",
    "Maple Street Urgent Care",
    "Pine Hollow Hospital Annex",
    "Eastfield Community Clinic",
    "Summit Oncology Partners",
    "Willow Creek Behavioral Health",
]

ENCRYPTION = {
    "encrypted": ["encryption: full", "AES-256 at rest"],
    "partially_encrypted": ["encryption: partial"],
    "unencrypted": ["encryption: none", "unencrypted"],
}

USERS = ["jdoe", "mlin", "rpatel", "kosei", "tvargas", "ahill", "bnguyen", "sokafor"]
SYSTEMS = ["EHR-Main", "LabPortal", "Billing-Core", "Imaging-PACS"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def build_case(seed, n):
    facility = pick(FACILITIES, seed, n, "fac")
    records = 5 + h(seed, n, "rec") % 40
    unauth = h(seed, n, "un") % 4
    if h(seed, n, "zero") % 3 == 0:
        unauth = 0
    enc_keys = list(ENCRYPTION.keys())
    enc = pick(enc_keys, seed, n, "enc")
    cue = pick(ENCRYPTION[enc], seed, n, "cue")
    layout = h(seed, n, "layout") % 3
    name_first = h(seed, n, "nf") % 2 == 0
    thousands = h(seed, n, "th") % 2 == 0
    abbrev = h(seed, n, "ab") % 2 == 0

    lines_entries = []
    for i in range(records):
        user = pick(USERS, seed, n, f"u{i}")
        system = pick(SYSTEMS, seed, n, f"s{i}")
        status = "UNAUTHORIZED" if i < unauth else "authorized"
        lines_entries.append(f"  {i+1:03d} | {user} | {system} | {status}")

    rec_word = "access entries" if not abbrev else "access entries (ACC)"
    unauth_word = "entries flagged UNAUTHORIZED"
    rec_str = str(records)
    unauth_str = str(unauth)

    if layout == 0:
        header = f"Facility: {facility}" if not name_first else f"{facility} -- access audit log"
        body = [
            header,
            f"Total {rec_word}: {rec_str}",
            f"Count of {unauth_word}: {unauth_str}",
            f"Encryption status line: {cue}",
            "Entries:",
        ] + lines_entries
        text = "\n".join(body)
    elif layout == 1:
        text = (
            f"During the review period, {facility} logged {rec_str} {rec_word} against the "
            f"records system. Of these, {unauth_str} {unauth_word}. Storage was recorded as "
            f"{cue}."
        )
        if name_first:
            text = f"{facility}: " + text
    else:
        text = (
            f"Packet memo for {facility}.\n"
            f"Doc 1 - access summary: {rec_word} = {rec_str}; {unauth_word} = {unauth_str}.\n"
            f"Doc 2 - storage note: {cue}."
        )

    if thousands and records >= 1000:
        text = text.replace(rec_str, f"{records:,}")

    facts = {
        "facility": facility,
        "records_reviewed": records,
        "unauthorized_access_events": unauth,
        "encryption_status": enc,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        text, facts = build_case(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-{TASK_LABEL}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
