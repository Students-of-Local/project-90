#!/usr/bin/env python3
"""Blind validation cases for known-intelligence checks (sample 894)."""

import argparse
import hashlib
import json
import sys

SAMPLE_NO = 894

DESKS = [
    "Harbor Watch",
    "Inland Desk",
    "Night Ledger",
    "North Annex",
    "Civic Cell",
    "Route Desk",
    "Basin Cell",
    "Field Review",
    "Archive Lane",
    "Signal Table",
]
PLACES = [
    "Cedar Port",
    "Millford",
    "West Landing",
    "Oak Bend",
    "Red Clay",
    "Pine Harbor",
    "Low Market",
    "East Spur",
    "Gray Wharf",
    "Sumner Yard",
]
ANALYSTS = [
    "Casey Morgan",
    "Riley Brooks",
    "Jordan Blake",
    "Avery Quinn",
    "Taylor Singh",
    "Parker Diaz",
    "Rowan Ellis",
    "Quinn Harper",
    "Skyler Boone",
    "Emerson Hale",
]
SOURCES = [
    "municipal camera index",
    "carrier movement notice",
    "port authority log",
    "rail dispatch sheet",
    "warehouse badge roll",
    "clinic intake book",
    "ferry passenger list",
    "utility outage ticket",
    "market stall ledger",
    "school bus route card",
]
LETTERS = "abcdefghijklmnopqrstuvwxyz"


class Stream:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def dig(self):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n += 1
        return digest

    def num(self, lo, hi):
        span = hi - lo + 1
        return lo + int.from_bytes(self.dig()[:8], "big") % span

    def pick(self, options):
        return options[self.num(0, len(options) - 1)]


def index_word(i):
    chars = []
    n = i
    while True:
        chars.append(LETTERS[n % 26])
        n //= 26
        if n == 0:
            break
    return "lot" + "".join(reversed(chars))


def counts_for(i, stream):
    kind = i % 10
    if kind == 0:
        validated = stream.num(2, 14)
        return validated, validated, 0, 0
    if kind == 1:
        contradicted = stream.num(2, 11)
        return contradicted, 0, contradicted, 0
    if kind == 2:
        unverified = stream.num(2, 11)
        return unverified, 0, 0, unverified
    if kind == 3:
        return 1, 1, 0, 0
    if kind == 4:
        return 1, 0, 1, 0
    if kind == 5:
        return 1, 0, 0, 1
    if kind == 6:
        validated = stream.num(1, 7)
        unverified = stream.num(1, 5)
        return validated + unverified, validated, 0, unverified
    if kind == 7:
        contradicted = stream.num(1, 6)
        unverified = stream.num(1, 5)
        return contradicted + unverified, 0, contradicted, unverified
    if kind == 8:
        validated = stream.num(4, 12)
        contradicted = stream.num(1, 4)
        unverified = stream.num(1, 4)
        return (
            validated + contradicted + unverified,
            validated,
            contradicted,
            unverified,
        )
    validated = stream.num(1, 3)
    contradicted = stream.num(3, 8)
    unverified = stream.num(1, 4)
    return (
        validated + contradicted + unverified,
        validated,
        contradicted,
        unverified,
    )


def spare_number(stream, banned):
    for lo, hi in ((18, 40), (41, 80), (81, 120)):
        for _ in range(6):
            value = stream.num(lo, hi)
            if value not in banned:
                return value
    value = 131
    while value in banned:
        value += 1
    return value


def flavor(stream, banned):
    limit = len(SOURCES)
    first = stream.num(0, limit - 1)
    second = (first + 1 + stream.num(0, limit - 2)) % limit
    third = (second + 1 + stream.num(0, limit - 2)) % limit
    while third == first or third == second:
        third = (third + 1) % limit
    tag = "".join(LETTERS[b % 26] for b in stream.dig()[:8])
    folders = spare_number(stream, set(banned))
    pages = spare_number(stream, set(banned) | {folders})
    return {
        "desk": stream.pick(DESKS),
        "place": stream.pick(PLACES),
        "analyst": stream.pick(ANALYSTS),
        "source_a": SOURCES[first],
        "source_b": SOURCES[second],
        "source_c": SOURCES[third],
        "folders": folders,
        "pages": pages,
        "tag": tag,
    }


def aside(validated, contradicted, unverified):
    notes = []
    if validated:
        notes.append(
            "On the corroborated side, a west-gate arrival in the known report was also described by an independent source."
        )
    if contradicted:
        notes.append(
            "On the contradicted side, a crate-contents statement in the known report was opposed by a different source."
        )
    if unverified:
        notes.append(
            "On the open side, a night-transfer statement in the known report was mentioned by no other source."
        )
    if not notes:
        notes.append(
            "The known report had no claim cards for the other sources to support or oppose."
        )
    return " ".join(notes)


def t_memo(c):
    return (
        f"{c['desk']} validation memorandum\n"
        f"Place of review: {c['place']}\n"
        f"Analyst: {c['analyst']}\n"
        f"Series {c['series']} / control {c['tag']}\n"
        "\n"
        "This packet validates known intelligence with data from other sources. "
        f"The known report is {c['rid']}. The desk set that report beside the "
        f"{c['source_a']} and the {c['source_b']}, then marked every claim.\n"
        "\n"
        "Disposition register\n"
        f"Claims in the known intelligence report: {c['total']}\n"
        f"Corroborated by at least one independent source: {c['v']}\n"
        f"Directly contradicted by another source: {c['c']}\n"
        f"No corroboration and no contradiction: {c['u']}\n"
        "\n"
        f"{c['aside']}\n"
        "\n"
        f"The cart for this review held {c['pages']} pages and "
        f"{c['folders']} other-source folders.\n"
        f"{c['analyst']} filed the memorandum with the known report.\n"
    )


def t_steps(c):
    return (
        "COLLATERAL CHECK WORKSHEET\n"
        f"Unit: {c['desk']}\n"
        f"Site: {c['place']}\n"
        f"Series {c['series']}\n"
        f"Control {c['tag']}\n"
        "\n"
        "The desk validated known intelligence only after the other-source data was on the table.\n"
        f"Other sources read: {c['source_c']}; {c['source_a']}.\n"
        f"Folders of other-source data: {c['folders']}.\n"
        "\n"
        "Claim cards were tallied in the order the reviewer finished them:\n"
        f"No corroboration and no contradiction .... {c['u']}\n"
        f"Directly contradicted by another source .... {c['c']}\n"
        f"Corroborated by at least one independent source .... {c['v']}\n"
        f"Claims in the known intelligence report .... {c['total']}\n"
        "\n"
        f"{c['aside']}\n"
        "\n"
        f"The known report identifier is {c['rid']}.\n"
        f"Worksheet length: {c['pages']} pages.\n"
        f"Prepared by {c['analyst']}.\n"
    )


def t_cable(c):
    return (
        f"CABLE {c['desk']}\n"
        f"SERIES {c['series']}\n"
        f"CONTROL {c['tag']}\n"
        f"PLACE {c['place']}\n"
        "\n"
        f"SUBJECT Validate known intelligence {c['rid']} with data from other sources\n"
        "\n"
        f"1. Other-source holdings used: {c['source_b']} and {c['source_c']}.\n"
        f"2. Attachment count for those holdings: {c['folders']}.\n"
        "3. Claim dispositions from the validation:\n"
        f"   directly contradicted by another source: {c['c']}\n"
        f"   corroborated by at least one independent source: {c['v']}\n"
        f"   no corroboration and no contradiction: {c['u']}\n"
        f"4. Claims in the known intelligence report: {c['total']}.\n"
        f"5. {c['aside']}\n"
        f"6. Cable length {c['pages']} lines. Releasing analyst {c['analyst']}.\n"
    )


def t_handoff(c):
    return (
        "Duty handoff log\n"
        f"Desk {c['desk']} at {c['place']}\n"
        f"Outgoing analyst {c['analyst']}\n"
        f"Series {c['series']} control {c['tag']}\n"
        "\n"
        f"I validated the known intelligence in report {c['rid']} with data from other sources, "
        f"chiefly the {c['source_a']}.\n"
        "\n"
        "How those other sources landed on the claims\n"
        f"- {c['v']} corroborated by at least one independent source\n"
        f"- {c['c']} directly contradicted by another source\n"
        f"- {c['u']} no corroboration and no contradiction\n"
        "\n"
        f"Claims in the known intelligence report: {c['total']}.\n"
        f"{c['aside']}\n"
        f"Cart folders {c['folders']}. Log sheets {c['pages']}.\n"
    )


def t_minutes(c):
    return (
        "Minutes of the validation board\n"
        f"Place {c['place']}\n"
        f"Desk {c['desk']}\n"
        f"Clerk {c['analyst']}\n"
        f"Series {c['series']}\n"
        f"Mark {c['tag']}\n"
        "\n"
        "The board met to validate known intelligence with data from other sources. "
        f"Known report before the board: {c['rid']}. "
        f"Other sources called into the room: the {c['source_b']} and the {c['source_c']}.\n"
        "\n"
        "Tally read into the minutes\n"
        f"{c['u']} with no corroboration and no contradiction\n"
        f"{c['c']} directly contradicted by another source\n"
        f"{c['v']} corroborated by at least one independent source\n"
        f"{c['total']} claims in the known intelligence report\n"
        "\n"
        f"{c['aside']}\n"
        f"Visitors signed in: {c['folders']}. Read-ahead length: {c['pages']} pages.\n"
    )


def t_ledger(c):
    return (
        "SOURCE COMPARISON LEDGER\n"
        f"Series {c['series']}\n"
        f"Control {c['tag']}\n"
        f"Known intelligence under validation: {c['rid']}\n"
        f"Other sources posted against that known report: {c['source_c']}; {c['source_a']}\n"
        f"Ledger site: {c['place']} / {c['desk']}\n"
        "\n"
        "bucket | how the other sources landed | claims\n"
        f"contradicted | directly contradicted by another source | {c['c']}\n"
        f"unverified | no corroboration and no contradiction | {c['u']}\n"
        f"validated | corroborated by at least one independent source | {c['v']}\n"
        f"inventory | claims in the known intelligence report | {c['total']}\n"
        "\n"
        f"{c['aside']}\n"
        f"Analyst {c['analyst']} posted the ledger after the source comparison. "
        f"Source packets pulled: {c['folders']}. Ledger pages: {c['pages']}.\n"
    )


def t_checklist(c):
    return (
        f"Field validation checklist for {c['desk']}\n"
        f"Series {c['series']} / {c['tag']}\n"
        "\n"
        "Use this checklist to validate the known intelligence against the other sources.\n"
        f"Other-source data was assembled from the {c['source_b']} and the {c['source_c']} "
        "before the known report was opened.\n"
        f"Open databases during the check: {c['folders']}.\n"
        "\n"
        f"[x] Corroborated by at least one independent source: {c['v']} claims\n"
        f"[x] Directly contradicted by another source: {c['c']} claims\n"
        f"[x] No corroboration and no contradiction: {c['u']} claims\n"
        f"[x] Claims in the known intelligence report: {c['total']}\n"
        "\n"
        f"{c['aside']}\n"
        f"Printout length {c['pages']} pages.\n"
        f"Place {c['place']}. Analyst {c['analyst']}.\n"
        f"Known report identifier {c['rid']}.\n"
    )


def t_transmittal(c):
    return (
        "Internal transmittal for an all-source packet\n"
        f"From {c['analyst']}, {c['desk']}\n"
        f"Review place {c['place']}\n"
        f"Series {c['series']}\n"
        f"Control word {c['tag']}\n"
        "\n"
        "Attached is the validation of known intelligence, completed with data from other sources "
        f"({c['source_a']} and {c['source_b']}).\n"
        "\n"
        f"Claims in the known intelligence report = {c['total']}\n"
        f"Corroborated by at least one independent source = {c['v']}\n"
        f"Directly contradicted by another source = {c['c']}\n"
        f"No corroboration and no contradiction = {c['u']}\n"
        "\n"
        f"{c['aside']}\n"
        f"The known report identifier follows the tally: {c['rid']}.\n"
        f"Cover length {c['pages']} pages. Other-source folders {c['folders']}.\n"
    )


def t_matrix(c):
    return (
        f"{c['place']} all-source validation note\n"
        f"Series {c['series']}\n"
        f"Note mark {c['tag']}\n"
        f"Author {c['analyst']} at {c['desk']}\n"
        "\n"
        f"{c['analyst']} validated known intelligence report {c['rid']} by comparing it with data "
        f"from other sources. The other sources in the matrix are the {c['source_c']} and the "
        f"{c['source_b']}.\n"
        f"Other-source folders in the matrix: {c['folders']}.\n"
        "\n"
        f"Row for corroborated by at least one independent source shows {c['v']}.\n"
        f"Row for directly contradicted by another source shows {c['c']}.\n"
        f"Row for no corroboration and no contradiction shows {c['u']}.\n"
        f"The note accounts for every claim in the known intelligence report: {c['total']} claims.\n"
        "\n"
        f"{c['aside']}\n"
        f"Annex pages: {c['pages']}.\n"
    )


def t_codebook(c):
    return (
        "Binder pair: known-report register and codebook\n"
        f"Site {c['place']}\n"
        f"Desk {c['desk']}\n"
        f"Analyst {c['analyst']}\n"
        f"Series {c['series']}\n"
        f"Binder {c['tag']}\n"
        "\n"
        f"The known report {c['rid']} was validated with data from other sources, "
        f"using the {c['source_a']} and the {c['source_c']}.\n"
        f"{c['aside']}\n"
        "\n"
        "Codebook for the register\n"
        "inventory means claims in the known intelligence report.\n"
        "supported means corroborated by at least one independent source.\n"
        "opposed means directly contradicted by another source.\n"
        "open means no corroboration and no contradiction.\n"
        "folders means other-source folders on the cart.\n"
        "sheets means pages in the binder.\n"
        "\n"
        "Register\n"
        f"inventory {c['total']}\n"
        f"supported {c['v']}\n"
        f"opposed {c['c']}\n"
        f"open {c['u']}\n"
        f"folders {c['folders']}\n"
        f"sheets {c['pages']}\n"
        "Brief the binder at the next all-source meeting.\n"
    )


TEMPLATES = [
    t_memo,
    t_steps,
    t_cable,
    t_handoff,
    t_minutes,
    t_ledger,
    t_checklist,
    t_transmittal,
    t_matrix,
    t_codebook,
]


def stated_number(text, value):
    token = str(int(value))
    start = 0
    while True:
        found = text.find(token, start)
        if found < 0:
            return False
        end = found + len(token)
        left = text[found - 1] if found else ""
        right = text[end] if end < len(text) else ""
        if (not left.isdigit()) and (not right.isdigit()):
            return True
        start = found + 1


def stated_phrase(text, phrase):
    start = 0
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        end = found + len(phrase)
        left = text[found - 1] if found else ""
        right = text[end] if end < len(text) else ""
        if (not left.isalnum()) and (not right.isalnum()):
            return True
        start = found + 1


def valid_id(row_id):
    if not row_id.startswith("v-"):
        return False
    rest = row_id[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == "-"):
            return False
    return True


def fold_input(text):
    out = []
    pending = False
    for ch in text.lower():
        if ch.isspace():
            if not pending:
                out.append(" ")
                pending = True
        else:
            out.append(ch)
            pending = False
    return "".join(out).strip()


def wording_key(text):
    out = []
    in_digits = False
    pending = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                out.append("0")
                in_digits = True
            pending = False
        elif ch.isspace():
            in_digits = False
            if not pending:
                out.append(" ")
                pending = True
        else:
            in_digits = False
            pending = False
            out.append(ch)
    return "".join(out).strip()


def make_id(i):
    body = f"t894-{i:02d}"
    if not 1 <= len(body) <= 40:
        raise SystemExit("id length out of range")
    return "v-" + body


def build_row(stream, i, seen_ids):
    total, validated, contradicted, unverified = counts_for(i, stream)
    report_id = None
    for _ in range(64):
        candidate = f"RPT-{stream.num(1000, 9999)}"
        if candidate not in seen_ids:
            report_id = candidate
            seen_ids.add(candidate)
            break
    if report_id is None:
        raise SystemExit("report id space exhausted")
    info = flavor(stream, {total, validated, contradicted, unverified})
    ctx = {
        "desk": info["desk"],
        "place": info["place"],
        "analyst": info["analyst"],
        "source_a": info["source_a"],
        "source_b": info["source_b"],
        "source_c": info["source_c"],
        "folders": info["folders"],
        "pages": info["pages"],
        "tag": info["tag"],
        "rid": report_id,
        "total": total,
        "v": validated,
        "c": contradicted,
        "u": unverified,
        "series": index_word(i),
        "aside": aside(validated, contradicted, unverified),
    }
    text = TEMPLATES[i % len(TEMPLATES)](ctx).strip()
    facts = {
        "report_id": report_id,
        "claims_total": total,
        "validated_count": validated,
        "contradicted_count": contradicted,
        "unverified_count": unverified,
    }
    if total != validated + contradicted + unverified:
        raise SystemExit("claim counts do not partition")
    if not stated_phrase(text, report_id):
        raise SystemExit("report id missing")
    for key in ("claims_total", "validated_count", "contradicted_count", "unverified_count"):
        if not stated_number(text, facts[key]):
            raise SystemExit("count missing from input")
    row_id = make_id(i)
    if not valid_id(row_id):
        raise SystemExit("bad id")
    return {
        "id": row_id,
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def build_rows(seed, per_task):
    stream = Stream(seed)
    seen_ids = set()
    rows = []
    folded = set()
    wordings = {}
    seen_row_ids = set()
    for i in range(per_task):
        row = build_row(stream, i, seen_ids)
        if row["id"] in seen_row_ids:
            raise SystemExit("duplicate id")
        seen_row_ids.add(row["id"])
        folded_key = fold_input(row["input"])
        if folded_key in folded:
            raise SystemExit("duplicate input")
        folded.add(folded_key)
        key = wording_key(row["input"])
        wordings[key] = wordings.get(key, 0) + 1
        rows.append(row)
    if per_task >= 2 and wordings:
        cap = per_task / 2.0
        if max(wordings.values()) > cap:
            raise SystemExit("wording variety failed")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        raise SystemExit("per-task must be non-negative")
    rows = build_rows(args.seed, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
