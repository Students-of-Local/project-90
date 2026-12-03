#!/usr/bin/env python3
"""Development case generator for family s0894.

Prints N JSON rows per sample_no for seeds given on the command line.
Deterministic: derives all choices from sha256 of seed and index.
"""
import argparse
import hashlib
import json
import sys

FAMILY_SAMPLE_NOS = [894]
TASK_STATEMENT = "Validate known intelligence with data from other sources."

STATUS_CUES = {
    "confirmed": ["confirmed by", "corroborated by", "supported by"],
    "contradicted": ["contradicted by", "refuted by", "disputed by"],
    "unverified": ["no independent corroboration", "unverified", "uncorroborated"],
}

REPORT_PREFIXES = ["RPT", "IR", "REP"]
NAMES = ["Harbor", "Mesa", "Quill", "Tamar", "Orin", "Basil", "Vesna", "Lodge"]
CLAIM_IDS = ["C1", "C2", "C3", "C4", "C5", "K1", "K2", "K3"]


def h(seed, n, salt=""):
    d = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def status_of(corr, contra):
    if contra > corr and contra > 0:
        return "contradicted"
    if corr >= 1 and contra == 0:
        return "confirmed"
    if corr >= 1 and contra >= 1 and corr >= contra:
        return "confirmed"
    return "unverified"


def overall_of(statuses):
    if statuses and all(s == "confirmed" for s in statuses):
        return "validated"
    if any(s == "confirmed" for s in statuses):
        return "partially_validated"
    return "not_validated"


def fmt_num(n, comma):
    return f"{n:,}" if comma and n >= 1000 else str(n)


def build(seed, n):
    rid_num = 1000 + h(seed, n, "rid") % 8000
    prefix = REPORT_PREFIXES[h(seed, n, "pfx") % len(REPORT_PREFIXES)]
    report_id = f"{prefix}-{rid_num}"
    k = 2 + h(seed, n, "k") % 3
    claims = []
    for i in range(k):
        cid = CLAIM_IDS[(h(seed, n, f"cid{i}") + i) % len(CLAIM_IDS)]
        if cid in [c["claim_id"] for c in claims]:
            cid = f"C{i + 6}"
        corr = h(seed, n, f"corr{i}") % 4
        contra = h(seed, n, f"contra{i}") % 3
        claims.append({"claim_id": cid, "corroborating_sources": corr,
                       "contradicting_sources": contra})
    return report_id, claims


def render(seed, n, report_id, claims):
    comma = h(seed, n, "comma") % 2 == 0
    layout = h(seed, n, "layout") % 3
    name = NAMES[h(seed, n, "name") % len(NAMES)]
    lines = []
    if layout == 0:
        lines.append(f"Intelligence report header: {report_id}, prepared by {name} desk.")
        lines.append("Claim register:")
        for c in claims:
            cue_c = STATUS_CUES["confirmed"][h(seed, n, c["claim_id"]) % 3]
            lines.append(
                f"  {c['claim_id']} | other sources: {fmt_num(c['corroborating_sources'], comma)} "
                f"supporting, {fmt_num(c['contradicting_sources'], comma)} contradicting")
    elif layout == 1:
        parts = [f"Report {report_id} was reviewed by {name}."]
        for c in claims:
            parts.append(
                f"Claim {c['claim_id']} is backed by {fmt_num(c['corroborating_sources'], comma)} "
                f"other source(s) and opposed by {fmt_num(c['contradicting_sources'], comma)} source(s).")
        lines.append(" ".join(parts))
    else:
        lines.append("DOCUMENT 1 of 2: intelligence report.")
        lines.append(f"Report ID: {report_id}")
        lines.append("DOCUMENT 2 of 2: corroboration tally.")
        for c in claims:
            lines.append(
                f"tally {c['claim_id']}: support count {fmt_num(c['corroborating_sources'], comma)}, "
                f"oppose count {fmt_num(c['contradicting_sources'], comma)}")
    return "\n".join(lines)


def make_row(seed, sample_no, idx):
    report_id, claims = build(seed, idx)
    text = render(seed, idx, report_id, claims)
    facts = {"report_id": report_id, "claims": claims}
    return {
        "id": f"d-s{seed}-t{sample_no}-{idx:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    for sn in FAMILY_SAMPLE_NOS:
        for i in range(args.per_task):
            row = make_row(args.seed, sn, i)
            out.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
