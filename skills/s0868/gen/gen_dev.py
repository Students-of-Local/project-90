#!/usr/bin/env python3
"""Development case generator for family s0868.

Prints JSON lines: {"id", "sample_no", "input", "facts"}.
Deterministic: derived from sha256 of seed and index.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 868
TASK_ID = "9416"

FIRST = ["Marisol", "Tobias", "Amara", "Lucan", "Ilse", "Rafael", "Priya", "Osei", "Greta", "Dmitri"]
LAST = ["Quintero", "Okonkwo", "Lindqvist", "Haddad", "Moreau", "Ferreira", "Nakamura", "Berglund", "Achebe", "Sorensen"]
PHYS = ["Hollis Brandt", "Ines Calloway", "Mateo Varga", "Ruth Ekwueme", "Anton Pell", "Celia Noor", "Edwin Marsh", "Yara Stroud"]
REPORT_TYPES = ["operative", "discharge_summary", "consultation", "progress_note", "radiology"]
CHANNELS = ["printed", "electronic"]

TYPE_CUES = {
    "operative": ["operative report", "op note", "procedure performed"],
    "discharge_summary": ["discharge summary", "discharged"],
    "consultation": ["consultation", "consult"],
    "progress_note": ["progress note", "follow-up visit"],
    "radiology": ["radiology", "imaging study", "x-ray report"],
}
CHAN_CUES = {
    "printed": ["print copy", "paper copy", "printed"],
    "electronic": ["electronic", "EHR", "secure message"],
}

BODIES = {
    "operative": "Procedure performed: laparoscopic cholecystectomy. Findings unremarkable. Estimated blood loss minimal.",
    "discharge_summary": "Patient admitted with pneumonia, treated with IV antibiotics, improved and discharged home stable.",
    "consultation": "Reason for consult: chest pain evaluation. Impression: musculoskeletal origin likely. Recommend outpatient follow-up.",
    "progress_note": "Interval improvement noted. Continue current medication and reassess in two weeks.",
    "radiology": "Chest x-ray: lungs clear, no effusion. Heart size within normal limits.",
}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def make_row(seed, n):
    name = f"{pick(FIRST, seed, n, 'f')} {pick(LAST, seed, n, 'l')}"
    mrn = f"{pick(['K', 'R', 'M', 'T'], seed, n, 'm')}-{10000 + h(seed, n, 'mrn') % 89999}"
    month = 1 + h(seed, n, 'mo') % 12
    day = 1 + h(seed, n, 'd') % 28
    date = f"{2024 + h(seed, n, 'y') % 3}-{month:02d}-{day:02d}"
    phys = pick(PHYS, seed, n, 'p')
    rtype = REPORT_TYPES[(h(seed, n, 'rt') + n) % len(REPORT_TYPES)]
    chan = CHANNELS[(h(seed, n, 'ch') + n) % len(CHANNELS)]
    body = BODIES[rtype]
    tcue = pick(TYPE_CUES[rtype], seed, n, 'tc')
    ccue = pick(CHAN_CUES[chan], seed, n, 'cc')

    style = h(seed, n, 'style') % 3
    if style == 0:
        text = (f"{name} | MRN {mrn} | Encounter {date} | Dr. {phys}\n"
                f"Dictated {tcue}. Delivery: {ccue}.\n{body}")
    elif style == 1:
        text = (f"Dictation for {name}, record {mrn}, seen {date} by Dr. {phys}. "
                f"This is a {tcue}. Return via {ccue}. Body: {body}")
    else:
        text = (f"Packet item 1: {tcue} header\nPatient: {name}\nMRN {mrn}\nDate of service: {date}\n"
                f"Physician: Dr. {phys}\nRequested delivery: {ccue}\nTranscript: {body}")

    facts = {
        "patient_name": name,
        "record_number": mrn[len("MRN "):] if mrn.startswith("MRN ") else mrn,
        "encounter_date": date,
        "physician_name": phys,
        "report_type": rtype,
        "report_text": body,
        "delivery_channel": chan,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        text, facts = make_row(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
