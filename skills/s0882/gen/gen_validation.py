#!/usr/bin/env python3
import argparse
import hashlib
import json

FIRST = [
    "Callum", "Daphne", "Elodie", "Farid", "Greta", "Hassan", "Imani", "Jonas",
    "Keiko", "Liora", "Mateo", "Nadine", "Omar", "Paloma", "Quentin", "Ruth",
    "Soren", "Talia", "Umberto", "Vivian", "Wesley", "Ximena", "Yasin", "Zola",
]
MID = ["Blake", "Cole", "Dean", "Faye", "Glen", "Hope", "Ivy", "June", "Kent", "Leah", "Moss", "Nell"]
LAST = [
    "Barlow", "Crowe", "Dutton", "Elgin", "Farrow", "Gable", "Hensley", "Ibarra",
    "Jensen", "Keene", "Larkin", "Morrow", "Nash", "Okada", "Phelan", "Quill",
    "Rowan", "Sutter", "Timmons", "Ulrich", "Voss", "Wynn", "Yates", "Zeller",
]
CLERKS = [
    "Mara Quill", "Edwin Moss", "Lila Trent", "Hugo Pell", "Nora Kim",
    "Seth Brant", "Cleo Voss", "Paul Rigg", "Ada Fenn", "Neil Cho",
]
TOWNS = [
    "Briar Station", "Lowell Ford", "Kiln Road", "North Sluice", "Fallow Field",
    "Red Mesa", "Little Bend", "Cold Spring", "Osprey Gate", "Dockside",
]
BIZ = [
    "Cedar Kiln Freight", "Lowell Haulers", "Ashpan Processing", "Briar Dock Carriers",
    "Fallow Field Taxidermy", "Red Mesa Cold Storage", "Little Bend Meats", "Osprey Gate Hauling",
]
PREFIXES = ["FL", "HP", "GN", "TR", "BK", "CW", "RS", "NF", "LM", "QV"]
MARKERS = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel"]

RES_CUES = {
    "resident": ["state resident", "Residency: Resident"],
    "nonresident": ["nonresident (out-of-state)", "Residency: Nonresident"],
}
DOC_CUES = {
    "fishing_license_annual": ["annual fishing license"],
    "fishing_license_3day": ["3-day fishing license"],
    "hunting_license": ["hunting license"],
    "trapping_permit": ["trapping permit"],
    "game_transport_permit": ["game transport permit", "transport tag for taken game"],
}
CERT_CUES = {
    "yes": ["hunter education certificate on file", "certificate no. presented"],
    "no": ["hunter education certificate: none", "no certificate shown"],
}
REC_CUES = {
    "clear": ["records check: clear", "no suspensions on file"],
    "revoked": ["records check: privileges revoked", "suspended"],
}

SENIOR_DATES = ["2026-03-14", "2025-06-18", "2024-09-07", "2027-01-22", "2028-05-11", "2026-11-09"]
REGULAR_DATES = ["2026-04-17", "2025-08-21", "2024-10-13", "2027-02-19", "2028-06-25", "2026-07-08"]
TRIP_DATES = ["2024-02-27", "2024-02-28", "2024-02-29", "2028-02-27", "2028-02-28", "2028-02-29"]
YOUTH_DATES = ["2026-05-23", "2025-07-29", "2024-11-16", "2027-03-26", "2028-08-04", "2026-09-27"]
HUNT12_DATES = ["2026-05-18", "2024-07-23", "2025-09-06", "2027-04-29", "2028-10-16"]
HUNT40_DATES = ["2025-03-28", "2026-01-17", "2024-06-09", "2027-11-04", "2028-04-13"]
HUNT39_DATES = ["2027-06-21", "2025-10-08", "2024-03-15", "2026-12-07", "2028-09-02"]
TRAP_DATES = ["2026-08-19", "2025-04-27", "2024-01-23", "2027-07-30", "2028-03-16"]
REV_DATES = ["2024-08-27", "2025-05-19", "2026-02-13", "2027-09-24", "2028-11-06"]
HAUL = [
    ("2025-12-02", 53),
    ("2025-12-31", 61),
    ("2024-12-20", 47),
    ("2026-12-15", 58),
    ("2028-01-31", 46),
    ("2025-01-31", 63),
    ("2027-12-05", 49),
    ("2028-12-31", 71),
]

NAME_LABEL = [
    "Print on the license:",
    "Mail-in name:",
    "Walk-up name:",
    "Student name:",
    "Hunter of record:",
    "Name on the hunter packet:",
    "File name:",
    "Trapper of record:",
    "Person or firm:",
    "Name on the application:",
]
AGE_LABEL = [
    "Age in whole years:",
    "Age box on the mail-in:",
    "Age on the card:",
    "Age on the school form:",
    "Age in the hunter block:",
    "Age on the hunter form:",
    "Age in the review file:",
    "Age on the trapper form:",
    "Age on the request:",
    "Age on the application:",
]
DATE_LABEL = [
    "Stamp date:",
    "County date stamp:",
    "Log date:",
    "Packet date:",
    "Received:",
    "Counter stamp:",
    "Review date:",
    "Desk date:",
    "Station date:",
    "Application date:",
]
DOC_LABEL = [
    "Document checked:",
    "Enclosed request:",
    "Request line:",
    "Form marked:",
    "License line:",
    "Document line:",
    "Asked for:",
    "Permit line:",
    "Paper asked for:",
    "They asked for:",
]
CERT_LABEL = [
    "Hunter education:",
    "Education box:",
    "Safety note:",
    "Certificate line:",
    "Safety block:",
    "Education entry:",
    "Certificate status:",
    "Education on the form:",
    "Safety papers:",
    "Education line:",
]
REC_LABEL = [
    "Lookup result:",
    "Enclosed records slip:",
    "Radio lookup:",
    "Office lookup:",
    "Records attachment:",
    "Lookup print:",
    "Records page:",
    "Privilege lookup:",
    "Station lookup:",
    "Records printout:",
]
REC_TITLE = [
    "LOOKUP STAMP",
    "ENCLOSED SLIP",
    "RADIO RETURN",
    "OFFICE LOOKUP",
    "RECORDS STAPLED ON",
    "LOOKUP PRINT",
    "REVIEW PAGE",
    "PRIVILEGE SLIP",
    "STATION LOOKUP",
    "FILE PRINTOUT",
]
BOOK_TITLE = [
    "LICENSE BOOK",
    "MAIL FORM BOOK",
    "CARBON PAD",
    "LIVE BOOK",
    "HUNTING BOOK",
    "COUNTER BOOK",
    "REVIEW BOOK",
    "PERMIT BOOK",
    "TAG STOCK",
    "WINDOW BOOK",
]
HEADER = [
    "SENIOR ANGLER WINDOW",
    "COUNTY CLERK TRANSMITTAL",
    "FIELD STATION DAY LOG",
    "SCHOOL GROUP PACKET",
    "HUNTING WINDOW PACKET",
    "HUNTER FILE FROM ANOTHER STATE",
    "HUNTING FILE REVIEW",
    "FUR DESK PACKET",
    "OTHER DOCUMENTATION DESK",
    "PRIVILEGE LOOKUP SLIP",
]
CLOSING = [
    "End of the senior angler packet.",
    "End of the county transmittal.",
    "End of the field log.",
    "End of the school packet.",
    "End of the hunting packet.",
    "End of the hunter file from another state.",
    "End of the hunting review.",
    "End of the fur desk packet.",
    "End of the other documentation packet.",
    "End of the privilege lookup.",
]


def stream(seed, n):
    block = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    parts = [block]
    for _ in range(4):
        block = hashlib.sha256(block).digest()
        parts.append(block)
    return b"".join(parts)


def at(buf, i, mod):
    return buf[i] % mod


def boundary(ch):
    return not (ch.isalnum() or ch == "_")


def has_phrase(text, phrase):
    if not phrase or not phrase.strip():
        return False
    start = 0
    plen = len(phrase)
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before_ok = i == 0 or boundary(text[i - 1])
        after = i + plen
        after_ok = after == len(text) or boundary(text[after])
        if before_ok and after_ok:
            return True
        start = i + 1


def clashes(a, b):
    return has_phrase(a, b) or has_phrase(b, a)


def person(buf, off):
    first = FIRST[at(buf, off, len(FIRST))]
    last = LAST[at(buf, off + 1, len(LAST))]
    if buf[off + 2] % 2 == 0:
        return first + " " + MID[at(buf, off + 3, len(MID))] + " " + last
    return first + " " + last


def pick_person(buf, off, banned):
    for k in range(16):
        cand = person(buf, off + 4 * k)
        if not any(clashes(cand, item) for item in banned):
            return cand
    return "Jordan Hale"


def cue_for(buf, i, table, value):
    options = table[value]
    return options[at(buf, i, len(options))]


def scenario(slot, buf):
    if slot == 0:
        return "fishing_license_annual", 65, "resident", "no", "clear", SENIOR_DATES[at(buf, 10, len(SENIOR_DATES))]
    if slot == 1:
        return "fishing_license_annual", 64, "resident", "no", "clear", REGULAR_DATES[at(buf, 11, len(REGULAR_DATES))]
    if slot == 2:
        return "fishing_license_3day", 16, "nonresident", "no", "clear", TRIP_DATES[at(buf, 12, len(TRIP_DATES))]
    if slot == 3:
        doc = "fishing_license_annual" if at(buf, 13, 2) == 0 else "fishing_license_3day"
        res = "resident" if at(buf, 14, 2) == 0 else "nonresident"
        return doc, 15, res, "yes", "clear", YOUTH_DATES[at(buf, 15, len(YOUTH_DATES))]
    if slot == 4:
        return "hunting_license", 12, "resident", "yes", "clear", HUNT12_DATES[at(buf, 16, len(HUNT12_DATES))]
    if slot == 5:
        return "hunting_license", 40, "nonresident", "no", "clear", HUNT40_DATES[at(buf, 17, len(HUNT40_DATES))]
    if slot == 6:
        res = "resident" if at(buf, 18, 2) == 0 else "nonresident"
        return "hunting_license", 39, res, "no", "clear", HUNT39_DATES[at(buf, 19, len(HUNT39_DATES))]
    if slot == 7:
        return "trapping_permit", 14, "nonresident", "yes", "clear", TRAP_DATES[at(buf, 20, len(TRAP_DATES))]
    if slot == 8:
        date, age = HAUL[at(buf, 21, len(HAUL))]
        res = "resident" if at(buf, 22, 2) == 0 else "nonresident"
        return "game_transport_permit", age, res, "no", "clear", date
    res = "resident" if at(buf, 23, 2) == 0 else "nonresident"
    return "fishing_license_annual", 10, res, "yes", "revoked", REV_DATES[at(buf, 24, len(REV_DATES))]


def purpose(slot, name, town, clerk):
    office = "Counter: " + town + ". Warden: " + clerk + "."
    lines = [
        "The senior angler window is issuing a license for " + name + ". The fee is not written yet.",
        "The county clerk mailed this so the wildlife desk can issue a license for " + name + ". The fee line is empty.",
        "Walk-up at the river station. Issue a license for " + name + " if the card qualifies. No fee was collected.",
        "The school asked whether a license gets issued for " + name + ". Nothing has been priced.",
        "The hunting window may issue a license for " + name + " if the file qualifies. The fee is blank.",
        "License issuance file for " + name + ", who lives outside this state. The fee is not entered.",
        "Review the file for " + name + " before a license is issued. No fee has been assessed.",
        "The fur desk may issue a permit for " + name + " if the file qualifies. The fee is not marked.",
        "Issue other documentation for " + name + " to move a harvested animal. This is not a license file. The fee is not written.",
        "The counter asked for a privilege lookup before issuing a license, a permit, or other documentation for " + name + ". The fee was not taken.",
    ]
    return "WILDLIFE LICENSE COUNTER\n" + HEADER[slot] + "\n" + lines[slot] + "\n" + office


def book_sentence(slot, form, prev):
    sentences = [
        "The blank license sheet to write is " + form + ". Sheet " + prev + " is already signed and filed.",
        "The mail clerk set aside " + form + " as the unused number. " + prev + " left with the morning pouch.",
        "Tear off " + form + " from the carbon pad. " + prev + " is still on the spindle from the last angler.",
        "Booklet sample " + prev + " is not live. The live unused number is " + form + ".",
        "The hunting book opens to blank " + form + ". " + prev + " is the last stub in the used envelope.",
        "Assign " + form + ". Yesterday another hunter took " + prev + ".",
        "The sheet pulled for this review is still unused: " + form + ". " + prev + " was voided last week.",
        "The permit book blank is " + form + ". " + prev + " went with the previous trapper.",
        "Tag stock next up is " + form + ". " + prev + " is tied to an earlier load.",
        "The book shows " + form + " still unused. " + prev + " was the last number handed across the counter.",
    ]
    return BOOK_TITLE[slot] + "\n" + sentences[slot]


def shuffle(items, buf, start):
    items = list(items)
    for i in range(len(items) - 1, 0, -1):
        j = buf[start + i] % (i + 1)
        items[i], items[j] = items[j], items[i]
    return items


def render(slot, facts, cues, prev, other, town, clerk, buf):
    name = facts["applicant_name"]
    home = cues["res"] if cues["res"].startswith("Residency:") else "Home box: " + cues["res"]
    app = [
        NAME_LABEL[slot] + " " + name,
        "Spoiled draft, ignore this name: " + other,
        AGE_LABEL[slot] + " " + str(facts["age"]),
        home,
        DOC_LABEL[slot] + " " + cues["doc"],
        CERT_LABEL[slot] + " " + cues["cert"],
        DATE_LABEL[slot] + " " + facts["date_received"],
    ]
    app = shuffle(app, buf, 40)
    records = [
        REC_TITLE[slot],
        "Subject searched: " + name,
        REC_LABEL[slot] + " " + cues["rec"],
    ]
    if buf[60] % 2 == 0:
        aside = "Handwritten aside: the stamp smeared and was struck over."
    else:
        aside = "Handwritten aside: the applicant asked the warden to speak up."
    footer = "\n".join([
        "Signature: on the form",
        "Species block: blank",
        "County block: blank",
        "Phone block: blank",
        aside,
        CLOSING[slot],
    ])
    sections = [
        purpose(slot, name, town, clerk),
        "\n".join(app),
        "\n".join(records),
        book_sentence(slot, facts["next_form_number"], prev),
        footer,
    ]
    if slot % 3 == 1:
        sections = [sections[0], sections[2], sections[1], sections[3], sections[4]]
    elif slot % 3 == 2:
        sections = [sections[0], sections[3], sections[1], sections[2], sections[4]]
    sep = "\n----\n" if slot % 2 == 0 else "\n\n"
    return sep.join(sections)


def make_row(seed, n):
    buf = stream(seed, n)
    slot = n % 10
    doc, age, res, cert, rec, date = scenario(slot, buf)
    banned = []
    if slot == 8 and buf[25] % 3 == 0:
        name = BIZ[at(buf, 26, len(BIZ))]
    else:
        name = pick_person(buf, 0, banned)
    banned.append(name)
    other = pick_person(buf, 8, banned)
    banned.append(other)
    clerk = "Rita Solano"
    start = at(buf, 28, len(CLERKS))
    for k in range(len(CLERKS)):
        cand = CLERKS[(start + k) % len(CLERKS)]
        if not any(clashes(cand, item) for item in banned):
            clerk = cand
            break
    town = TOWNS[at(buf, 29, len(TOWNS))]
    serial = 20000 + int.from_bytes(buf[32:34], "big") % 70000
    prefix = PREFIXES[at(buf, 34, len(PREFIXES))]
    form = "%s-%06d" % (prefix, serial)
    prev = "%s-%06d" % (prefix, serial - 1)
    facts = {
        "applicant_name": name,
        "age": age,
        "residency": res,
        "document_requested": doc,
        "safety_certificate": cert,
        "record_status": rec,
        "date_received": date,
        "next_form_number": form,
    }
    cues = {
        "res": cue_for(buf, 70, RES_CUES, res),
        "doc": cue_for(buf, 71, DOC_CUES, doc),
        "cert": cue_for(buf, 72, CERT_CUES, cert),
        "rec": cue_for(buf, 73, REC_CUES, rec),
    }
    text = render(slot, facts, cues, prev, other, town, clerk, buf)
    rid = "v-882-%02d-%s" % (n, hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()[:6])
    return {"id": rid, "sample_no": 882, "input": text, "facts": facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    seen = set()
    for n in range(args.per_task):
        row = make_row(args.seed, n)
        key = " ".join(row["input"].lower().split())
        bump = 0
        while key in seen:
            bump += 1
            row["input"] = row["input"] + "\nMarker " + MARKERS[bump % len(MARKERS)] + "."
            key = " ".join(row["input"].lower().split())
        seen.add(key)
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
