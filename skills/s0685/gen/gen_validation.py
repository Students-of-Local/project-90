import argparse
import hashlib
import json
import sys

NAMES = [
    "Mia Calder Ross", "Daniel Okoro Reyes", "Ava Lin Castellano",
    "Noah Bergstrom Hale", "Sofia Marchetti Quinn", "Elias Nakamura Frost",
    "Priya Raman Whitlock", "Mateo Alvarez Finch", "Hana Kobayashi Reed",
    "Omar Haddad Sinclair", "Lucia Ferreira Moss", "Kai Lindqvist Barrow",
    "Amara Nwosu Delgado", "Theo Papadakis Wynn", "Isabel Moreau Kline",
    "Ravi Chandra Ellison", "Freya Olsen Marsh", "Diego Salazar Voss",
    "Mei Tan Calloway", "Jonas Weber Ashby", "Nadia Petrova Lang",
    "Samuel Adeyemi Cross", "Clara Dubois Hart", "Yusuf Demir Lowell",
    "Anika Sharma Beck", "Lucas Meyer Farrow", "Zara Ahmed Sloane",
    "Felix Braun Mercer", "Ivy Chen Holloway", "Oscar Ruiz Bennett"
]

ITEMS = [
    "Immunization Record", "Attendance Register", "Parent Contact Form",
    "Health Screening Form", "Enrollment Form", "Report Card Copy",
    "Emergency Contact Sheet", "Medication Authorization",
    "Academic Progress Note", "Discipline Referral",
    "Special Services Plan", "Transportation Request",
    "Library Loan Log", "Field Trip Permission",
    "Vision Screening Result", "Hearing Screening Result",
    "Counselor Visit Summary", "Tutoring Attendance Sheet",
    "Grade Change Request", "Withdrawal Form"
]

AUTH = ["law", "district_policy", "regulation"]
AUTH_CUES = {
    "law": ["state law", "federal law", "required by law"],
    "district_policy": ["district policy"],
    "regulation": ["administrative regulation"]
}
SRC = ["matches_source", "mismatch"]
SRC_CUES = {
    "matches_source": ["matches source document", "verified against source"],
    "mismatch": ["does not match source", "discrepancy found"]
}

def dig(seed, n, salt):
    return hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()

def cue_for(d, j, mapping, value):
    opts = mapping[value]
    return opts[d[10 + j] % len(opts)]

def render(t, facts, d):
    name = facts["student_name"]
    recs = facts["records"]
    lines = []
    if t == 0:
        lines.append(f"DISTRICT RECORDS AUDIT — {name}")
        lines.append("Prepared by Office of Student Services")
        lines.append("")
        lines.append("| Record Item | Authority | Entries Required | Entries On File | Source Verification |")
        lines.append("|---|---|---|---|---|")
        for j, r in enumerate(recs):
            ac = cue_for(d, j, AUTH_CUES, r["authority"])
            sc = cue_for(d, j, SRC_CUES, r["source_check"])
            lines.append(f"| {r['item']} | {ac} | {r['entries_required']} | {r['entries_on_file']} | {sc} |")
    elif t == 1:
        lines.append("MEMORANDUM")
        lines.append("To: Records Compliance Unit")
        lines.append(f"Re: Student file audit for {name}")
        lines.append("")
        lines.append("The following record items were reviewed:")
        for j, r in enumerate(recs):
            ac = cue_for(d, j, AUTH_CUES, r["authority"])
            sc = cue_for(d, j, SRC_CUES, r["source_check"])
            lines.append(f"- {r['item']}: required under {ac}; {r['entries_required']} entries required, {r['entries_on_file']} on file; {sc}.")
    elif t == 2:
        lines.append("student_name,item,authority,entries_required,entries_on_file,source_check")
        for j, r in enumerate(recs):
            ac = cue_for(d, j, AUTH_CUES, r["authority"])
            sc = cue_for(d, j, SRC_CUES, r["source_check"])
            lines.append(f"{name},{r['item']},{ac},{r['entries_required']},{r['entries_on_file']},{sc}")
    elif t == 3:
        lines.append("STUDENT RECORDS COMPLIANCE FORM")
        lines.append(f"Student Name: {name}")
        lines.append("")
        for j, r in enumerate(recs):
            ac = cue_for(d, j, AUTH_CUES, r["authority"])
            sc = cue_for(d, j, SRC_CUES, r["source_check"])
            lines.append(f"Section {chr(65+j)}")
            lines.append(f"Item: {r['item']}")
            lines.append(f"Governing authority: {ac}")
            lines.append(f"Required entries: {r['entries_required']}")
            lines.append(f"Entries on file: {r['entries_on_file']}")
            lines.append(f"Source check: {sc}")
            lines.append("")
    elif t == 4:
        lines.append("RECORDS AUDIT LEDGER")
        lines.append(f"File: {name}")
        lines.append("")
        lines.append("Ref | Item | Basis | Req | File | Check")
        for j, r in enumerate(recs):
            ac = cue_for(d, j, AUTH_CUES, r["authority"])
            sc = cue_for(d, j, SRC_CUES, r["source_check"])
            lines.append(f"R{j+1} | {r['item']} | {ac} | {r['entries_required']} | {r['entries_on_file']} | {sc}")
    elif t == 5:
        lines.append(f"AUDIT CHECKLIST — {name}")
        for j, r in enumerate(recs):
            ac = cue_for(d, j, AUTH_CUES, r["authority"])
            sc = cue_for(d, j, SRC_CUES, r["source_check"])
            lines.append(f"[ ] {r['item']} — {ac} — need {r['entries_required']}, have {r['entries_on_file']} — {sc}")
    elif t == 6:
        lines.append(f"Audit notes for {name}.")
        lines.append("")
        for j, r in enumerate(recs):
            ac = cue_for(d, j, AUTH_CUES, r["authority"])
            sc = cue_for(d, j, SRC_CUES, r["source_check"])
            prefix = "First," if j == 0 else ("Next," if j == 1 else "Finally,")
            lines.append(f"{prefix} the {r['item']} was examined. It is required by {ac}. The requirement calls for {r['entries_required']} entries; the file contains {r['entries_on_file']}. {sc}.")
    elif t == 7:
        lines.append(f"Student: {name}")
        lines.append("Record Item / Requirement")
        for j, r in enumerate(recs):
            ac = cue_for(d, j, AUTH_CUES, r["authority"])
            sc = cue_for(d, j, SRC_CUES, r["source_check"])
            lines.append(f"{r['item']} | {ac} | {r['entries_required']} required | {r['entries_on_file']} on file | {sc}")
    elif t == 8:
        lines.append("REGISTER OF STUDENT RECORDS")
        lines.append(f"Name: {name}")
        lines.append("No.  Item  Authority  Required  On File  Source")
        for j, r in enumerate(recs):
            ac = cue_for(d, j, AUTH_CUES, r["authority"])
            sc = cue_for(d, j, SRC_CUES, r["source_check"])
            lines.append(f"{j+1}  {r['item']}  {ac}  {r['entries_required']}  {r['entries_on_file']}  {sc}")
    else:
        lines.append("SUMMARY AUDIT SHEET")
        lines.append(f"Student: {name}")
        for j, r in enumerate(recs):
            ac = cue_for(d, j, AUTH_CUES, r["authority"])
            sc = cue_for(d, j, SRC_CUES, r["source_check"])
            lines.append(f"{r['item']}: {ac}, {r['entries_required']} required, {r['entries_on_file']} on file, {sc}.")
    return "\n".join(lines)

def make_row(seed, i):
    d = dig(seed, i, "row")
    name = NAMES[d[0] % len(NAMES)]
    nrec = 2 + (d[1] % 3)
    records = []
    used = set()
    for j in range(nrec):
        idx = (d[2 + j] + i * 5 + j * 7) % len(ITEMS)
        while ITEMS[idx] in used:
            idx = (idx + 1) % len(ITEMS)
        used.add(ITEMS[idx])
        item = ITEMS[idx]
        auth = AUTH[(d[3 + j] + i + j) % 3]
        req = 1 + (d[4 + j] % 180)
        onfile = d[5 + j] % (req + 1)
        if d[6 + j] % 5 == 0:
            onfile = 0
        src = SRC[(d[7 + j] + i + j) % 2]
        records.append({
            "item": item,
            "authority": auth,
            "entries_required": req,
            "entries_on_file": onfile,
            "source_check": src
        })
    facts = {"student_name": name, "records": records}
    t = (i + d[8]) % 10
    inp = render(t, facts, d)
    return inp, facts

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    n = args.per_task
    sample_no = 685
    for i in range(n):
        inp, facts = make_row(args.seed, i)
        row = {
            "id": f"v-s0685-{i:02d}",
            "sample_no": sample_no,
            "input": inp,
            "facts": facts
        }
        print(json.dumps(row, ensure_ascii=False))

if __name__ == "__main__":
    main()
