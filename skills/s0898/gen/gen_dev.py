import argparse
import hashlib
import json
import sys

CASE_PREFIXES = ["EV", "CS", "PD"]
RECIPIENTS = ["supervisor", "crime_lab", "court_official"]
CUES = {
    "supervisor": ["supervisor", "sergeant", "lieutenant"],
    "crime_lab": ["crime lab", "laboratory", "lab"],
    "court_official": ["court", "clerk", "prosecutor"],
}
DESCRIPTIONS = [
    "Blood-stained towel",
    "Spent 9mm casing",
    "Unlabeled plastic bag with residue",
    "Folded paper note",
    "Cracked phone screen",
    "Pair of gloves",
    "Glass bottle with fingerprints",
    "Torn fabric fragment",
    "Digital camera memory card",
    "Pry bar",
]
NAMES_FIRST = ["Alder", "Birch", "Cedar", "Dunmore", "Elm", "Fallon", "Garrow", "Hale"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def build(seed, n):
    v = h(seed, n)
    rec = RECIPIENTS[v % 3]
    cue = CUES[rec][(v // 3) % len(CUES[rec])]
    case_number = f"{20 + (v // 7) % 10}-{100 + (v // 11) % 900:04d}"
    month = 1 + (v // 13) % 12
    day = 1 + (v // 17) % 28
    date = f"2026-{month:02d}-{day:02d}"
    count = 1 + (h(seed, n, "c") % 4)
    items = []
    for i in range(count):
        eid = f"EV-{1000 + (h(seed, n, 'e' + str(i)) % 9000)}"
        desc = DESCRIPTIONS[h(seed, n, 'd' + str(i)) % len(DESCRIPTIONS)]
        items.append({"evidence_id": eid, "description": desc})
    officer = NAMES_FIRST[h(seed, n, 'o') % len(NAMES_FIRST)]
    style = n % 3
    item_lines = "; ".join(f"{it['evidence_id']} {it['description']}" for it in items)
    if style == 0:
        text = (f"Case {case_number}. Submitted {date} to {cue} for legal proceedings. "
                f"Items: {item_lines}. Officer {officer}.")
    elif style == 1:
        text = (f"Chain-of-custody log. Officer {officer} transferred the following items on {date}, "
                f"case no. {case_number}, recipient {cue}: {item_lines}.")
    else:
        lines = [f"Submission record, case {case_number}, date {date}, recipient {cue}."]
        for it in items:
            lines.append(f"  tag {it['evidence_id']} - {it['description']}")
        text = "\n".join(lines)
    facts = {
        "case_number": case_number,
        "recipient_type": rec,
        "submission_date": date,
        "items": items,
    }
    return text, facts


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--per-task", type=int, required=True)
    a = p.parse_args()
    seen = set()
    out = []
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "id": f"d-s{a.seed}-t898-{n:02d}",
            "sample_no": 898,
            "input": text,
            "facts": facts,
        })
    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
