#!/usr/bin/env python3
"""Validation cases for compiling and maintaining a patient's medical record."""

import argparse
import datetime
import hashlib
import json
import string
import sys

SAMPLE_NO = 841

FIRST = [
    "Elena", "Marcus", "Priya", "Jonah", "Camille", "Andre", "Ruth", "Mateo",
    "Helen", "Omar", "Claire", "Felix", "Naomi", "Victor", "Adele", "Simon",
    "Ingrid", "Paulo", "June", "Mina", "Caleb", "Wes",
]
LAST = [
    "Ortega", "Hale", "Okonkwo", "Berg", "Santos", "Nguyen", "Adler", "Brooks",
    "Ibarra", "Cho", "Patel", "Novak", "Brennan", "Duarte", "Keller", "Abbas",
    "Moreau", "Singh", "Vogel", "Trent", "Shah", "Pell",
]
DIAGNOSES = [
    "Type 2 diabetes mellitus",
    "Acute bronchitis",
    "Essential hypertension",
    "Community-acquired pneumonia",
    "Migraine without aura",
    "Iron deficiency anemia",
    "Mild persistent asthma",
    "Acute cystitis",
    "Hypothyroidism",
    "Osteoarthritis of the right knee",
    "Generalized anxiety disorder",
    "Low back strain",
    "Atopic dermatitis",
    "Vitamin D deficiency",
    "Acute sinusitis",
    "Allergic rhinitis",
]
TREATMENTS = [
    "Metformin 500 mg",
    "Lisinopril 20 mg",
    "Amoxicillin 500 mg",
    "Albuterol inhaler",
    "Levothyroxine 88 mcg",
    "Atorvastatin 40 mg",
    "Ibuprofen 400 mg",
    "Physical therapy session",
    "Wound care session",
    "Ceftriaxone 1 g",
    "Sertraline 50 mg",
    "Nitrofurantoin 100 mg",
    "Nutrition counseling",
    "Prednisone 20 mg",
    "Insulin glargine pen",
]
FACILITIES = [
    "North Bend Community Hospital",
    "Lakeshore Medical Center",
    "Cedar Parish Health System",
    "Westbrook Rehabilitation Hospital",
    "Harbor Light Physicians",
    "Sumner Pavilion",
    "Red Clay Memorial",
    "Pine Street Hospital",
    "Oak and Vine Medical Group",
    "Fairhaven General Hospital",
]
MESS = [
    "Dictation arrived late and the jacket was still open on the night desk.",
    "The sheets were out of order when the courier dropped the folder.",
    "The barcode was smudged, so the clerk retyped the header from the plate.",
    "Two blank sticky notes were pulled off before scanning.",
    "The back of the encounter slip is blank.",
    "The signature is illegible, so the header is the identity source.",
    "The carbon copy is faint along the left margin.",
    "The scanner cut off the footer; the header is intact.",
    "A loose slip had no name on it and was left out of the jacket.",
    "The folder tab is worn; the header below is the source.",
]
VISIT_PLAN = [
    ("office_visit", "office visit"),
    ("telehealth", "video visit"),
    ("inpatient", "admitted"),
    ("emergency", "emergency"),
    ("office_visit", "clinic visit"),
    ("telehealth", "telehealth"),
    ("inpatient", "inpatient"),
    ("emergency", "ED visit"),
    ("inpatient", "admitted"),
    ("office_visit", "office visit"),
]
STATUS_PLAN = [
    ["chronic"],
    ["ongoing", "resolved"],
    ["active", "long-standing", "resolved"],
    ["resolved"],
    ["active", "chronic"],
    ["long-standing", "ongoing", "resolved"],
    ["chronic", "active"],
    ["resolved", "long-standing"],
    ["ongoing"],
    ["active", "resolved", "chronic"],
]
TX_PLAN = [1, 2, 1, 3, 2, 1, 3, 2, 1, 2]
CUE_STATUS = {
    "active": "active",
    "ongoing": "active",
    "resolved": "resolved",
    "chronic": "chronic",
    "long-standing": "chronic",
}
VISIT_CUES = [
    "office visit", "clinic visit", "telehealth", "video visit",
    "inpatient", "admitted", "emergency", "ED visit",
]
STATUS_CUES = ["active", "ongoing", "resolved", "chronic", "long-standing"]
QTY_POOL = [
    0, 4, 6, 7, 8, 9, 11, 13, 15, 16, 17, 18, 19, 21, 23, 27, 29, 31, 33,
    37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97, 1200, 1500, 2400,
    3600, 4800,
]
SECTION_ORDER = [
    ("who", "when", "problem", "given"),
    ("when", "given", "problem", "who"),
    ("who", "problem", "when", "given"),
    ("given", "problem", "who", "when"),
    ("when", "who", "given", "problem"),
    ("problem", "given", "when", "who"),
    ("given", "when", "problem", "who"),
    ("who", "given", "when", "problem"),
    ("problem", "who", "given", "when"),
    ("when", "problem", "given", "who"),
]


def stream(seed, n):
    chunks = []
    counter = 0
    while len(chunks) < 4:
        token = f"{seed}-{n}" if counter == 0 else f"{seed}-{n}-{counter}"
        chunks.append(hashlib.sha256(token.encode()).digest())
        counter += 1
    return b"".join(chunks)


def queue_name(index):
    n = index + 1
    parts = []
    while n:
        n, rem = divmod(n - 1, 26)
        parts.append(string.ascii_lowercase[rem])
    return "".join(reversed(parts))


def boundary(ch):
    return not (ch.isascii() and ch.isalnum())


def stated(text, phrase):
    if not phrase.strip():
        return False
    start = 0
    size = len(phrase)
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before = at == 0 or boundary(text[at - 1])
        after = at + size == len(text) or boundary(text[at + size])
        if before and after:
            return True
        start = at + 1


def stated_any_case(text, phrase):
    return stated(text.lower(), phrase.lower())


def number_values(text):
    found = []
    i = 0
    while i < len(text):
        if text[i].isdigit() and (i == 0 or not text[i - 1].isdigit()) and not (i > 0 and text[i - 1] == "."):
            j = i
            raw = []
            while j < len(text) and text[j].isdigit():
                raw.append(text[j])
                j += 1
            while (
                j < len(text)
                and text[j] == ","
                and j + 3 < len(text)
                and text[j + 1:j + 4].isdigit()
                and (j + 4 == len(text) or not text[j + 4].isdigit())
            ):
                raw.append(text[j + 1:j + 4])
                j += 4
            if j < len(text) and text[j] == "." and j + 1 < len(text) and text[j + 1].isdigit():
                j += 1
                while j < len(text) and text[j].isdigit():
                    j += 1
                i = j
                continue
            found.append(int("".join(raw)))
            i = j
        else:
            i += 1
    return found


def show_qty(qty):
    if qty >= 1000:
        return f"{qty:,}"
    return str(qty)


def pick_unique(pool, start, count):
    chosen = []
    step = 0
    while len(chosen) < count:
        item = pool[(start + step) % len(pool)]
        if item not in chosen:
            chosen.append(item)
        step += 1
        if step > len(pool) + count:
            raise RuntimeError("pool exhausted")
    return chosen


def make_name(index, buf):
    first = FIRST[(buf[0] + index) % len(FIRST)]
    last = LAST[(buf[1] + index * 3) % len(LAST)]
    style = index % 7
    if style == 3:
        other = FIRST[(buf[2] + index + 1) % len(FIRST)]
        if other == first:
            other = FIRST[(buf[2] + index + 2) % len(FIRST)]
        return f"{first}-{other} {last}"
    if style == 5:
        return f"{first} Lee {last}"
    if style == 6:
        return f"{last}, {first}"
    return f"{first} {last}"


def make_mrn(index, buf):
    number = 10000 + (buf[4] * 256 + buf[5] + index * 17) % 50000
    kind = index % 5
    if kind == 0:
        return f"MR-{number}"
    if kind == 1:
        return f"HMR-{number}"
    if kind == 2:
        return f"RN{number}"
    if kind == 3:
        return f"CHART-{number}"
    return f"E{number}"


def make_date(index, buf):
    year = 2024 + (buf[6] + index) % 3
    month = 1 + (buf[7] + index) % 12
    day = 1 + (buf[8] + index * 2) % 28
    return datetime.date(year, month, day).isoformat()


def pick_qtys(buf, count, forbidden, index):
    forced = {0: 0, 3: 1200, 6: 2400, 8: 3600}.get(index % 10)
    chosen = []
    if forced is not None and forced not in forbidden:
        chosen.append(forced)
    start = buf[12]
    step = 0
    while len(chosen) < count:
        qty = QTY_POOL[(start + step) % len(QTY_POOL)]
        step += 1
        if qty in forbidden or qty in chosen:
            if step > len(QTY_POOL) * 3:
                raise RuntimeError("no quantity available")
            continue
        chosen.append(qty)
    return chosen


def problem_lines(diags, kind):
    lines = []
    for number, item in enumerate(diags, 1):
        desc, cue = item["description"], item["cue"]
        if kind == 0:
            lines.append(f"  {number}) {desc}")
            lines.append(f"     course: {cue}")
        elif kind == 1:
            lines.append(f"  {cue} -- {desc}")
        elif kind == 2:
            lines.append(f"  cond|{desc}|{cue}")
        elif kind == 3:
            lines.append(f"  {desc}")
            lines.append(f"     marked {cue}")
        elif kind == 4:
            lines.append(f"  [{cue}] {desc}")
        elif kind == 5:
            lines.append(f"  Item: {desc}")
            lines.append(f"  Wording: {cue}")
        elif kind == 6:
            lines.append(f"  * {desc} ({cue})")
        elif kind == 7:
            lines.append(f"  {desc} // {cue}")
        elif kind == 8:
            lines.append(f"  {desc}    {cue}")
        else:
            lines.append(f"  {cue} / {desc}")
    return "\n".join(lines)


def given_lines(treats, kind):
    lines = []
    for item in treats:
        name, shown = item["treatment"], item["shown"]
        if kind == 0:
            lines.append(f"  {name}")
            lines.append(f"     administrations charted: {shown}")
        elif kind == 1:
            lines.append(f"  {shown} administrations charted for {name}")
        elif kind == 2:
            lines.append(f"  drug|{name}|{shown}")
        elif kind == 3:
            lines.append(f"  {name} .... charted {shown}")
        elif kind == 4:
            lines.append(f"  count {shown} for {name}")
        elif kind == 5:
            lines.append(f"  Charted {shown}; order written as {name}")
        elif kind == 6:
            lines.append(f"  - {name} -> {shown}")
        elif kind == 7:
            lines.append(f"  {name} :: charted {shown}")
        elif kind == 8:
            lines.append(f"  {shown} | {name}")
        else:
            lines.append(f"  cell count {shown}")
            lines.append(f"  cell order {name}")
    return "\n".join(lines)


def who_block(ctx, kind):
    name, mrn = ctx["name"], ctx["mrn"]
    if kind % 3 == 0:
        return f"Medical record number: {mrn}\nPatient name: {name}"
    if kind % 3 == 1:
        return f"Chart to file: {mrn}\nName printed on the plate: {name}"
    return f"Source record {mrn}\nPerson on the record: {name}"


def when_block(ctx, kind):
    if kind % 3 == 0:
        return f"Date of service: {ctx['date']}\nCare setting on the slip: {ctx['cue']}"
    if kind % 3 == 1:
        return f"Service date {ctx['date']}\nMarked on the encounter line as {ctx['cue']}"
    return f"Calendar day {ctx['date']}\nPlacement: {ctx['cue']}"


def header(kind, ctx):
    q = ctx["queue"]
    facility = ctx["facility"]
    mess = ctx["mess"]
    heads = [
        (
            f"{facility}\nHealth Information Management, work queue {q}\n"
            "Jacket purpose: compile the patient's medical record.\n"
            "Document condition and treatment for care improvement efforts.\n"
            f"{mess}\n"
            "The night clerk assembles one permanent medical record from the sheets below."
        ),
        (
            f"{facility}\nHealth Information Management, work queue {q}\n"
            "Memorandum: maintain the patient's medical record after late dictation.\n"
            "Document condition and treatment on the addendum.\n"
            f"{mess}"
        ),
        (
            f"{facility}\nResearch file room, work queue {q}\n"
            "Request: provide data for research.\n"
            "Document condition and treatment on the abstract.\n"
            f"{mess}"
        ),
        (
            f"{facility}\nUtilization review, work queue {q}\n"
            "Worksheet for cost control.\n"
            "Document condition and treatment before the stay is billed.\n"
            f"{mess}"
        ),
        (
            f"{facility}\nQuality registry, work queue {q}\n"
            "Abstract for care improvement efforts.\n"
            "Document condition and treatment for the registry.\n"
            f"{mess}"
        ),
        (
            f"{facility}\nRelease desk, work queue {q}\n"
            "Compile the patient's medical record and provide data for research.\n"
            "Document condition and treatment in the extract.\n"
            f"{mess}"
        ),
        (
            f"{facility}\nChart completion, work queue {q}\n"
            "Maintain the patient's medical record and provide data for cost control.\n"
            "Document condition and treatment before the bill drops.\n"
            f"{mess}"
        ),
        (
            f"{facility}\nPacket desk, work queue {q}\n"
            "Compile the patient's medical record and provide data for care improvement efforts.\n"
            "Document condition and treatment from the clipped sheets.\n"
            f"{mess}"
        ),
        (
            f"{facility}\nStay file, work queue {q}\n"
            "Maintain the patient's medical record.\n"
            "Provide data for research and for cost control.\n"
            "Document condition and treatment.\n"
            f"{mess}"
        ),
        (
            f"{facility}\nCoding schedule, work queue {q}\n"
            "Compile the patient's medical record.\n"
            "Provide data for research and care improvement efforts.\n"
            "Document condition and treatment in the cells below.\n"
            f"{mess}"
        ),
    ]
    return heads[kind]


def footer(kind, ctx):
    q = ctx["queue"]
    lines = [
        f"Assembly clerk, queue {q}: file the compiled jacket in the permanent medical record.",
        f"Do not open a second chart. Queue {q} only maintains the existing medical record.",
        f"Send the abstract to the research file. Queue {q} keeps the named medical record as the source.",
        f"Reviewer desk, queue {q}: retain this cost control worksheet with the medical record.",
        f"The registry, queue {q}, uses this abstract for care improvement efforts. The medical record stays in the department.",
        f"Release only this extract to the research file. Queue {q} holds the medical record.",
        f"Analyst queue {q}: return the maintained chart to the floor file after cost control.",
        f"Scanner queue {q}: keep this jacket whole for care improvement efforts and the medical record.",
        f"Supervisor queue {q}: file the abstract for research, cost control, and the medical record.",
        f"Coder queue {q}: transfer the cells into the medical record and the research extract.",
    ]
    return lines[kind]


def render(kind, ctx, diags, treats):
    blocks = {
        "who": "IDENTITY\n" + who_block(ctx, kind),
        "when": "ENCOUNTER\n" + when_block(ctx, kind),
        "problem": "CONDITIONS\n" + problem_lines(diags, kind),
        "given": "TREATMENTS GIVEN\n" + given_lines(treats, kind),
    }
    parts = [header(kind, ctx), ""]
    for key in SECTION_ORDER[kind]:
        parts.append(blocks[key])
        parts.append("")
    parts.append(footer(kind, ctx))
    return "\n".join(parts)


def build(seed, index):
    buf = stream(seed, index)
    kind = index % 10
    name = make_name(index, buf)
    mrn = make_mrn(index, buf)
    date = make_date(index, buf)
    visit_type, cue = VISIT_PLAN[kind]
    status_cues = STATUS_PLAN[kind]
    descriptions = pick_unique(DIAGNOSES, buf[9] + index, len(status_cues))
    diags = []
    for desc, status_cue in zip(descriptions, status_cues):
        diags.append({
            "description": desc,
            "status": CUE_STATUS[status_cue],
            "cue": status_cue,
        })
    names = pick_unique(TREATMENTS, buf[10] + index * 5, TX_PLAN[kind])
    blob = " ".join([name, mrn, date, *descriptions, *names])
    forbidden = set(number_values(blob))
    quantities = pick_qtys(buf, len(names), forbidden, index)
    treats = []
    for treatment, qty in zip(names, quantities):
        treats.append({"treatment": treatment, "quantity": qty, "shown": show_qty(qty)})
    ctx = {
        "name": name,
        "mrn": mrn,
        "date": date,
        "cue": cue,
        "queue": queue_name(index),
        "facility": FACILITIES[kind],
        "mess": MESS[kind],
    }
    facts = {
        "patient": {"record_number": mrn, "full_name": name},
        "encounter": {"visit_date": date, "visit_type": visit_type},
        "diagnoses": [{"description": item["description"], "status": item["status"]} for item in diags],
        "treatments": [{"treatment": item["treatment"], "quantity": item["quantity"]} for item in treats],
    }
    tag = hashlib.sha256(f"{seed}-{index}".encode()).hexdigest()[:4]
    row = {
        "id": f"v-t841-{index:02d}-{tag}",
        "sample_no": SAMPLE_NO,
        "input": render(kind, ctx, diags, treats),
        "facts": facts,
    }
    return row, cue, [item["cue"] for item in diags]


def input_template(text):
    chars = []
    i = 0
    while i < len(text):
        if text[i].isdigit():
            chars.append("0")
            while i < len(text) and text[i].isdigit():
                i += 1
        elif text[i].isspace():
            chars.append(" ")
            while i < len(text) and text[i].isspace():
                i += 1
        else:
            chars.append(text[i])
            i += 1
    return "".join(chars)


def normalized(text):
    return " ".join(text.lower().split())


def id_ok(value):
    if not value.startswith("v-"):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    return all(ch.isascii() and (ch.isalnum() or ch == "-") for ch in rest)


def leak_phrases(text, allowed):
    allowed_l = {item.lower() for item in allowed}
    leaked = []
    for phrase in VISIT_CUES + STATUS_CUES:
        if phrase.lower() in allowed_l:
            continue
        if stated_any_case(text, phrase):
            leaked.append(phrase)
    return leaked


def audit(rows, extras):
    if not rows:
        return ""
    seen_ids = set()
    seen_inputs = set()
    templates = []
    visits = set()
    statuses = set()
    for row, (cue, status_cues) in zip(rows, extras):
        if set(row) != {"id", "sample_no", "input", "facts"}:
            return "keys"
        if not id_ok(row["id"]) or row["id"] in seen_ids:
            return "id " + row["id"]
        seen_ids.add(row["id"])
        if row["sample_no"] != SAMPLE_NO:
            return "sample"
        text = row["input"]
        folded = normalized(text)
        if folded in seen_inputs:
            return "dup input"
        seen_inputs.add(folded)
        facts = row["facts"]
        patient = facts["patient"]
        encounter = facts["encounter"]
        if not stated(text, patient["record_number"]) or not stated(text, patient["full_name"]):
            return "patient"
        if not stated(text, encounter["visit_date"]) or not stated_any_case(text, cue):
            return "encounter"
        if not patient["record_number"].strip() or not patient["full_name"].strip():
            return "blank string"
        leaked = leak_phrases(text, [cue, *status_cues])
        if leaked:
            return "leak " + ",".join(leaked)
        for item, status_cue in zip(facts["diagnoses"], status_cues):
            if not stated(text, item["description"]) or not stated_any_case(text, status_cue):
                return "dx"
            if not item["description"].strip():
                return "blank dx"
            statuses.add(item["status"])
        values = number_values(text)
        for item in facts["treatments"]:
            if not stated(text, item["treatment"]):
                return "tx"
            if not item["treatment"].strip():
                return "blank tx"
            if item["quantity"] not in values or show_qty(item["quantity"]) not in text:
                return "qty"
        visits.add(encounter["visit_type"])
        templates.append(input_template(text))
    if len(rows) >= 2:
        if len(visits) < 2 or len(statuses) < 2:
            return "enum variety"
        counts = {}
        for item in templates:
            counts[item] = counts.get(item, 0) + 1
        if max(counts.values()) > len(rows) // 2:
            return "template variety"
    return ""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 0:
        sys.exit(2)
    rows = []
    extras = []
    for index in range(args.per_task):
        row, cue, status_cues = build(args.seed, index)
        rows.append(row)
        extras.append((cue, status_cues))
    problem = audit(rows, extras)
    if problem:
        sys.stderr.write(problem + "\n")
        sys.exit(1)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
