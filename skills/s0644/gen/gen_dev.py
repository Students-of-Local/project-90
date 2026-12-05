#!/usr/bin/env python3
# Development case generator for family s0644.
import argparse
import hashlib
import json
import sys

FAMILY = "s0644"
TASK_NO = 644

NAMES = [
    "Ilona Varga", "Tomas Brenner", "Maya Okafor", "Lucas Ferreira", "Priya Nair",
    "Jonas Keller", "Amara Diallo", "Felix Hart", "Sofia Lindqvist", "Ravi Menon",
    "Nora Quill", "Diego Morales",
]

ASSESS_NAMES = [
    "Map quiz", "Climate essay", "Final exam", "Field report", "Midterm",
    "Lab worksheet", "Presentation", "Problem set",
]

FIELD_LABELS = [
    "Emergency contact", "Address on file", "Guardian consent", "Immunization record",
    "Advisor assigned", "Major declared", "Photo ID", "Signed honor code",
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_num(x, comma):
    if comma and x >= 1000:
        return f"{x:,}"
    return str(x)


def build_case(seed, n):
    student = pick(NAMES, seed, n, "name")
    sessions_total = 20 + (h(seed, n, "st") % 15)
    sessions_attended = max(0, sessions_total - (h(seed, n, "miss") % 9))
    count = 2 + (h(seed, n, "nassess") % 3)
    weights_base = [20, 30, 50] if count == 3 else [25, 25, 50] if count == 2 else [20, 20, 30, 30]
    weights = weights_base[:count]
    if count == 2:
        weights = [40, 60]
    assessments = []
    for i in range(count):
        max_score = pick([20, 50, 100, 40], seed, n, f"max{i}")
        score = (h(seed, n, f"sc{i}") % (max_score + 1))
        name = ASSESS_NAMES[(h(seed, n, f"an{i}")) % len(ASSESS_NAMES)]
        assessments.append({
            "name": name,
            "score": score,
            "max_score": max_score,
            "weight_percent": weights[i],
        })
    req = 6 + (h(seed, n, "req") % 5)
    pres = max(0, req - (h(seed, n, "pres") % 3))
    facts = {
        "student": student,
        "sessions_total": sessions_total,
        "sessions_attended": sessions_attended,
        "assessments": assessments,
        "record_fields_required": req,
        "record_fields_present": pres,
    }
    comma = h(seed, n, "comma") % 2 == 0
    style = h(seed, n, "style") % 3
    lines = []
    if style == 0:
        lines.append(f"Roster extract - {student}")
        lines.append(f"Sessions held: {sessions_total}; sessions attended: {sessions_attended}")
        lines.append("Graded work:")
        for a in assessments:
            lines.append(f"  - {a['name']}: {a['score']} of {a['max_score']} points, weight {a['weight_percent']}%")
        lines.append(f"Record fields: {pres} of {req} required fields filled in.")
    elif style == 1:
        lines.append(f"Registrar note: {student} attended {sessions_attended} of {sessions_total} class sessions this term.")
        parts = [f"{a['name']} scored {a['score']}/{a['max_score']} (weighted {a['weight_percent']} percent)" for a in assessments]
        lines.append("Assessments: " + "; ".join(parts) + ".")
        lines.append(f"File completeness: {pres} out of {req} required fields present.")
    else:
        lines.append("Course record packet")
        lines.append(f"Attendance log for {student}: total sessions {sessions_total}, attended {sessions_attended}.")
        lines.append("Gradebook rows:")
        for a in assessments:
            lines.append(f"  {a['name']} | points {a['score']} / {a['max_score']} | weight {a['weight_percent']} percent")
        lines.append(f"Required record fields filled: {pres} / {req}")
    text = "\n".join(lines)
    if comma:
        text = text.replace(str(sessions_total), fmt_num(sessions_total, True))
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    out = []
    for n in range(args.per_task):
        text, facts = build_case(args.seed, n)
        key = text.lower().split()
        key = " ".join(key)
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{TASK_NO}-{n:02d}",
            "sample_no": TASK_NO,
            "input": text,
            "facts": facts,
        }
        out.append(json.dumps(row, ensure_ascii=False))
    sys.stdout.write("\n".join(out) + ("\n" if out else ""))


if __name__ == "__main__":
    main()
