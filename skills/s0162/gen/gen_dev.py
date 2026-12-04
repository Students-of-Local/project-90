#!/usr/bin/env python3
"""Development case generator for family s0162."""
import argparse
import hashlib
import json
import sys

FAMILY = "s0162"
SAMPLE_NOS = [162]
TASK_STATEMENT = ("Request or compile necessary import documentation, such as customs invoices, "
                  "certificates of origin, and cargo-control documents.")

MODES = ["ocean", "air", "truck"]
MODE_CUES = {
    "ocean": ["ocean", "vessel", "container"],
    "air": ["air freight", "airport"],
    "truck": ["truck", "land border"],
}
FTA_VALUES = ["preference_claimed", "no_preference"]
FTA_CUES = {
    "preference_claimed": ["FTA preference: yes", "claiming FTA preference", "USMCA claim"],
    "no_preference": ["FTA preference: no", "no preference claimed", "MFN duty only"],
}
DOC_TYPES = ["commercial_invoice", "packing_list", "certificate_of_origin", "bill_of_lading",
             "air_waybill", "truck_manifest", "isf_filing", "cargo_release", "entry_summary"]
DOC_CUES = {
    "commercial_invoice": ["Commercial Invoice"],
    "packing_list": ["Packing List"],
    "certificate_of_origin": ["Certificate of Origin"],
    "bill_of_lading": ["Ocean Bill of Lading"],
    "air_waybill": ["Air Waybill (AWB)"],
    "truck_manifest": ["Truck Manifest"],
    "isf_filing": ["ISF 10+2 Filing"],
    "cargo_release": ["Cargo Release (CBP Form 3461)"],
    "entry_summary": ["Entry Summary (CBP Form 7501)"],
}
STATUSES = ["on_file", "incomplete", "not_received"]
STATUS_CUES = {
    "on_file": ["received, complete", "on file and complete"],
    "incomplete": ["received, incomplete", "unsigned", "missing fields"],
    "not_received": ["not received", "outstanding", "not started", "not filed"],
}
STATUS_WORDS = {
    "on_file": "complete",
    "incomplete": "incomplete",
    "not_received": "not received",
}

IMPORTERS = ["Harbor Supply Co", "Northgate Tool & Die Inc", "Bluewater Imports LLC",
             "Pinecrest Goods Co", "Summit Parts Inc", "Eastline Apparel LLC"]
SUPPLIERS = ["Lian Textile Works", "Casa Metalurgica del Norte", "Orchid Plastics Ltd",
             "Sunmark Electronics", "Delta Ceramics Co", "Riverbend Foods SA"]
COUNTRIES = ["Vietnam", "Mexico", "Thailand", "Canada", "India", "Peru"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def build_case(seed, n):
    mode = MODES[(h(seed, n, "mode") + n) % len(MODES)]
    fta = FTA_VALUES[(h(seed, n, "fta") + n) % len(FTA_VALUES)]
    importer = pick(IMPORTERS, seed, n, "imp")
    supplier = pick(SUPPLIERS, seed, n, "sup")
    country = pick(COUNTRIES, seed, n, "cty")
    ref = f"SHP-{10000 + h(seed, n, 'ref') % 89999}"
    count = 3 + h(seed, n, "cnt") % 5
    start = h(seed, n, "start") % len(DOC_TYPES)
    docs = []
    for i in range(count):
        dt = DOC_TYPES[(start + i * 2) % len(DOC_TYPES)]
        if any(d["doc_type"] == dt for d in docs):
            continue
        st = STATUSES[(h(seed, n, f"st{i}") + i) % len(STATUSES)]
        docs.append({"doc_type": dt, "status": st})
    # ensure at least one not_received and one on_file for variety
    docs[0]["status"] = "not_received" if n % 2 == 0 else "on_file"
    if len(docs) > 1:
        docs[1]["status"] = "incomplete"
    facts = {
        "shipment_ref": ref,
        "importer": importer,
        "supplier": supplier,
        "origin_country": country,
        "mode": mode,
        "fta_preference": fta,
        "documents": docs,
    }
    # Render input as a broker file with varied layout.
    layout = (n + seed) % 3
    mode_cue = MODE_CUES[mode][(n + seed) % len(MODE_CUES[mode])]
    fta_cue = FTA_CUES[fta][(n + seed) % len(FTA_CUES[fta])]
    lines = []
    if layout == 0:
        lines.append(f"Broker file {ref} - importer of record: {importer}")
        lines.append(f"Supplier: {supplier}, origin {country}. Movement: {mode_cue}. {fta_cue}.")
        lines.append("Document checklist:")
        for d in docs:
            dc = DOC_CUES[d["doc_type"]][0]
            sc = STATUS_CUES[d["status"]][n % len(STATUS_CUES[d["status"]])]
            lines.append(f"- {dc}: {sc}")
    elif layout == 1:
        lines.append(f"File packet for {ref}. Importer {importer} buys from {supplier} in {country} by {mode_cue}.")
        lines.append(f"Preference status: {fta_cue}.")
        lines.append("| Document | State |")
        for d in docs:
            dc = DOC_CUES[d["doc_type"]][0]
            sc = STATUS_CUES[d["status"]][n % len(STATUS_CUES[d["status"]])]
            lines.append(f"| {dc} | {sc} |")
    else:
        lines.append(f"Shipment {ref} for {importer}; {supplier} ships from {country}, {mode_cue} move, {fta_cue}.")
        parts = []
        for d in docs:
            dc = DOC_CUES[d["doc_type"]][0]
            sc = STATUS_CUES[d["status"]][n % len(STATUS_CUES[d["status"]])]
            parts.append(f"{dc} is {sc}")
        lines.append("Checklist notes: " + "; ".join(parts) + ".")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for sample_no in SAMPLE_NOS:
        for n in range(args.per_task):
            text, facts = build_case(args.seed, n)
            row = {
                "id": f"d-s{args.seed}-t{sample_no}-{n:02d}",
                "sample_no": sample_no,
                "input": text,
                "facts": facts,
            }
            sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
