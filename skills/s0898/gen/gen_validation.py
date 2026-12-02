import argparse
import hashlib
import json
import string
import sys

# Deterministic derivation. No random: every choice is a hash of the seed.
def _h(seed, *parts):
    s = seed + "|" + "|".join(str(p) for p in parts)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _ri(seed, *parts):
    return int(_h(seed, *parts), 16)


def _pick(seed, seq, *parts):
    return seq[_ri(seed, *parts) % len(seq)]


SURNAMES = [
    "Alvarez", "Bennett", "Carter", "Delgado", "Ellison", "Farouk",
    "Grady", "Hoffman", "Ingram", "Juarez", "Kowalski", "Lombardi",
    "Mendez", "Nowak", "Osei", "Petrov", "Quintero", "Reyes",
    "Sato", "Tanaka", "Vance", "Whitfield", "Yoder", "Zielinski",
]
RANKS = ["Ofc.", "Det.", "Sgt.", "Cpl.", "Officer"]
PLACES = [
    "Northgate", "Riverbend", "Fairview", "Eastmoor", "Lakeshore",
    "Hillcrest", "Southpoint", "Westhaven", "Brookfield", "Maplewood",
]
STREETS = [
    "Alder", "Birchwood", "Cedar", "Dunmore", "Elm",
    "Foundry", "Granite", "Harbor", "Ironwood", "Juniper",
]
DEFS = [
    "M. Okafor", "T. Brennan", "L. Castellano", "R. Delacroix",
    "S. Halloran", "J. Mercer", "A. Nkemelu", "V. Roshan",
    "D. Salvatore", "K. Underwood",
]
PURPOSES = [
    "legal proceedings", "the scheduled hearing", "trial preparation",
    "the grand jury review", "discovery obligations", "the suppression review",
    "the pretrial conference", "an upcoming court filing",
]

DESCRIPTIONS = [
    "recovered 9mm cartridge casings, three total",
    "mobile handset, black case, cracked screen",
    "signed and dated witness statement, two pages",
    "CCTV export on a USB drive labeled lobby-camera",
    "sealed paper bag of suspected controlled substance",
    "dried bloodstain card, initialed by the collector",
    "photograph set of the scene, twenty-two prints",
    "key ring holding four keys and a fob",
    "audio recording of the interview on an SD card",
    "clear packaging tape sample with a torn edge",
    "pair of latent fingerprint lift cards",
    "denim jacket, bagged and heat-sealed",
    "recovered ledger notebook, spiral bound",
    "plastic bag of soil samples, three vials",
    "broken padlock with a cut shackle",
    "stack of business cards, rubber banded",
    "recovered SIM card in a paper sleeve",
    "handwritten note recovered from the doorway",
    "metal pipe with residue, wrapped in foam",
    "pair of work gloves, right one stained",
]

CUES = {
    "supervisor": ["sergeant", "lieutenant", "supervisor"],
    "crime_lab": ["crime lab", "laboratory", "lab"],
    "court_official": ["court", "clerk", "prosecutor"],
}
RECIPIENT_TYPES = ["supervisor", "crime_lab", "court_official"]

SAMPLE_NO = 898


def gen_case_number(seed, i):
    kind = _ri(seed, i, "casekind") % 4
    yy = _pick(seed, ["24", "25"], i, "cyy")
    num = (_ri(seed, i, "cnum") + i * 100003) % 1000000
    if kind == 0:
        return f"{yy}-{num:06d}"
    if kind == 1:
        return f"CR-{yy}-{num:05d}"
    if kind == 2:
        return f"{yy}CR{num:06d}"
    return f"CASE-{yy}-{num:04d}"


def gen_date(seed, i):
    y = 2024 + _ri(seed, i, "dy") % 2
    m = 1 + _ri(seed, i, "dm") % 12
    d = 1 + _ri(seed, i, "dd") % 28
    return f"{y:04d}-{m:02d}-{d:02d}"


def gen_items(seed, i):
    count = 1 + _ri(seed, i, "icount") % 5
    items = []
    used = set()
    for k in range(count):
        di = _ri(seed, i, "desc", k) % len(DESCRIPTIONS)
        attempt = 0
        while di in used and attempt < len(DESCRIPTIONS):
            di = (di + 1) % len(DESCRIPTIONS)
            attempt += 1
        used.add(di)
        desc = DESCRIPTIONS[di]
        idkind = _ri(seed, i, "idkind", k) % 3
        num = (_ri(seed, i, "idnum", k) + k * 7919) % 100000
        if idkind == 0:
            eid = f"E-{num:04d}"
        elif idkind == 1:
            eid = f"TAG-{num:05d}"
        else:
            eid = f"IT-{num:03d}"
        items.append({"evidence_id": eid, "description": desc})
    return items


def build_ctx(seed, i, facts, rtype):
    return {
        "case": facts["case_number"],
        "date": facts["submission_date"],
        "items": facts["items"],
        "cue": _pick(seed, CUES[rtype], i, "cue"),
        "name": _pick(seed, SURNAMES, i, "nm"),
        "rank": _pick(seed, RANKS, i, "rk"),
        "badge": 1000 + _ri(seed, i, "bdg") % 9000,
        "place": _pick(seed, PLACES, i, "pl"),
        "street": _pick(seed, STREETS, i, "st"),
        "defname": _pick(seed, DEFS, i, "df"),
        "purpose": _pick(seed, PURPOSES, i, "pp"),
        "term": 100 + _ri(seed, i, "tm") % 900,
        "count": len(facts["items"]),
    }


def t0(c):
    lines = "\n".join(f"   {it['evidence_id']}  {it['description']}" for it in c["items"])
    return (
        f"CITY OF {c['place']} POLICE DEPARTMENT\n"
        f"PROPERTY AND EVIDENCE DIVISION\n"
        f"EVIDENCE SUBMISSION RECORD\n\n"
        f"Case No.: {c['case']}\n"
        f"Submitted on: {c['date']}\n"
        f"Handling officer: {c['rank']} {c['name']} (#{c['badge']})\n"
        f"Turned over to the {c['cue']} on intake duty\n\n"
        f"Items enclosed ({c['count']}):\n{lines}\n\n"
        f"Seal verified intact. Intake signature required below."
    )


def t1(c):
    segs = [f"{it['evidence_id']} ({it['description']})" for it in c["items"]]
    if len(segs) == 1:
        inline = "Enclosed is " + segs[0] + "."
    else:
        inline = "Enclosed are " + ", ".join(segs[:-1]) + ", and " + segs[-1] + "."
    return (
        f"INTEROFFICE MEMORANDUM\n\n"
        f"To: the {c['cue']} handling review at {c['place']} precinct\n"
        f"From: {c['rank']} {c['name']}, Property Unit\n"
        f"Re: Evidence transfer, case {c['case']}\n"
        f"Date: {c['date']}\n\n"
        f"This memo documents the transfer of recovered property tied to the above "
        f"matter. The property was booked this morning and is forwarded for {c['purpose']}.\n\n"
        f"{inline}\n\n"
        f"Please confirm receipt against the itemized tags and retain the lower copy "
        f"for the division file."
    )


def t2(c):
    rows = "\n".join(f"{it['evidence_id']}   {it['description']}" for it in c["items"])
    return (
        f"EVIDENCE CONTROL LOG - {c['place']} PRECINCT\n"
        f"------------------------------------------------\n"
        f"Case reference ........ {c['case']}\n"
        f"Log date .............. {c['date']}\n"
        f"Custody released to ... the {c['cue']} on watch\n\n"
        f"TAG ID      DESCRIPTION\n{rows}\n"
        f"------------------------------------------------\n"
        f"Logged by {c['name']}, terminal {c['term']}"
    )


def t3(c):
    rows = "\n".join(
        f"  {idx + 1}. {it['evidence_id']} - {it['description']}"
        for idx, it in enumerate(c["items"])
    )
    return (
        f"DIVISION PROPERTY REGISTER - TRANSFER ENTRY\n"
        f"Register volume {c['term']}, page {c['badge']}\n\n"
        f"Entry for case {c['case']} dated {c['date']}.\n"
        f"Received by the {c['cue']} at the {c['street']} Street facility.\n\n"
        f"Recorded articles:\n{rows}\n\n"
        f"Entered by {c['rank']} {c['name']}."
    )


def t4(c):
    lines = "\n".join(f"  * {it['evidence_id']}: {it['description']}" for it in c["items"])
    return (
        f"RECEIPT - PROPERTY AND EVIDENCE\n"
        f"{c['place']} Police Department\n\n"
        f"We acknowledge receipt of the following from {c['rank']} {c['name']}, on "
        f"{c['date']}, in connection with case {c['case']}. The bundle was handed to "
        f"the {c['cue']} for {c['purpose']}.\n\n{lines}\n\n"
        f"Total articles: {c['count']}. Condition noted as sealed."
    )


def t5(c):
    lines = "\n".join(f"  - {it['evidence_id']} :: {it['description']}" for it in c["items"])
    return (
        f"From: {c['rank']} {c['name']} <property@{c['place'].lower()}.pd>\n"
        f"Sent: {c['date']}\n"
        f"To: {c['cue']} desk\n"
        f"Subject: Case {c['case']} - evidence handoff\n\n"
        f"Passing along the booked items for {c['purpose']}. Handoff made to the "
        f"{c['cue']} at the {c['street']} annex.\n\n{lines}\n\n"
        f"Ping me if any tag fails to scan."
    )


def t6(c):
    lines = "\n".join(f"  Exhibit {it['evidence_id']} - {it['description']}" for it in c["items"])
    return (
        f"EVIDENCE LODGING SHEET\n"
        f"Matter: State v. {c['defname']}\n"
        f"Reference: {c['case']}\n"
        f"Lodged on: {c['date']}\n"
        f"Tendered to the {c['cue']} for {c['purpose']}\n\n"
        f"Physical items tendered:\n{lines}\n\n"
        f"Please date-stamp each entry and return the receipt copy to the property unit."
    )


def t7(c):
    lines = "\n".join(f"    {it['evidence_id']} | {it['description']}" for it in c["items"])
    return (
        f"SUBMISSION REQUEST FORM\n"
        f"{c['place']} PD - form 4471-B\n\n"
        f"Requesting transfer of evidence in case {c['case']}.\n"
        f"Submission date: {c['date']}\n"
        f"Requested recipient: the {c['cue']}\n"
        f"Purpose: {c['purpose']}\n"
        f"Submitting member: {c['rank']} {c['name']}\n\n"
        f"Itemized property:\n{lines}\n\n"
        f"Forwarded through {c['street']} Street records desk."
    )


TEMPLATES = [t0, t1, t2, t3, t4, t5, t6, t7]

_ALLOWED_ID = set(string.ascii_letters + string.digits + "-")


def make_id(seed, i):
    cleaned = "".join(ch if ch in _ALLOWED_ID else "-" for ch in seed).strip("-") or "x"
    suffix = f"-{i:03d}"
    room = 40 - len(suffix)
    cleaned = cleaned[:room].strip("-") or "x"
    return "v-" + cleaned + suffix


def gen_row(seed, i, rtype, tmpl):
    facts = {
        "case_number": gen_case_number(seed, i),
        "recipient_type": rtype,
        "submission_date": gen_date(seed, i),
        "items": gen_items(seed, i),
    }
    ctx = build_ctx(seed, i, facts, rtype)
    return facts, tmpl(ctx)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    n = args.per_task

    toffset = _ri(seed, "toffset") % len(TEMPLATES)
    roffset = _ri(seed, "roffset") % len(RECIPIENT_TYPES)

    seen = set()
    rows = []
    for i in range(n):
        rtype = RECIPIENT_TYPES[(i + roffset) % len(RECIPIENT_TYPES)]
        tmpl = TEMPLATES[(i + toffset) % len(TEMPLATES)]
        salt = 0
        while True:
            s = seed if salt == 0 else f"{seed}#{salt}"
            facts, text = gen_row(s, i, rtype, tmpl)
            norm = " ".join(text.lower().split())
            if norm not in seen:
                seen.add(norm)
                break
            salt += 1
        rows.append({
            "id": make_id(seed, i),
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })

    for row in rows:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
