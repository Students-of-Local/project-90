import argparse
import hashlib
import json

UNITS = [
    ("Animal Care Unit A", "Unit A", "AA"),
    ("Animal Care Unit B", "Unit B", "AB"),
    ("Research Colony North", "North Colony", "RN"),
    ("Research Colony South", "South Colony", "RS"),
]
SPECIES = ["mouse", "rat", "rabbit", "guinea pig", "ferret", "dog", "cat", "hamster", "gerbil"]
TECHS = ["RJ", "MK", "LT", "AB", "CW", "DP", "NS", "HV"]
CLERKS = ["Dana Whitfield", "Omar Reyes", "Priya Nandakumar", "Tessa Lindqvist", "Marcus Odell", "Hana Brightwater"]


def H(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(lst, seed, n, k):
    return lst[H(seed, n, k) % len(lst)]


def make_counts(seed, n):
    total = 3 + H(seed, n, 1) % 28
    mode = (n + seed) % 5
    if mode == 0:
        missing = 0
    elif mode == 1:
        missing = total
    else:
        missing = 1 + H(seed, n, 2) % max(1, total - 1)
        if missing > total:
            missing = total
    return total, total - missing, missing


def make_rows(seed, n, prefix, total, missing):
    base = 100 + H(seed, n, 3) % 400
    order = sorted(range(total), key=lambda i: H(seed, n, 100 + i))
    bad = set(order[:missing])
    rows = []
    for i in range(total):
        rows.append({
            "no": i + 1,
            "id": f"{prefix}-{base + i * 3}",
            "species": SPECIES[H(seed, n, 200 + i) % len(SPECIES)],
            "room": f"R{1 + H(seed, n, 300 + i) % 9}",
            "status": "unsigned" if i in bad else "filed",
            "tech": "--" if i in bad else TECHS[H(seed, n, 400 + i) % len(TECHS)],
        })
    return rows


def date_str(seed, n):
    return f"2024-{1 + H(seed, n, 5) % 12:02d}-{1 + H(seed, n, 6) % 28:02d}"


def table_text(seed, n, full, cue, rows, t, f, m, d):
    ordering = H(seed, n, 7) % 2
    if ordering == 0:
        cols = ["No", "ID", "Species", "Room", "Status", "Tech"]
    else:
        cols = ["ID", "Species", "Status", "Tech", "Room"]
    lines = []
    v = H(seed, n, 8) % 3
    if v == 0:
        lines.append(f"{full} - animal care register")
        lines.append(f"Printed {d}; floor name: {cue}")
    elif v == 1:
        lines.append(f"Printed {d} for the weekly binder check")
        lines.append(f"REGISTER: {full} (known on the floor as {cue})")
    else:
        lines.append(f"Care record register, {cue} / {full}, as of {d}")
    lines.append(" | ".join(cols))
    for r in rows:
        m_ = {"No": str(r["no"]), "ID": r["id"], "Species": r["species"],
              "Room": r["room"], "Status": r["status"], "Tech": r["tech"]}
        lines.append(" | ".join(m_[c] for c in cols))
    foot = [
        f"Register total: {t} animal rows; {f} filed; {m} unsigned.",
        f"Tally by clerk: qty animals {t}, filed {f}, missing signature {m}.",
        f"Count check - animals listed: {t}. Care records filed: {f}. Care records unsigned: {m}.",
    ]
    lines.append(pick(foot, seed, n, 9))
    lines.append(pick([
        "Please write the short report for the binder and give the tallies.",
        "Need the one-sentence report and the clerical tallies for the audit file.",
        "Write up the report status for this sheet.",
    ], seed, n, 10))
    return "\n".join(lines)


def prose_text(seed, n, full, cue, rows, t, f, m, d):
    ids = ", ".join(r["id"] for r in rows[:3])
    clerk = pick(CLERKS, seed, n, 11)
    tech = pick(TECHS, seed, n, 12)
    k = H(seed, n, 13) % 5
    if k == 0:
        return (f"{full} log, {d}. {clerk} went through the register at the end of the shift (the {cue} binder, "
                f"first entries {ids}). The sheet carries {t} animal lines, {f} of them stamped filed and {m} still unsigned. "
                f"Tech {tech} will chase the missing signatures. Please write the short report and the tallies.")
    if k == 1:
        return (f"Note from {clerk} on {d}: while checking the {cue} paperwork ({full}) I counted {t} animals in the register, "
                f"starting with {ids}. {f} care records are filed and {m} are missing a signature. "
                f"Draft the report for the supervisor and record the clerical counts.")
    if k == 2:
        return (f"The {cue} register for {full} was reviewed on {d}. Entries such as {ids} were checked by {tech}. "
                f"Head count came to {t}; {f} care records are in the filing cabinet and {m} are unsigned. "
                f"Write the report and summarise the counts.")
    if k == 3:
        return (f"{full}: end-of-week clerical review, {d}. By {clerk}'s count the register lists {t} animals "
                f"(ids from {ids}), of which {f} records are marked filed and {m} marked unsigned. "
                f"This is the {cue} sheet; prepare the report and tallies for the file.")
    return (f"Hi, this is {clerk} at {cue}. Our register ({full}) dated {d} has {t} animal rows, e.g. {ids}. "
            f"Records filed: {f}. Records with no tech signature: {m}. Could you write the short report "
            f"and return the tallies?")


def packet_text(seed, n, full, cue, rows, t, f, m, d):
    clerk = pick(CLERKS, seed, n, 14)
    parts = []
    parts.append(f"--- Document 1: cover memo ---\nTo: records office. From: {clerk}. Date: {d}.\n"
                 f"Re: weekly register for {full} ({cue}). Please write the short report and the tallies.")
    lines = [f"--- Document 2: register extract ---"]
    for r in rows:
        lines.append(f"{r['id']}; {r['species']}; room {r['room']}; record {r['status']}; tech {r['tech']}")
    parts.append("\n".join(lines))
    notes = [
        f"Filing clerk note: {t} animal rows on the register, {f} records filed, {m} records unsigned.",
        f"Filing clerk note: animals listed {t}; filed {f}; missing signature {m}.",
        f"Filing clerk note: I count {t} animals. {f} are filed. {m} still need a signature.",
    ]
    parts.append("--- Document 3: filing slip ---\n" + pick(notes, seed, n, 15) + f"\nSlip dated {d}.")
    return "\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        full, cue, prefix = UNITS[(n + a.seed) % 4]
        t, f, m = make_counts(a.seed, n)
        rows = make_rows(a.seed, n, prefix, t, m)
        d = date_str(a.seed, n)
        layout = (n + H(a.seed, 0, 50)) % 3
        if layout == 0:
            text = table_text(a.seed, n, full, cue, rows, t, f, m, d)
        elif layout == 1:
            text = prose_text(a.seed, n, full, cue, rows, t, f, m, d)
        else:
            text = packet_text(a.seed, n, full, cue, rows, t, f, m, d)
        key = " ".join(text.lower().split())
        if key in seen:
            text += f"\nRef {n}"
        seen.add(key)
        row = {
            "id": f"d-s{a.seed}-t865-{n:02d}",
            "sample_no": 865,
            "input": text,
            "facts": {
                "unit": full,
                "total_animals": t,
                "records_filed": f,
                "records_missing_signature": m,
            },
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
