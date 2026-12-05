#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

FAMILY = "s0894"

STATUS_WORDS = ["validated", "contradicted", "unverified"]

SUBJECTS = ["the harbor shipment", "the relay station", "the supply convoy", "the border crossing", "the warehouse audit", "the courier route"]
SOURCE_NAMES = ["Field Log A", "Sensor Feed B", "Port Register C", "Signals Digest D", "Patrol Notes E"]
REPORT_PREFIXES = ["RPT", "INT", "BRF"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def build_row(seed, n):
    k = h(seed, n)
    report_num = 1000 + (k % 9000)
    prefix = REPORT_PREFIXES[(k >> 3) % len(REPORT_PREFIXES)]
    report_id = f"{prefix}-{report_num}"

    claims_total = 3 + ((k >> 7) % 8)
    contradicted = (k >> 11) % 3
    validated = (k >> 15) % (claims_total - contradicted + 1)
    unverified = claims_total - validated - contradicted

    subject = SUBJECTS[(k >> 19) % len(SUBJECTS)]
    src = SOURCE_NAMES[(k >> 23) % len(SOURCE_NAMES)]
    style = (k >> 27) % 3
    comma = ((k >> 29) % 2) == 0
    num_fmt = (lambda x: f"{x:,}") if comma else (lambda x: str(x))

    cv = num_fmt(claims_total)
    vv = num_fmt(validated)
    cc = num_fmt(contradicted)
    uu = num_fmt(unverified)

    if style == 0:
        text = (
            f"Known intelligence report {report_id} makes {cv} claims about {subject}. "
            f"Cross-check against {src}: {vv} claims are corroborated by at least one independent source, "
            f"{cc} are directly contradicted by another source, and {uu} have no corroboration and no contradiction."
        )
    elif style == 1:
        text = (
            f"Validation worksheet\n"
            f"Report ID: {report_id}\n"
            f"Claims in report: {cv}\n"
            f"Corroborated (YTD check vs {src}): {vv}\n"
            f"Contradicted by other sources: {cc}\n"
            f"Unverified (no corroboration, no contradiction): {uu}"
        )
    else:
        text = (
            f"Packet contents:\n"
            f"- Cover note: review of {report_id} regarding {subject}.\n"
            f"- Tally from {src}, qty of claims {cv} total.\n"
            f"- Corroborated by independent sources: {vv}; contradicted: {cc}; unverified: {uu}."
        )

    if (k >> 31) % 2 == 0:
        text = "Analyst memo. " + text

    facts = {
        "report_id": report_id,
        "claims_total": claims_total,
        "validated_count": validated,
        "contradicted_count": contradicted,
        "unverified_count": unverified,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()

    seed = args.seed
    sample_nos = [894]
    seen = set()
    out = []
    for sn in sample_nos:
        for i in range(args.per_task):
            n = i
            for attempt in range(50):
                text, facts = build_row(seed, n * 100 + attempt)
                key = " ".join(text.lower().split())
                if key not in seen:
                    seen.add(key)
                    break
            row = {
                "id": f"d-s{seed}-t{sn}-{i:02d}",
                "sample_no": sn,
                "input": text,
                "facts": facts,
            }
            out.append(row)
    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
