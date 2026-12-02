import argparse
import hashlib
import json

SAMPLE_NO = 880

FIRST_NAMES = [
    "Marcus", "Elena", "Jordan", "Samira", "Caleb", "Nora", "Andre", "Priya",
    "Hector", "June", "Malik", "Tess", "Rowan", "Helen", "Ivan", "Greta",
    "Paul", "Nina", "Clara", "Felix",
]
LAST_NAMES = [
    "Hale", "Voss", "Pike", "Brennan", "Whitfield", "Solis", "Clarke",
    "Bergstrom", "Ramos", "Adler", "Fenwick", "Harland", "Peck", "Dalton",
    "Ibarra", "Kline", "Moreau", "Nash", "Ortiz", "Quill",
]

POOLS = {
    "felony": [
        ("GC 22.14", "Burglary of a dwelling"),
        ("SL 4-118", "Robbery of a person"),
        ("AX 3-44", "Receiving stolen property"),
        ("HB 6.15", "Possession of a controlled substance"),
        ("QR 9.08", "Grand theft of tools"),
    ],
    "misdemeanor": [
        ("MC 19-3", "Petty theft of merchandise"),
        ("OR 7.2", "Battery on a clerk"),
        ("TN 11-90", "Resisting an officer"),
        ("LN 12-2", "Driving under the influence"),
        ("VD 2-17", "Vandalism of a storefront"),
    ],
    "infraction": [
        ("IF 1.6", "Open container on a sidewalk"),
        ("IF 2.4", "Trespass after posted hours"),
        ("IF 4.8", "Fare evasion at the depot"),
        ("IF 8.1", "Public urination in an alley"),
        ("IF 3.3", "Noise after quiet hours"),
    ],
}

PLANS = [
    ["felony", "misdemeanor"],
    ["misdemeanor"],
    ["infraction", "felony"],
    ["felony", "infraction", "misdemeanor"],
    ["felony"],
    ["misdemeanor", "misdemeanor"],
    ["infraction"],
    ["misdemeanor", "felony"],
    ["infraction", "misdemeanor"],
    ["felony", "infraction"],
]

CUE_PLANS = [
    ["class a felony", "misdemeanor"],
    ["class a misdemeanor"],
    ["violation", "felony"],
    ["class b felony", "infraction", "misdemeanor"],
    ["felony"],
    ["misdemeanor", "class a misdemeanor"],
    ["infraction"],
    ["class a misdemeanor", "class b felony"],
    ["violation", "misdemeanor"],
    ["felony", "infraction"],
]

SEX_PLAN = [
    ("male", "male"),
    ("female", "sex: f"),
    ("unknown", "unknown"),
    ("male", "sex: m"),
    ("female", "female"),
    ("unknown", "not recorded"),
    ("male", "male"),
    ("female", "sex: f"),
    ("unknown", "not recorded"),
    ("male", "sex: m"),
]

COUNT_WORDS = ["One", "Two", "Three", "Four"]
ORDER_WORDS = ["First", "Second", "Third", "Fourth"]


def pick(seed, n, mod):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:4], "big") % mod


def base_n(i):
    return 500000 + i * 40


def choose_name(seed, i):
    slot = i % 10
    if slot == 2:
        return "Anne Marie Cho"
    if slot == 5:
        return "LIN PARK"
    if slot == 8:
        return "Owen Clarke Jr"
    n = base_n(i)
    first = FIRST_NAMES[pick(seed, n + 1, len(FIRST_NAMES))]
    last = LAST_NAMES[pick(seed, n + 2, len(LAST_NAMES))]
    return first + " " + last


def choose_booking(seed, i):
    n = base_n(i)
    serial = 10000 + pick(seed, n + 3, 90000)
    branch = 10 + pick(seed, n + 4, 90)
    slot = i % 10
    if slot == 0:
        return f"BK-{serial}"
    if slot == 1:
        return f"J{serial}"
    if slot == 2:
        return f"CF-{branch}-{serial % 10000:04d}"
    if slot == 3:
        return f"INTAKE-{serial}"
    if slot == 4:
        return f"{branch}-{serial % 10000:04d}"
    if slot == 5:
        return f"HLD-{serial}"
    if slot == 6:
        return f"BKG-{serial}"
    if slot == 7:
        return f"LOC-{branch}-{serial % 1000:03d}"
    if slot == 8:
        return f"J-{serial}"
    return f"M{branch}{serial % 10000:04d}"


def choose_dob(seed, i):
    n = base_n(i)
    year = 1948 + pick(seed, n + 5, 57)
    month = 1 + pick(seed, n + 6, 12)
    day = 1 + pick(seed, n + 7, 28)
    return f"{year:04d}-{month:02d}-{day:02d}"


def choose_charges(seed, i):
    slot = i % 10
    n = base_n(i)
    used = set()
    chosen = []
    for j, degree in enumerate(PLANS[slot]):
        pool = POOLS[degree]
        start = pick(seed, n + 10 + j, len(pool))
        picked = None
        for step in range(len(pool)):
            cand = pool[(start + step) % len(pool)]
            if cand not in used:
                picked = cand
                break
        if picked is None:
            raise SystemExit("charge pool exhausted")
        used.add(picked)
        statute, description = picked
        chosen.append({
            "statute": statute,
            "description": description,
            "degree": degree,
            "cue": CUE_PLANS[slot][j],
        })
    return chosen


def charge_block(slot, charges):
    lines = []
    for j, charge in enumerate(charges):
        statute = charge["statute"]
        description = charge["description"]
        cue = charge["cue"]
        if slot == 0:
            lines.append(f"({j + 1}) {statute} - {description} - {cue}")
        elif slot == 1:
            lines.append(f"{statute} | {description} | {cue}")
        elif slot == 2:
            lines.append(
                f"Count {COUNT_WORDS[j]}: statute {statute}, described as {description}, degree {cue}."
            )
        elif slot == 3:
            lines.append(f"{description} ({statute}), booked as {cue}")
        elif slot == 4:
            lines.append(f"- {description}, citation {statute}, {cue}")
        elif slot == 5:
            lines.append(
                f"{ORDER_WORDS[j]} code {statute}, wording {description}, severity {cue}"
            )
        elif slot == 6:
            lines.append(f"{statute} :: {description} :: {cue}")
        elif slot == 7:
            lines.append(f"{ORDER_WORDS[j]}. {description} / {statute} / {cue}")
        elif slot == 8:
            lines.append(f"statute {statute}; description {description}; degree {cue}")
        else:
            lines.append(
                f"Item {COUNT_WORDS[j]}: code {statute}, offense {description}, severity {cue}."
            )
    return "\n".join(lines)


def render(slot, name, booking, dob, sex_cue, charges):
    block = charge_block(slot, charges)
    if slot == 0:
        return (
            "CEDAR COUNTY JAIL\n"
            "Form CJ-14. Quarry Road night-shift blotter.\n"
            "Maintain the identification on the prisoner card and the charges listed below.\n"
            "Post both onto the card before the desk is relieved.\n"
            "The night sergeant signs the blotter after the card is posted.\n"
            f"Subject: {name}\n"
            f"Booking number: {booking}\n"
            f"Born: {dob}\n"
            f"Sex listed as {sex_cue}\n"
            "Charges on the blotter, top to bottom:\n"
            f"{block}\n"
            "Leave the card in the active file.\n"
        )
    if slot == 1:
        return (
            "RIVERBEND DETENTION\n"
            "Form RD-3. Sally-port intake packet, Mill Street.\n"
            "Maintain the jacket identification and the charge schedule in the booking file.\n"
            "Copy them in the printed order.\n"
            "The sally-port officer staples the packet to the jacket.\n"
            f"Jacket booking: {booking}\n"
            f"Jacket sex line: {sex_cue}\n"
            f"Birth date on the warrant: {dob}\n"
            f"Name to file: {name}\n"
            "Schedule of charges\n"
            f"{block}\n"
        )
    if slot == 2:
        return (
            "WESTFORD MAGISTRATE COURT\n"
            "Form WM-9. Commitment, Oak Lane.\n"
            "Maintain this prisoner's identification and the certified charges in the jail record.\n"
            "Keep the certified order.\n"
            "The court clerk sends the commitment with the transporting deputy.\n"
            "Certified charges\n"
            f"{block}\n"
            f"Prisoner committed: {name}\n"
            f"Date of birth: {dob}\n"
            f"Booking stamped by the jail: {booking}\n"
            f"Sex on the commitment: {sex_cue}\n"
        )
    if slot == 3:
        return (
            "HARBOR LOCKUP\n"
            "Form HB-6. Wristband print with the complaint attached, Pier Street.\n"
            "Maintain the band identification and the complaint charges on the housing record.\n"
            "Add the charges in the listed order.\n"
            "The floor officer fastens the band and files the complaint.\n"
            f"Band ID: {booking}\n"
            f"Band sex field: {sex_cue}\n"
            f"Legal name: {name}\n"
            f"DOB: {dob}\n"
            "Complaint charges to add\n"
            f"{block}\n"
        )
    if slot == 4:
        return (
            "WESTFORD LOCKUP\n"
            "Form WL-2. Property receipt kept with the prisoner record, Cedar Lane.\n"
            "Maintain the receipt identification and the offenses on the housing card.\n"
            "Copy the offenses from top to bottom.\n"
            "The property clerk keeps the receipt with the housing card.\n"
            f"Full name: {name}\n"
            f"Sex on the receipt: {sex_cue}\n"
            f"Birth: {dob}\n"
            f"Local booking id: {booking}\n"
            "Offenses for the housing card\n"
            f"{block}\n"
        )
    if slot == 5:
        return (
            "NORTHLINE RECORDS\n"
            "Form NR-8. Message from the booking desk to the records unit, Depot Street.\n"
            "Maintain the identification block and the sent charges in the prisoner file.\n"
            "Load the charges in the order sent.\n"
            "The records clerk prints the message into the prisoner file.\n"
            f"Booking number {booking}\n"
            f"Subject name {name}\n"
            f"DOB {dob}\n"
            f"Fingerprint card: {sex_cue}\n"
            "Charges in send order\n"
            f"{block}\n"
        )
    if slot == 6:
        return (
            "RED MESA HOUSING\n"
            "Form RM-1. Booking register sheet, Ridge Road.\n"
            "Maintain the identification columns and the charge rows on the prisoner record.\n"
            "Do not reorder the rows.\n"
            "The housing officer copies the register before the next count.\n"
            "Identification\n"
            f"Name | {name}\n"
            f"Born | {dob}\n"
            f"Sex column | {sex_cue}\n"
            f"Booking | {booking}\n"
            "Charges\n"
            f"{block}\n"
        )
    if slot == 7:
        return (
            "PIKE COUNTY ACCEPTANCE DESK\n"
            "Form PA-5. Agency cover sheet, Lantern Avenue.\n"
            "Maintain the cover-sheet identification and the accepted charges in the jail jacket.\n"
            "Book the charges in the order accepted.\n"
            "The acceptance deputy stamps the cover sheet at the desk.\n"
            f"The arrested person is {name}.\n"
            f"Identification number {booking}.\n"
            f"Birthdate {dob}.\n"
            f"Sex box: {sex_cue}\n"
            "Accepted charges\n"
            f"{block}\n"
        )
    if slot == 8:
        return (
            "LANTERN COURT\n"
            "Form LC-7. Arraignment minutes, department B.\n"
            "Maintain the minute-book identification and the charges as read in the jail record.\n"
            "Enter them in the order read.\n"
            "The courtroom clerk sends the minutes down to the jail.\n"
            f"Defendant {name}.\n"
            f"Date of birth {dob}.\n"
            f"Minutes entry: {sex_cue}\n"
            f"Jail booking number {booking}.\n"
            "Charges as read\n"
            f"{block}\n"
        )
    return (
        "SOUTH ANNEX\n"
        "Form SA-11. Records addendum for the evening count.\n"
        "Maintain the sworn identification and the written charge list in the file.\n"
        "Append the charges in the written order.\n"
        "The annex clerk files the addendum before doors lock.\n"
        f"Booking no. {booking}\n"
        f"Sworn name {name}\n"
        f"Sworn DOB {dob}\n"
        f"Live-scan line: {sex_cue}\n"
        "Charge list\n"
        f"{block}\n"
    )


def phrase_found(text, phrase):
    start = 0
    while True:
        index = text.find(phrase, start)
        if index < 0:
            return False
        end = index + len(phrase)
        left = index == 0 or not (text[index - 1].isalnum() or text[index - 1] == "_")
        right = end == len(text) or not (text[end].isalnum() or text[end] == "_")
        if left and right:
            return True
        start = index + 1


def build_row(seed, i):
    name = choose_name(seed, i)
    booking = choose_booking(seed, i)
    dob = choose_dob(seed, i)
    sex, sex_cue = SEX_PLAN[i % 10]
    charges = choose_charges(seed, i)
    text = render(i % 10, name, booking, dob, sex_cue, charges)
    if not phrase_found(text, name):
        raise SystemExit("name missing")
    if not phrase_found(text, booking):
        raise SystemExit("booking missing")
    if not phrase_found(text, dob):
        raise SystemExit("dob missing")
    if not phrase_found(text, sex_cue):
        raise SystemExit("sex cue missing")
    for charge in charges:
        if not phrase_found(text, charge["statute"]):
            raise SystemExit("statute missing")
        if not phrase_found(text, charge["description"]):
            raise SystemExit("description missing")
        if not phrase_found(text, charge["cue"]):
            raise SystemExit("degree cue missing")
    facts = {
        "prisoner": {
            "full_name": name,
            "booking_number": booking,
            "date_of_birth": dob,
            "sex": sex,
        },
        "charges": [
            {
                "statute": charge["statute"],
                "description": charge["description"],
                "degree": charge["degree"],
            }
            for charge in charges
        ],
    }
    return {
        "id": f"v-t880-{i:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def fold_wording(text):
    chars = []
    in_digits = False
    in_space = False
    for char in text:
        if "0" <= char <= "9":
            if not in_digits:
                chars.append("0")
                in_digits = True
            in_space = False
        elif char.isspace():
            in_digits = False
            if not in_space:
                chars.append(" ")
                in_space = True
        else:
            in_digits = False
            in_space = False
            chars.append(char)
    return "".join(chars).strip()


def fold_identity(text):
    return " ".join(text.lower().split())


def check_rows(rows):
    seen_ids = set()
    seen_inputs = set()
    wording = {}
    sexes = set()
    degrees = set()
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            raise SystemExit("row keys")
        ident = row["id"]
        if ident in seen_ids:
            raise SystemExit("duplicate id")
        seen_ids.add(ident)
        if not ident.startswith("v-"):
            raise SystemExit("id prefix")
        body = ident[2:]
        if not 1 <= len(body) <= 40:
            raise SystemExit("id length")
        for char in body:
            if not (char.isascii() and (char.isalnum() or char == "-")):
                raise SystemExit("id charset")
        folded = fold_identity(row["input"])
        if folded in seen_inputs:
            raise SystemExit("duplicate input")
        seen_inputs.add(folded)
        key = fold_wording(row["input"])
        wording[key] = wording.get(key, 0) + 1
        sexes.add(row["facts"]["prisoner"]["sex"])
        prisoner = row["facts"]["prisoner"]
        if not prisoner["full_name"].strip() or not prisoner["booking_number"].strip():
            raise SystemExit("empty string fact")
        if not prisoner["date_of_birth"].strip():
            raise SystemExit("empty string fact")
        for charge in row["facts"]["charges"]:
            degrees.add(charge["degree"])
            if not charge["statute"].strip() or not charge["description"].strip():
                raise SystemExit("empty string fact")
    count = len(rows)
    if count >= 2:
        if max(wording.values()) > count / 2:
            raise SystemExit("wording variety")
        if len(sexes) < 2 or len(degrees) < 2:
            raise SystemExit("enum variety")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    if args.per_task <= 0:
        return
    rows = [build_row(args.seed, i) for i in range(args.per_task)]
    check_rows(rows)
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
