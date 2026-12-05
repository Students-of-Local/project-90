import argparse
import hashlib
import json

UNITS = (
    ("Animal Care Unit A", "Unit A"),
    ("Animal Care Unit B", "Unit B"),
    ("Research Colony North", "North Colony"),
    ("Research Colony South", "South Colony"),
)
SPECIES = ("mice", "rats", "zebrafish", "rabbits", "guinea pigs", "hamsters")
CLERKS = (
    "Elena Voss",
    "Chris Pell",
    "Samir Qureshi",
    "June Harlow",
    "Noah Peck",
    "Ruth Keene",
    "Imani Brooks",
    "Paul Estevez",
)
SHIFTS = ("overnight", "morning", "afternoon", "weekend")
RACKS = ("east rack", "west rack", "iso cubicle", "quarantine bay", "procedure alcove")
SAMPLE_NO = 865


def draw(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return [int.from_bytes(digest[i : i + 4], "big") for i in range(0, 32, 4)]


def fmt(n, commas):
    if commas and n >= 1000:
        text = str(n)
        parts = []
        while text:
            parts.append(text[-3:])
            text = text[:-3]
        return ",".join(reversed(parts))
    return str(n)


def letters(n):
    alphabet = "abcdefghijklmnopqrstuvwxyz"
    value = n + 1
    out = []
    while value:
        value, rem = divmod(value - 1, 26)
        out.append(alphabet[rem])
    return "".join(reversed(out))


def counts(kind, h1, h2):
    commas = False
    if kind == 0:
        total = 4 + (h1 % 9)
        filed, missing = total, 0
    elif kind == 1:
        total = 5 + (h1 % 8)
        filed, missing = 0, total
    elif kind == 2:
        missing = 1 + (h2 % 3)
        filed = 2 + (h1 % 4)
        if filed == missing:
            filed += 1
        total = filed + missing + 1 + (h2 % 3)
    elif kind == 3:
        commas = True
        missing = 3 + (h2 % 30)
        filed = 1200 + (h1 % 5000)
        total = filed + missing
    elif kind == 4:
        total = filed = missing = 0
    elif kind == 5:
        total, filed, missing = 1, 0, 1
    elif kind == 6:
        filed = 3 + (h1 % 5)
        missing = 2 + (h2 % 4)
        if filed == missing:
            filed += 1
        total = filed + missing + 2 + (h1 % 4)
    elif kind == 7:
        total = 6 + (h1 % 15)
        filed, missing = total, 0
    elif kind == 8:
        filed = 1 + (h2 % 3)
        missing = 12 + (h1 % 10)
        total = filed + missing
    else:
        filed = 4 + (h1 % 6)
        missing = 1 + (h2 % 3)
        total = filed + missing
    return total, filed, missing, commas


def make_ctx(seed, n):
    picked = draw(seed, n)
    total, filed, missing, commas = counts(n % 10, picked[4], picked[5])
    offset = draw(seed, 0)[6] % 4
    full, cue = UNITS[(offset + n) % 4]
    return {
        "full": full,
        "cue": cue,
        "ts": fmt(total, commas),
        "fs": fmt(filed, commas),
        "ms": fmt(missing, commas),
        "total": total,
        "filed": filed,
        "missing": missing,
        "clerk": CLERKS[picked[1] % len(CLERKS)],
        "species": SPECIES[picked[0] % len(SPECIES)],
        "shift": SHIFTS[picked[2] % len(SHIFTS)],
        "rack": RACKS[picked[3] % len(RACKS)],
        "code": letters(n),
    }


def doc_report_spill(c):
    return f"""Report packet for the {c["shift"]} shift
Register header
{c["full"]}
Badge short name
{c["cue"]}
Batch letters {c["code"]}

Duty on this packet: write reports.
{c["clerk"]} walked the {c["rack"]} and drafted the report from the cage cards. The morning pencil column is void after a spill; use the ink figures. The hold tray had nothing in it.

Ink on the rack sheet reads {c["ts"]} animal rows for the {c["species"]} group, counted twice before typing.
Ink in the cabinet column reads {c["fs"]} records marked filed.
Ink in the hold column reads {c["ms"]} records marked unsigned.

Feed cups were topped up and the light timer stayed on the usual cycle. The written report should follow the ink figures, not the void pencil column.
"""


def doc_report_smudge(c):
    return f"""From {c["clerk"]}
Subject: notes for the report desk
Register header
{c["full"]}
Note short name
{c["cue"]}
Batch letters {c["code"]}

Duty on this packet: write reports before the {c["shift"]} handoff.
These notes come from the {c["rack"]}. Ignore the smudged margin; a glove dragged across it. No card in the cabinet received a stamp.

I clipped {c["ms"]} records marked unsigned and left the clip in the hold tray.
I counted {c["ts"]} animal rows on the {c["species"]} side of the rack sheet.
I stamped {c["fs"]} records marked filed and the stamp pad was dry afterward.

Nothing else on the {c["shift"]} board belongs in the report.
"""


def doc_report_chalk(c):
    return f"""Whiteboard transcription
{c["clerk"]} copied the {c["shift"]} board in the {c["rack"]}. A corner of the board was wiped; the remaining chalk is what the report uses.

Duty on this packet: write reports off the board before it is erased.
Register header
{c["full"]}
Chalk short name
{c["cue"]}
Batch letters {c["code"]}

Filed chalk mark -> {c["fs"]} records marked filed were still listed when the photo was taken
Unsigned chalk mark -> {c["ms"]} records marked unsigned were still listed when the photo was taken
Census chalk mark -> {c["ts"]} animal rows were still listed for the {c["species"]} group

Some cards are still in progress and are neither filed nor unsigned, so these chalk marks are not a full split of the census. The photo is the source for the written report. Do not revive the wiped corner.
"""


def doc_report_torn(c):
    return f"""Supervisor memo
Register header
{c["full"]}
Grid short name
{c["cue"]}
Batch letters {c["code"]}

Duty on this packet: write reports for a large {c["species"]} room on the {c["shift"]} shift.
{c["clerk"]} attached the grid from the {c["rack"]}. One column header was torn off; the figures are intact.

Torn grid, unsigned row, copied {c["ms"]} records marked unsigned from the sheet that lost a corner.
Torn grid, filed row, copied {c["fs"]} records marked filed from the sheet that lost a corner.
Torn grid, census row, copied {c["ts"]} animal rows from the sheet that lost a corner.

Type the report from the three torn-grid rows only.
"""


def doc_research_notebook(c):
    return f"""Colony notebook page
Duty on this page: maintain research information for an empty {c["species"]} room.
{c["clerk"]} opened a fresh page during the {c["shift"]} check of the {c["rack"]}. The room is between studies, so each line below is a zero on purpose and not a skipped blank.

Register header
{c["full"]}
Spine short name
{c["cue"]}
Batch letters {c["code"]}

Notebook line beside the rack map lists {c["ts"]} animal rows in that empty room.
Notebook line beside the archive tab lists {c["fs"]} records marked filed in that empty room.
Notebook line beside the exception tab lists {c["ms"]} records marked unsigned in that empty room.

Maintaining the research information means keeping this empty page in the book.
"""


def doc_research_codebook(c):
    return f"""Colony data file and codebook
Register header
{c["full"]}
File short name
{c["cue"]}
Batch letters {c["code"]}

Duty on this file: maintain research information for the {c["species"]} cohort.
{c["clerk"]} saved the file after the {c["shift"]} check at the {c["rack"]}. A spilled line above the codebook was struck through and is not data.

Codebook: the data line holds three integers separated by a comma and a space. The first integer counts animal rows listed on the rack. The second integer counts records marked filed. The third integer counts records marked unsigned.

{c["ts"]}, {c["fs"]}, {c["ms"]}

Reading the same line in words, the file has {c["ts"]} animal rows, then {c["fs"]} records marked filed, then {c["ms"]} records marked unsigned.
"""


def doc_research_schedule(c):
    return f"""Weekly research update
Duty on this page: maintain research information after the {c["shift"]} rounds.
Register header
{c["full"]}
Grant-file short name
{c["cue"]}
Batch letters {c["code"]}

{c["clerk"]} replaced the {c["species"]} schedule for the {c["rack"]}. A sticky note says the earlier draft was recycled; this page replaces it.

Schedule cell for animal rows shows {c["ts"]} animal rows written across the bottom of the cell.
Schedule cell for unsigned cards shows {c["ms"]} records marked unsigned written across the bottom of the cell.
Schedule cell for filed cards shows {c["fs"]} records marked filed written across the bottom of the cell.

Some cards are still in progress and sit in neither cell, so the cells are not a full split of the census. The research file should follow this page until the next update.
"""


def doc_clerical_string(c):
    return f"""Filing transmittal
{c["clerk"]} tied the {c["shift"]} cards from the {c["rack"]} with cotton string. The {c["species"]} divider was upside down and has been turned right side up. The right folder was empty.

Duty on this batch: perform clerical duties for the care-card file.
Register header
{c["full"]}
Batch short name
{c["cue"]}
Batch letters {c["code"]}

The string-tied stack holds {c["ts"]} animal rows from those rooms.
The left folder holds {c["fs"]} records marked filed.
The right folder holds {c["ms"]} records marked unsigned.

Clerical filing stops until the folders are shelved.
"""


def doc_clerical_coffee(c):
    return f"""Signature exception log
Duty on this log: perform clerical duties on cards that still need a signature.
{c["clerk"]} finished the {c["shift"]} pass at the {c["rack"]}. A coffee ring stains the corner and does not cover the figures.

Paper-clipped to this log: {c["ms"]} records marked unsigned from the pass.
Dropped in the drawer: {c["fs"]} records marked filed from the pass.
Ticked in pencil: {c["ts"]} animal rows from the {c["species"]} group.

Register header
{c["full"]}
Desk-plate short name
{c["cue"]}
Batch letters {c["code"]}

The clerical log is the record of that pass.
"""


def doc_clerical_checklist(c):
    return f"""Closeout checklist
Duty on this checklist: perform clerical duties and close the {c["shift"]} file.
Register header
{c["full"]}
Checklist short name
{c["cue"]}
Batch letters {c["code"]}

{c["clerk"]} marked the boxes after walking the {c["rack"]}. One box was checked, erased, and checked again; the ink check is the one that counts.

Census box for the {c["species"]} group -> {c["ts"]} animal rows were on the sheet when the box was checked
Filed box -> {c["fs"]} records marked filed were in the drawer when the box was checked
Unsigned box -> {c["ms"]} records marked unsigned were in the tray when the box was checked

Shelve the checklist with the closed file.
"""


DOCS = (
    doc_report_spill,
    doc_report_smudge,
    doc_report_chalk,
    doc_report_torn,
    doc_research_notebook,
    doc_research_codebook,
    doc_research_schedule,
    doc_clerical_string,
    doc_clerical_coffee,
    doc_clerical_checklist,
)


def row_id(n):
    body = f"t865-{n:02d}" if n < 100 else letters(n)
    if len(body) > 40:
        body = letters(n)[:40]
    return "v-" + body


def fold(text):
    return " ".join(text.lower().split())


def build(seed, per_task):
    seen = set()
    rows = []
    nl = chr(10)
    for n in range(per_task):
        ctx = make_ctx(seed, n)
        text = DOCS[n % 10](ctx)
        folded = fold(text)
        guard = 0
        while folded in seen and guard < 6:
            text += nl + "Extra slip " + letters(n + 1000 + guard) + nl
            folded = fold(text)
            guard += 1
        seen.add(folded)
        rows.append(
            {
                "id": row_id(n),
                "sample_no": SAMPLE_NO,
                "input": text,
                "facts": {
                    "unit": ctx["full"],
                    "total_animals": ctx["total"],
                    "records_filed": ctx["filed"],
                    "records_missing_signature": ctx["missing"],
                },
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        print(json.dumps(row))


if __name__ == "__main__":
    main()
