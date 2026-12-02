import argparse
import hashlib
import json
import datetime


def H(seed, key):
    return hashlib.sha256(("%s-%s" % (seed, key)).encode()).digest()


def pick(seq, seed, key):
    return seq[int.from_bytes(H(seed, key), "big") % len(seq)]


def num(seed, key, lo, hi):
    return lo + int.from_bytes(H(seed, key), "big") % (hi - lo + 1)


NAMES = [
    "Mara Ellison", "Devon Park", "Priya Nandakumar", "Colin Reyes",
    "Hana Bergstrom", "Omar Haddad", "Lena Kowalski", "Theo Marsh",
    "Imani Clarke", "Ravi Solberg", "Greta Lindqvist", "Nadia Farouk",
    "Simon Achebe", "Yara Delacroix", "Felix Turner", "Mei Lin Zhao",
]

CONDITIONS = [
    "essential hypertension", "type 2 diabetes mellitus",
    "mild persistent asthma", "chronic lower back pain",
    "recurrent migraine", "knee osteoarthritis",
    "gastroesophageal reflux disease", "chronic insomnia",
    "seasonal allergic rhinitis", "primary hypothyroidism",
    "iron deficiency anemia", "generalized anxiety disorder",
]

TREATMENTS = [
    "lisinopril 10 mg once daily", "metformin 500 mg twice daily",
    "albuterol inhaler as needed", "structured physical therapy twice weekly",
    "sumatriptan 50 mg as needed", "ibuprofen 400 mg as needed",
    "omeprazole 20 mg each morning", "cognitive behavioral therapy for insomnia",
    "cetirizine 10 mg daily", "levothyroxine 75 mcg daily",
    "ferrous sulfate 325 mg daily", "sertraline 50 mg daily",
]

STATUSES = ["improving", "stable", "worsening", "resolved"]

CUE_PHRASES = {
    "improving": ["the condition is improving", "patient reports feeling better", "documented as improved"],
    "stable": ["the condition is unchanged", "clinically stable", "status remains stable"],
    "worsening": ["symptoms are worse", "the condition is deteriorating", "clinically worsening"],
    "resolved": ["the problem is resolved", "findings cleared", "condition resolved"],
}


def make_rid(seed, n):
    return "MRN-%d" % num(seed, "%d-rid" % n, 100000, 999999)


def t0(name, rid, visits, seed, n):
    lines = ["OUTPATIENT CHART - CONTINUITY SUMMARY", "Patient: %s" % name, "Chart ID: %s" % rid, ""]
    for i, vt in enumerate(visits, 1):
        lines.append("Encounter %d (%s):" % (i, vt["date"]))
        if pick([0, 1], seed, "%d-%d-order" % (n, i)) == 0:
            lines.append("  Condition documented: %s" % vt["condition"])
            lines.append("  Treatment provided: %s" % vt["treatment"])
        else:
            lines.append("  Treatment provided: %s" % vt["treatment"])
            lines.append("  Condition documented: %s" % vt["condition"])
        lines.append("  Progress note: %s." % vt["cue"])
        lines.append("")
    return "\n".join(lines).strip()


def t1(name, rid, visits, seed, n):
    out = ["FAMILY CLINIC - PROGRESS NOTES", "Record %s  |  %s" % (rid, name), ""]
    for vt in visits:
        out.append("Date of service %s" % vt["date"])
        out.append("Plan: %s." % vt["treatment"])
        out.append("Assessment: %s; %s." % (vt["condition"], vt["cue"]))
        out.append("")
    return "\n".join(out).strip()


def t2(name, rid, visits, seed, n):
    out = ["VISIT REGISTER (clinic data extract)",
           "Patient name: %s    Record: %s" % (name, rid),
           "service_date | condition | treatment | status"]
    for vt in visits:
        out.append("%s | %s | %s | %s" % (vt["date"], vt["condition"], vt["treatment"], vt["cue"]))
    return "\n".join(out)


def t3(name, rid, visits, seed, n):
    parts = ["%s (chart %s) has been followed in the outpatient clinic." % (name, rid)]
    for vt in visits:
        parts.append("On %s the team noted %s and recorded the plan as %s; %s."
                     % (vt["date"], vt["condition"], vt["treatment"], vt["cue"]))
    return " ".join(parts)


def t4(name, rid, visits, seed, n):
    out = ["CHART %s" % rid, "Patient name: %s" % name]
    for vt in visits:
        out.append("")
        out.append("[%s] SOAP note" % vt["date"])
        out.append("Assessment: %s - %s." % (vt["condition"], vt["cue"]))
        out.append("Plan: %s." % vt["treatment"])
    return "\n".join(out)


def t5(name, rid, visits, seed, n):
    out = ["Medical record for %s (ID %s)" % (name, rid), "",
           "date        | condition                  | treatment                   | status"]
    for vt in visits:
        out.append("%s | %s | %s | %s" % (vt["date"], vt["condition"], vt["treatment"], vt["cue"]))
    return "\n".join(out)


TEMPLATES = [t0, t1, t2, t3, t4, t5]


def build_row(seed, n, sample_no):
    offset = num(seed, "noff", 0, len(NAMES) - 1)
    name = NAMES[(n + offset) % len(NAMES)]
    rid = make_rid(seed, n)
    visit_count = num(seed, "%d-vc" % n, 2, 4)
    base = datetime.date(2022, 1, 1) + datetime.timedelta(days=num(seed, "%d-base" % n, 0, 600))
    visits = []
    d = base
    for v in range(visit_count):
        d = d + datetime.timedelta(days=num(seed, "%d-%d-dd" % (n, v), 7, 130))
        condition = pick(CONDITIONS, seed, "%d-%d-cond" % (n, v))
        treatment = pick(TREATMENTS, seed, "%d-%d-trt" % (n, v))
        if v == 0 and n < len(STATUSES):
            status = STATUSES[n % len(STATUSES)]
        else:
            status = pick(STATUSES, seed, "%d-%d-stat" % (n, v))
        cue = pick(CUE_PHRASES[status], seed, "%d-%d-cue" % (n, v))
        visits.append({
            "date": d.isoformat(),
            "condition": condition,
            "treatment": treatment,
            "status": status,
            "cue": cue,
        })
    tmpl = TEMPLATES[n % len(TEMPLATES)]
    text = tmpl(name, rid, visits, seed, n)
    facts = {
        "patient": {"name": name, "record_id": rid},
        "visits": [
            {"date": vt["date"], "condition": vt["condition"],
             "treatment": vt["treatment"], "status": vt["status"]}
            for vt in visits
        ],
    }
    row_id = "v-s0841-%02d-%s" % (n, H(seed, "%d-id" % n).hex()[:6])
    return {"id": row_id, "sample_no": sample_no, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10, dest="per_task")
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        row = build_row(args.seed, n, 841)
        norm = " ".join(row["input"].lower().split())
        k = 1
        while norm in seen:
            row["input"] = row["input"] + "\n(clerk addendum %d)" % k
            norm = " ".join(row["input"].lower().split())
            k += 1
        seen.add(norm)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
