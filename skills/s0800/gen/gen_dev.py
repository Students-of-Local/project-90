#!/usr/bin/env python3
"""Development case generator for family s0800 (neurodiagnostic test report to physician)."""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 800
STUDY_TYPES = [
    ("Routine EEG", [("Posterior dominant rhythm", "Hz"), ("Background amplitude", "uV"), ("Hyperventilation response", "s")]),
    ("Nerve Conduction Study", [("Median motor distal latency", "ms"), ("Ulnar sensory amplitude", "uV"), ("Peroneal CMAP amplitude", "mV")]),
    ("Visual Evoked Potential", [("P100 latency", "ms"), ("P100 amplitude", "uV")]),
    ("Somatosensory Evoked Potential", [("N20 latency", "ms"), ("Interpeak latency N9-N20", "ms")]),
    ("Brainstem Auditory Evoked Response", [("Wave V latency", "ms"), ("I-V interval", "ms")]),
    ("Electromyography", [("Insertional activity", "score"), ("Motor unit duration", "ms")]),
]
PHYSICIANS = ["Dr. Ilse Varga", "Dr. Maren Okafor", "Dr. Tobias Lindqvist", "Dr. Amara Chen", "Dr. Ruben Solis", "Dr. Hana Kowalczyk"]
STATUS_WORDS = {"normal": ["within normal", "normal"], "abnormal": ["abnormal", "prolonged", "reduced"], "borderline": ["borderline", "equivocal"]}
IMPRESSION_WORDS = {"normal": ["overall normal", "no significant abnormality"], "abnormal": ["overall abnormal", "abnormal study"], "inconclusive": ["inconclusive", "non-diagnostic"]}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def make_case(seed, n):
    st_name, meas_defs = pick(STUDY_TYPES, seed, n, "st")
    phys = pick(PHYSICIANS, seed, n, "ph")
    patient = f"NR-{30000 + h(seed, n, 'pt') % 60000}"
    month = 1 + h(seed, n, "mo") % 12
    day = 1 + h(seed, n, "dy") % 28
    date = f"2026-{month:02d}-{day:02d}"
    meas = []
    k = 1 + h(seed, n, "nm") % len(meas_defs)
    for i, (name, unit) in enumerate(meas_defs[:k]):
        val = round(1 + (h(seed, n, f"v{i}") % 9000) / 100.0, 1)
        status = pick(["normal", "abnormal", "borderline"], seed, n, f"s{i}")
        meas.append({"name": name, "value": val, "unit": unit, "status": status})
    if all(m["status"] == "normal" for m in meas):
        overall = "normal"
    elif any(m["status"] == "abnormal" for m in meas):
        overall = "abnormal"
    else:
        overall = "inconclusive"
    facts = {
        "study": {"study_type": st_name, "study_date": date},
        "referring_physician": phys,
        "patient_ref": patient,
        "measurements": meas,
        "overall_impression": overall,
    }
    lines = []
    style = h(seed, n, "style") % 3
    if style == 0:
        lines.append(f"Patient ref {patient}. Referred by {phys}.")
        lines.append(f"Study: {st_name} performed {date}.")
        for m in meas:
            lines.append(f"  {m['name']}: {m['value']} {m['unit']} - {pick(STATUS_WORDS[m['status']], seed, n, m['name'])}")
        lines.append(f"Impression: {pick(IMPRESSION_WORDS[overall], seed, n, 'imp')}.")
    elif style == 1:
        lines.append(f"Neurodiagnostic lab log. Study {st_name} on {date} for patient {patient}, ordered by {phys}.")
        parts = []
        for m in meas:
            parts.append(f"{m['name']} measured {m['value']} {m['unit']}, {pick(STATUS_WORDS[m['status']], seed, n, m['name'] + 'x')}")
        lines.append("; ".join(parts) + ".")
        lines.append(f"Read as {pick(IMPRESSION_WORDS[overall], seed, n, 'imp2')}.")
    else:
        lines.append("REFERRAL FORM")
        lines.append(f"Requesting physician: {phys}")
        lines.append(f"Patient reference: {patient}")
        lines.append(f"Test: {st_name} | date {date}")
        lines.append("RESULTS TABLE")
        for m in meas:
            lines.append(f"{m['name']} | {m['value']:,} {m['unit']} | {pick(STATUS_WORDS[m['status']], seed, n, m['name'] + 'y')}" if m['value'] >= 1000 else f"{m['name']} | {m['value']} {m['unit']} | {pick(STATUS_WORDS[m['status']], seed, n, m['name'] + 'y')}")
        lines.append(f"Summary: {pick(IMPRESSION_WORDS[overall], seed, n, 'imp3')}.")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    out = []
    for n in range(args.per_task):
        text, facts = make_case(args.seed, n)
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
        out.append(json.dumps(row, ensure_ascii=False))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
