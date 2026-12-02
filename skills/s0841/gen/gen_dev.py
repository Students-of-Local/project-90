import argparse
import hashlib
import json
import sys

FAMILY_ID = "s0841"
SAMPLE_NO = 841

CONDITIONS = [
    "Lower back pain", "Type 2 diabetes follow-up", "Hypertension", "Right knee sprain",
    "Asthma exacerbation", "Post-operative wound care", "Migraine", "Iron deficiency anemia",
    "Seasonal allergic rhinitis", "Ankle fracture recovery",
]
TREATMENTS = [
    "Physical therapy, 6 sessions", "Continue metformin, adjust dose", "Lisinopril 10 mg daily",
    "RICE protocol and ibuprofen", "Albuterol inhaler as needed", "Dressing change, suture check",
    "Sumatriptan 50 mg at onset", "Oral ferrous sulfate, recheck CBC", "Cetirizine 10 mg nightly",
    "Cast removal, begin weight-bearing",
]
STATUSES = ["improving", "stable", "worsening", "resolved"]
CUES = {
    "improving": ["improving", "better", "improved"],
    "stable": ["stable", "unchanged"],
    "worsening": ["worsening", "worse", "deteriorating"],
    "resolved": ["resolved", "cleared"],
}
NAMES = [
    "Maria Lindqvist", "Tomas Okafor", "Yuki Harada", "Diane Mbeki", "Owen Calloway",
    "Priya Raman", "Felix Brandt", "Ngozi Adeyemi", "Lucas Ferreira", "Hana Kowalski",
]


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(seq, key):
    return seq[h(key) % len(seq)]


def make_row(seed, n):
    key = f"{seed}-{n}"
    name = pick(NAMES, key + "name")
    record_id = f"MR-{20000 + h(key + 'rid') % 9000}"
    nvisits = 2 + h(key + "nv") % 3
    visits = []
    month = 1 + h(key + "m") % 6
    for i in range(nvisits):
        day = 3 + (h(f"{key}d{i}") % 20)
        date = f"2026-{month + i:02d}-{day:02d}"
        cond = pick(CONDITIONS, f"{key}c{i}")
        treat = pick(TREATMENTS, f"{key}t{i}")
        status = pick(STATUSES, f"{key}s{i}")
        visits.append({"date": date, "condition": cond, "treatment": treat, "status": status})

    lines = []
    use_header_name_first = h(key + "hn") % 2 == 0
    if use_header_name_first:
        lines.append(f"{name} - chart record {record_id}")
    else:
        lines.append(f"Chart record {record_id} for patient {name}")
    for i, v in enumerate(visits):
        cue = CUES[v["status"]][h(f"{key}cue{i}") % len(CUES[v["status"]])]
        lines.append(
            f"Visit {v['date']}: condition {v['condition']}; treatment {v['treatment']}; "
            f"status {cue}."
        )
    text = "\n".join(lines)

    facts = {"patient": {"name": name, "record_id": record_id}, "visits": visits}
    return {
        "id": f"d-s{seed}-t773-{n:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        row = make_row(a.seed, n)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
