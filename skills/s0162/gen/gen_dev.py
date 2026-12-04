#!/usr/bin/env python3
"""Development case generator for family s0162 (customs import documentation)."""
import argparse
import hashlib
import json
import sys

FAMILY = "s0162"
TASK_ID = "15932"

DOC_TYPES = [
    ("commercial_invoice", "Commercial Invoice"),
    ("packing_list", "Packing List"),
    ("certificate_of_origin", "Certificate of Origin"),
    ("bill_of_lading", "Bill of Lading"),
    ("air_waybill", "Air Waybill"),
    ("truck_manifest", "Truck Manifest"),
    ("power_of_attorney", "Power of Attorney"),
    ("importer_security_filing", "Importer Security Filing"),
]
MODE_CUES = {
    "ocean": ["ocean", "sea freight", "vessel", "container ship"],
    "air": ["air freight", "air cargo", "by air"],
    "truck": ["truck", "road freight", "highway"],
}
PREF_CUES = {
    "yes": ["preferential rate claimed", "FTA claim: yes", "claiming preference"],
    "no": ["no preferential claim", "FTA claim: no", "general rate only"],
}
STATUS_CUES = {
    "received": ["received", "on file", "in folder"],
    "not_received": ["not received", "missing", "outstanding"],
    "data_only": ["data only", "details only", "not yet drafted"],
}
IMPORTERS = [
    "Harbor Supply Co", "Maple Ridge Trading Ltd", "Blue Fjord Imports",
    "Northgate Parts Inc", "Solano Textile LLC", "KiteWorks Distribution",
    "Ember Valley Foods", "Tamarack Goods Corp",
]
PREFIXES = ["SH", "FILE", "BRK", "ENT"]


def h(seed, n, tag=""):
    return hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()


def pick(seq, seed, n, tag=""):
    d = h(seed, n, tag)
    return seq[int.from_bytes(d[:4], "big") % len(seq)]


def rint(seed, n, lo, hi, tag=""):
    d = h(seed, n, tag)
    return lo + int.from_bytes(d[:4], "big") % (hi - lo + 1)


def build_row(seed, n):
    mode = pick(["ocean", "air", "truck"], seed, n, "mode")
    pref = pick(["yes", "no"], seed, n, "pref")
    importer = pick(IMPORTERS, seed, n, "imp")
    prefix = pick(PREFIXES, seed, n, "pfx")
    ref_num = rint(seed, n, 10000, 99999, "ref")
    shipment_ref = f"{prefix}-{ref_num}"

    # choose 5-7 document lines, distinct doc types, mode-appropriate transport doc
    count = rint(seed, n, 5, 7, "cnt")
    order = sorted(range(len(DOC_TYPES)), key=lambda i: h(seed, n, f"ord{i}"))
    chosen = [DOC_TYPES[i] for i in order[:count]]
    transport = {"ocean": "bill_of_lading", "air": "air_waybill", "truck": "truck_manifest"}[mode]
    keys = [c[0] for c in chosen]
    if transport not in keys:
        chosen[0] = next(c for c in DOC_TYPES if c[0] == transport)
    # ensure at least one document of each status across the row when possible
    statuses = ["received", "not_received", "data_only"]
    docs = []
    for i, (dt, _label) in enumerate(chosen):
        st = statuses[(int.from_bytes(h(seed, n, f"st{i}")[:4], "big") + i) % 3]
        docs.append({"doc_type": dt, "status": st})
    # guarantee variety: force first doc status to differ on odd rows
    if n % 2 == 1 and docs:
        docs[0]["status"] = statuses[n % 3]

    facts = {
        "shipment_ref": shipment_ref,
        "importer": importer,
        "transport_mode": mode,
        "claims_preference": pref,
        "documents": docs,
    }
    return facts


def label_of(dt):
    return dict(DOC_TYPES)[dt]


def render(facts, seed, n):
    layout = n % 3
    ref = facts["shipment_ref"]
    imp = facts["importer"]
    mode = facts["transport_mode"]
    pref = facts["claims_preference"]
    mode_cue = MODE_CUES[mode][n % len(MODE_CUES[mode])]
    pref_cue = PREF_CUES[pref][n % 2]
    lines = []
    if layout == 0:
        lines.append(f"Intake note - file {ref}")
        lines.append(f"Importer of record: {imp}. Transport: {mode_cue}. Entry: {pref_cue}.")
        lines.append("Document log:")
        for d in facts["documents"]:
            cue = STATUS_CUES[d["status"]][n % 3]
            lines.append(f" - {label_of(d['doc_type'])}: {cue}")
    elif layout == 1:
        lines.append(f"{ref} | {imp} | {mode_cue} | {pref_cue}")
        lines.append("Doc | Status")
        for d in facts["documents"]:
            cue = STATUS_CUES[d["status"]][(n + 1) % 3]
            lines.append(f"{label_of(d['doc_type'])} | {cue}")
    else:
        parts = [f"The file for {imp} is reference {ref}, shipped {mode_cue}; {pref_cue}."]
        for d in facts["documents"]:
            cue = STATUS_CUES[d["status"]][(n + 2) % 3]
            parts.append(f"The {label_of(d['doc_type'])} is {cue}.")
        lines.append(" ".join(parts))
    return "\n".join(lines)


def make(seed, n, idx):
    facts = build_row(seed, n)
    text = render(facts, seed, idx)
    return {
        "id": f"d-s{seed}-t162-{n:02d}",
        "sample_no": 162,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    out = sys.stdout
    for i in range(a.per_task):
        row = make(a.seed, i, i)
        out.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
