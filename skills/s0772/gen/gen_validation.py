#!/usr/bin/env python3
"""Blind validation cases for pharmacy patient-profile work, family s0772 task 1946."""

import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 772

FIRST = [
    "Helen", "Marcus", "Priya", "Owen", "Camille", "Rafael", "June", "Elliot",
    "Nadine", "Hugo", "Celeste", "Patrick", "Imani", "Wesley", "Ruth", "Leon",
    "Adele", "Simon", "Freya", "Oscar", "Helena", "Jonah", "Clara", "Mateo",
    "Ingrid", "Soren", "Willa", "Andre", "Nora", "Felix", "Esther", "Ivan",
    "Lucia", "Graham", "Thea", "Milo",
]
MIDDLE = [
    "Grace", "James", "Marie", "Lee", "Ann", "Paul", "Jean", "Ray",
    "Hope", "Neil", "Sue", "Blake", "Joan", "Clark", "Mae", "John",
]
LAST = [
    "Harlow", "Pennington", "Okonkwo", "Voss", "Calder", "Ishikawa", "Brennan",
    "Dalca", "Moretti", "Langford", "Petrov", "Abebe", "Strand", "Keene",
    "Holm", "Duval", "Crowe", "Yamada", "Ferreira", "Novak", "Ellison",
    "Briggs", "Santoro", "Adler", "Pacheco", "Lindgren", "Osei", "Barrett",
    "Nguyen", "Kowalski", "Bergstrom", "Callahan", "Duarte", "Feng", "Ibarra",
    "Jensen", "Krueger", "Leblanc", "Moreau", "Nash",
]
DRUGS = [
    "Lisinopril", "Metformin", "Atorvastatin", "Amoxicillin", "Sertraline",
    "Albuterol", "Cetirizine", "Omeprazole", "Levothyroxine", "Amlodipine",
    "Losartan", "Gabapentin", "Furosemide", "Pantoprazole", "Escitalopram",
    "Montelukast", "Rosuvastatin", "Carvedilol", "Clopidogrel", "Tamsulosin",
    "Prednisone", "Azithromycin", "Fluoxetine", "Bupropion", "Meloxicam",
    "Warfarin", "Spironolactone", "Glipizide", "Famotidine", "Doxycycline",
    "Ciprofloxacin", "Duloxetine", "Venlafaxine", "Loratadine", "Fluticasone",
    "Budesonide", "Hydrochlorothiazide", "Simvastatin", "Pravastatin", "Valsartan",
    "Metoprolol", "Propranolol", "Clonazepam", "Lorazepam", "Zolpidem",
    "Trazodone", "Buspirone", "Allopurinol", "Nitrofurantoin", "Cephalexin",
]
STRENGTHS = [
    "5 mg", "10 mg", "20 mg", "40 mg", "50 mg", "75 mg", "100 mg", "150 mg",
    "200 mg", "250 mg", "300 mg", "500 mg", "875 mg", "18 mcg", "90 mcg",
]
STORES = [
    ("Harbor and Vine Pharmacy", "414 Lantern Street", "Millhaven"),
    ("North Glass Apothecary", "18 Cobble Road", "Port Ellis"),
    ("Cedar Mile Pharmacy", "900 Orchard Avenue", "Oak Bend"),
    ("Lantern Court Drugs", "27 Ferry Lane", "Redcliff"),
    ("West Orchard Pharmacy", "6 Quarry Street", "Stanton Ferry"),
    ("Milemarker Pharmacy", "510 Cinder Avenue", "Hale Crossing"),
    ("Glasshouse Pharmacy", "73 Birch Street", "Westmile"),
    ("Red Kettle Drug", "240 Low Street", "Kettleford"),
    ("Brook and Pine Pharmacy", "8 Harborline Road", "Pine Harbor"),
    ("Low Street Pharmacy", "15 Maple Court", "Brookbend"),
]
PRESCRIBERS = [
    "Dr. Elena Cho", "Dr. Martin Adeyemi", "Dr. Ruth Keller", "Dr. Omar Haddad",
    "Dr. Grace Pell", "Dr. Victor Lang", "Dr. Nina Brooks", "Dr. Samuel Ortiz",
    "Dr. Clara Nguyen", "Dr. Peter Holm", "Dr. Irene Vasquez", "Dr. Thomas Adler",
]
SIGS = [
    "Take 1 tablet by mouth daily",
    "Take 1 tablet by mouth 2 times daily",
    "Take 1 capsule by mouth 3 times daily",
    "Take 2 tablets by mouth daily",
    "Inhale 2 puffs by mouth every 6 hours",
    "Apply a thin layer to the affected area 2 times daily",
    "Take 1 tablet by mouth at bedtime",
    "Take 1 tablet by mouth every morning",
    "Instill 1 drop in each eye 2 times daily",
    "Take 1 tablet by mouth with food",
]
QTYS = [30, 60, 90, 14, 21, 28, 10, 20]
DAYS = [7, 10, 14, 30, 90]
PACKETS = [
    "KITE", "LAMP", "BRICK", "QUILL", "WILLOW",
    "BIRCH", "MAPLE", "CEDAR", "FERRY", "GLASS",
]
GROUPS = [
    "NORTH", "HARBOR", "ORCHARD", "LANTERN", "KETTLE",
    "PINE", "MILE", "BROOK", "VINE", "COBBLE",
]
TECHS = ["RDL", "SKM", "TAP", "LWN", "BQC", "HJF", "YME", "GVP", "CKA", "DTS"]
TITLES = [
    "Community pharmacy intake packet",
    "Outpatient pharmacy work card",
    "Medication profile worksheet",
    "Mail-order patient chart print",
    "Long-term care pharmacy communication",
    "Discharge pickup packet",
    "Specialty pharmacy enrollment file",
    "Covered-entity pharmacy profile card",
    "Technician end-of-shift profile audit",
    "Clinic fax with pharmacy profile attached",
]
ESTABLISH = [
    "Routing slip: establish a patient profile, including the list of medications taken by this individual patient.",
    "Work card purpose: establish a patient profile and record medications taken by this individual patient.",
    "File note: establish the patient profile, with the list of medications taken by this individual patient.",
    "Order on the audit sheet: establish a patient profile that includes medications taken by this individual patient.",
    "Pickup packet task: establish a patient profile, including medications taken by this individual patient.",
    "Shift log task: establish the patient profile and the list of medications taken by this individual patient.",
    "Checklist header: establish a patient profile, including each medication taken by this individual patient.",
    "Fax cover task: establish the patient profile and list the medications taken by this individual patient.",
    "Resident chart task: establish a patient profile, including the medications taken by this individual patient.",
    "Counter ticket: establish a patient profile for this individual patient, including medications taken.",
]
MAINTAIN = [
    "Routing slip: maintain the patient profile, including the list of medications taken by this individual patient.",
    "Work card purpose: maintain the patient profile and record medications taken by this individual patient.",
    "File note: maintain the patient profile, with the list of medications taken by this individual patient.",
    "Order on the audit sheet: maintain the patient profile that includes medications taken by this individual patient.",
    "Pickup packet task: maintain the patient profile, including medications taken by this individual patient.",
    "Shift log task: maintain the patient profile and the list of medications taken by this individual patient.",
    "Checklist header: maintain the patient profile, including each medication taken by this individual patient.",
    "Fax cover task: maintain the patient profile and list the medications taken by this individual patient.",
    "Resident chart task: maintain the patient profile, including the medications taken by this individual patient.",
    "Counter ticket: maintain the patient profile for this individual patient, including medications taken.",
]
PURPOSE_TITLES = [
    "Routing", "Work purpose", "File instruction", "Audit instruction", "Pickup instruction",
    "Shift instruction", "Checklist instruction", "Cover instruction", "Facility instruction", "Counter instruction",
]
MED_HEADERS = [
    "List of medications taken, from the profile print, top to bottom",
    "List of medications taken, on-file grid",
    "List of medications taken, table on the profile",
    "List of medications taken, printed on the chart, top to bottom",
    "List of medications taken, profile list in print order",
    "List of medications taken, lines already on the chart",
    "List of medications taken, rows stored for this profile",
    "List of medications taken, profile print section",
    "List of medications taken, charted rows",
    "List of medications taken, section of the profile",
]
EMPTY_MEDS = [
    "No medication is printed on the profile.",
    "The profile medication grid is blank.",
    "Medication section: blank, with no drug rows.",
    "There are no medications listed for this profile.",
    "The profile drug table contains no rows.",
    "Nothing is recorded under medications on the chart.",
    "The on-file medication list has no entries.",
    "Chart medications: blank.",
    "No rows under the medication list.",
    "Medication history on the profile shows no entries.",
]
TX_HEADERS = [
    "Prescription events received today, basket order",
    "Prescription activity today, top of the stack down",
    "Incoming prescription queue for this visit",
    "Hardcopies and electronic orders for today",
    "Physician orders received on this shift",
    "Pickup basket, from the earliest scan through the latest",
    "Orders entered for today, top to bottom",
    "Dispensing queue for this visit",
    "Prescription events today, in the order taken",
    "Dropped-off orders, in the order received",
]
CLOSERS = [
    "File the profile after the medication list is written.",
    "Hand the work card to the pharmacist with the medication list.",
    "Scan this worksheet into the chart.",
    "Return the print to the mail-order file room.",
    "Send a copy back to the facility with the medication list.",
    "Place the paperwork with the pickup.",
    "Store the enrollment file with the medication list.",
    "Keep this card in the profile drawer.",
    "Attach this audit page to the daily bundle.",
    "Staple the fax behind the profile and file it.",
]
ORDERS = [
    ("head", "purpose", "who", "lookup", "meds", "txs", "foot"),
    ("head", "txs", "who", "lookup", "meds", "purpose", "foot"),
    ("head", "lookup", "txs", "meds", "who", "purpose", "foot"),
    ("head", "meds", "who", "txs", "lookup", "purpose", "foot"),
    ("head", "who", "txs", "meds", "lookup", "purpose", "foot"),
    ("head", "purpose", "txs", "lookup", "who", "meds", "foot"),
    ("head", "lookup", "meds", "who", "txs", "purpose", "foot"),
    ("head", "txs", "meds", "lookup", "purpose", "who", "foot"),
    ("head", "meds", "txs", "who", "purpose", "lookup", "foot"),
    ("head", "who", "purpose", "lookup", "txs", "meds", "foot"),
]
PROFILE_CUES = {
    "no_profile": ("new patient", "no profile found"),
    "profile_on_file": ("existing patient", "profile located"),
}
EVENT_CUES = {
    "new_prescription": ("new Rx", "new prescription"),
    "refill": ("refill", "refill request"),
    "dose_change": ("dose change", "new strength"),
    "discontinued": ("discontinued", "stopped by prescriber"),
}
SPECS = [
    {"status": "no_profile", "n_meds": 0, "ops": ["new_prescription"]},
    {"status": "no_profile", "n_meds": 0, "ops": ["new_prescription", "new_prescription", "new_prescription"]},
    {"status": "no_profile", "n_meds": 0, "ops": ["new_prescription", "new_prescription"]},
    {"status": "profile_on_file", "n_meds": 2, "ops": ["refill", "refill"]},
    {"status": "profile_on_file", "n_meds": 3, "ops": ["dose_change"]},
    {"status": "profile_on_file", "n_meds": 4, "ops": ["discontinued", "refill"]},
    {"status": "profile_on_file", "n_meds": 1, "ops": ["new_prescription"]},
    {"status": "profile_on_file", "n_meds": 4, "ops": ["refill", "dose_change", "discontinued", "new_prescription"]},
    {"status": "profile_on_file", "n_meds": 5, "ops": ["dose_change", "dose_change", "refill"]},
    {"status": "profile_on_file", "n_meds": 3, "ops": ["discontinued", "dose_change", "new_prescription"]},
]


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def below(self, limit):
        if limit <= 0:
            raise RuntimeError("bad limit")
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest[:8], "big") % limit


def stated(text, phrase):
    if phrase is None or phrase == "" or phrase.strip() == "":
        return False
    start = 0
    plen = len(phrase)
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before_ok = i == 0 or not text[i - 1].isalnum()
        end = i + plen
        after_ok = end == len(text) or not text[end].isalnum()
        if before_ok and after_ok:
            return True
        start = i + 1


def fold_text(text):
    return " ".join(text.lower().split())


def normalize_wording(text):
    chars = []
    in_digits = False
    in_space = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                chars.append("0")
                in_digits = True
            in_space = False
            continue
        in_digits = False
        if ch.isspace():
            if not in_space:
                chars.append(" ")
                in_space = True
            continue
        in_space = False
        chars.append(ch)
    return "".join(chars).strip()


def shuffle(draw, items):
    items = list(items)
    i = len(items) - 1
    while i > 0:
        j = draw.below(i + 1)
        tmp = items[i]
        items[i] = items[j]
        items[j] = tmp
        i -= 1
    return items


def take_drugs(draw, count):
    pool = shuffle(draw, DRUGS)
    picked = []
    i = 0
    while i < count:
        picked.append(pool[i])
        i += 1
    return picked


def other_strength(draw, current):
    pool = []
    for item in STRENGTHS:
        if item != current:
            pool.append(item)
    return pool[draw.below(len(pool))]


def word_tokens(text):
    cleaned = []
    for ch in text:
        if ch.isalnum():
            cleaned.append(ch)
        else:
            cleaned.append(" ")
    parts = set()
    for part in "".join(cleaned).split(" "):
        if part and part != "Dr":
            parts.add(part)
    return parts


def make_name(draw, index, used):
    slot = index % 10
    if slot == 0:
        kind = "hyphen"
    elif slot == 1:
        kind = "three"
    else:
        kind = ("two", "three", "hyphen")[draw.below(3)]
    tries = 0
    while tries < 60:
        tries += 1
        first = FIRST[draw.below(len(FIRST))]
        last = LAST[draw.below(len(LAST))]
        if kind == "two":
            name = first + " " + last
        elif kind == "three":
            mid = MIDDLE[draw.below(len(MIDDLE))]
            if mid == first or mid == last:
                continue
            name = first + " " + mid + " " + last
        else:
            last2 = LAST[draw.below(len(LAST))]
            if last2 == last:
                continue
            name = first + " " + last + "-" + last2
        if name in used:
            continue
        used.add(name)
        return name
    raise RuntimeError("names exhausted")


def pick_prescriber(draw, patient_name):
    start = draw.below(len(PRESCRIBERS))
    patient_tokens = word_tokens(patient_name)
    k = 0
    while k < len(PRESCRIBERS):
        name = PRESCRIBERS[(start + k) % len(PRESCRIBERS)]
        if word_tokens(name).isdisjoint(patient_tokens):
            return name
        k += 1
    return PRESCRIBERS[start]


def build_meds(draw, spec):
    ops = shuffle(draw, spec["ops"])
    n_new = 0
    for op in ops:
        if op == "new_prescription":
            n_new += 1
    n_meds = spec["n_meds"]
    drugs = take_drugs(draw, n_meds + n_new)
    meds = []
    for drug in drugs[:n_meds]:
        meds.append({"drug": drug, "strength": STRENGTHS[draw.below(len(STRENGTHS))]})
    meds = shuffle(draw, meds)
    new_drugs = drugs[n_meds:]
    unused = shuffle(draw, list(range(n_meds)))
    txs = []
    new_i = 0
    use_i = 0
    for op in ops:
        if op == "new_prescription":
            txs.append(
                {
                    "drug": new_drugs[new_i],
                    "strength": STRENGTHS[draw.below(len(STRENGTHS))],
                    "event": "new_prescription",
                }
            )
            new_i += 1
        elif op == "dose_change":
            med = meds[unused[use_i]]
            use_i += 1
            txs.append(
                {
                    "drug": med["drug"],
                    "strength": other_strength(draw, med["strength"]),
                    "event": "dose_change",
                }
            )
        else:
            med = meds[unused[use_i]]
            use_i += 1
            txs.append(
                {
                    "drug": med["drug"],
                    "strength": med["strength"],
                    "event": op,
                }
            )
    return meds, txs


def apply_unit_edges(index, meds, txs):
    if index % 10 == 1:
        txs[0]["strength"] = "90 mcg"
        txs[1]["strength"] = "18 mcg"
    if index % 10 == 4:
        for tx in txs:
            if tx["event"] == "dose_change":
                old = ""
                for med in meds:
                    if med["drug"] == tx["drug"]:
                        old = med["strength"]
                if old == "90 mcg":
                    tx["strength"] = "18 mcg"
                else:
                    tx["strength"] = "90 mcg"
    return meds, txs


def build_flavor(draw, index, patient_name, n_tx):
    store = STORES[draw.below(len(STORES))]
    prescriber = pick_prescriber(draw, patient_name)
    month = 1 + draw.below(12)
    day = 1 + draw.below(28)
    date = f"{month:02d}/{day:02d}/2026"
    hour = 8 + draw.below(12)
    minute = draw.below(60)
    clock = f"{hour:02d}:{minute:02d}"
    phone_mid = 200 + draw.below(800)
    phone_end = draw.below(10000)
    phone = f"(555) {phone_mid:03d}-{phone_end:04d}"
    dob_m = 1 + draw.below(12)
    dob_d = 1 + draw.below(28)
    dob_y = 1942 + draw.below(60)
    dob = f"{dob_m:02d}/{dob_d:02d}/{dob_y}"
    ncpdp = str(1000000 + draw.below(9000000))
    bin_no = str(100000 + draw.below(900000))
    sigs = []
    rxns = []
    qtys = []
    days = []
    i = 0
    while i < n_tx:
        sigs.append(SIGS[draw.below(len(SIGS))])
        rxns.append(str(100000 + draw.below(900000)))
        qtys.append(QTYS[draw.below(len(QTYS))])
        days.append(DAYS[draw.below(len(DAYS))])
        i += 1
    return {
        "store": store,
        "prescriber": prescriber,
        "date": date,
        "time": clock,
        "phone": phone,
        "dob": dob,
        "ncpdp": ncpdp,
        "bin": bin_no,
        "group": GROUPS[index % len(GROUPS)],
        "packet": PACKETS[index % len(PACKETS)],
        "tech": TECHS[index % len(TECHS)],
        "sigs": sigs,
        "rxns": rxns,
        "qtys": qtys,
        "days": days,
    }


def section_head(style, flavor):
    store, street, city = flavor["store"]
    title = TITLES[style] + " " + flavor["packet"]
    printed = "Printed " + flavor["date"] + " at " + flavor["time"]
    tech = "Technician " + flavor["tech"]
    ncpdp = "NCPDP " + flavor["ncpdp"]
    place = street + ", " + city
    if style % 5 == 0:
        return [store, place, title, printed, tech, ncpdp]
    if style % 5 == 1:
        return [title, store, place, tech, printed, ncpdp]
    if style % 5 == 2:
        return [store, title, ncpdp, place, printed, tech]
    if style % 5 == 3:
        return [title, printed, store, place, ncpdp, tech]
    return [store, tech, title, place, ncpdp, printed]


def section_purpose(style, status):
    if status == "no_profile":
        sentence = ESTABLISH[style]
    else:
        sentence = MAINTAIN[style]
    return [PURPOSE_TITLES[style], sentence]


def section_who(style, facts, flavor):
    name = facts["patient_name"]
    name_lines = [
        "Legal name: " + name,
        "Patient on the work card: " + name,
        "Name printed on the license: " + name,
        "Chart header name: " + name,
        "Resident: " + name,
        "Pickup name: " + name,
        "Enrollee name: " + name,
        "Demographic line: " + name,
        "Profile header: " + name,
        "Person at the window: " + name,
    ]
    phone_labels = [
        "Telephone", "Phone", "Contact number", "Callback number", "Reachable at",
        "Mobile", "Day phone", "Contact phone", "Phone on the license", "Best phone",
    ]
    dob_labels = [
        "Date of birth", "Birth date", "DOB", "Born", "Birthdate",
        "Date of birth", "Birth date", "DOB", "Born", "Birthdate",
    ]
    allergy_lines = [
        "Allergies: NKDA",
        "Allergy field: NKDA",
        "Known allergies: NKDA",
        "Allergy note: NKDA",
        "Allergies recorded: NKDA",
        "Allergy box: NKDA",
        "Reported allergies: NKDA",
        "Allergy list: NKDA",
        "Allergy section: NKDA",
        "Allergies noted: NKDA",
    ]
    titles = [
        "Identification presented at the counter",
        "Demographics on the work card",
        "Patient identifiers",
        "Chart demographics",
        "Resident identifiers",
        "Pickup identifiers",
        "Enrollment demographics",
        "Card demographics",
        "Audit identifiers",
        "Fax demographics",
    ]
    dob_line = dob_labels[style] + ": " + flavor["dob"]
    phone_line = phone_labels[style] + ": " + flavor["phone"]
    insurance = "Insurance BIN " + flavor["bin"] + ", group " + flavor["group"]
    if style % 2 == 0:
        return [titles[style], name_lines[style], dob_line, phone_line, insurance, allergy_lines[style]]
    return [titles[style], name_lines[style], phone_line, allergy_lines[style], dob_line, insurance]


def section_lookup(style, cue, status):
    if style % 2 == 0:
        title = "Profile lookup"
        result = "System result: " + cue + "."
        if status == "no_profile":
            extra = "No chart was returned from the store system."
        else:
            extra = "The chart was opened from the store system."
    else:
        title = "Chart search"
        result = "Banner: " + cue + "."
        if status == "no_profile":
            extra = "Nothing older than today is on file at this store."
        else:
            extra = "An older chart is on file at this store."
    return [title, result, extra]


def format_med(style, drug, strength):
    bodies = [
        drug + " " + strength,
        strength + " " + drug,
        drug + " | " + strength,
        "Item " + drug + ", " + strength,
        "Product " + drug + " " + strength,
        drug + " at " + strength,
        drug + " [" + strength + "]",
        "(" + strength + ") " + drug,
        drug + " -- " + strength,
        strength + " of " + drug,
    ]
    return "- " + bodies[style]


def section_meds(style, meds):
    lines = [MED_HEADERS[style]]
    if not meds:
        lines.append(EMPTY_MEDS[style])
        return lines
    for med in meds:
        lines.append(format_med(style, med["drug"], med["strength"]))
    return lines


def format_tx(style, tx, cue, rx, sig, qty, days, prescriber):
    drug = tx["drug"]
    strength = tx["strength"]
    carriers = [
        "Stamp on the order: " + cue + ".",
        "Hardcopy notation: " + cue + ".",
        "Queue flag: " + cue + ".",
        "Order mark: " + cue + ".",
        "Annotation: " + cue + ".",
        "Event on the order: " + cue + ".",
        "Status line: " + cue + ".",
        "Action printed on the label: " + cue + ".",
        "Prescriber line note: " + cue + ".",
        "Basket tag: " + cue + ".",
    ]
    carrier = carriers[style]
    unit = ("tablets", "capsules", "each")[style % 3]
    detail = (
        "RX "
        + str(rx)
        + ". Prescriber "
        + prescriber
        + ". Directions: "
        + sig
        + ". Quantity "
        + str(qty)
        + " "
        + unit
        + ". Days supply "
        + str(days)
        + "."
    )
    bodies = [
        drug + " " + strength + ". " + carrier + " " + detail,
        strength + " " + drug + ". " + carrier + " " + detail,
        drug + " | " + strength + " | " + carrier + " " + detail,
        "Item " + drug + ", " + strength + ". " + carrier + " " + detail,
        carrier + " Product " + drug + " " + strength + ". " + detail,
        "Product " + drug + " at " + strength + ". " + carrier + " " + detail,
        drug + " [" + strength + "]. " + carrier + " " + detail,
        "(" + strength + ") " + drug + ". " + carrier + " " + detail,
        drug + " -- " + strength + ". " + carrier + " " + detail,
        carrier + " " + strength + " of " + drug + ". " + detail,
    ]
    return "- " + bodies[style]


def section_txs(style, txs, cues, flavor):
    lines = [TX_HEADERS[style]]
    i = 0
    while i < len(txs):
        lines.append(
            format_tx(
                style,
                txs[i],
                cues[i],
                flavor["rxns"][i],
                flavor["sigs"][i],
                flavor["qtys"][i],
                flavor["days"][i],
                flavor["prescriber"],
            )
        )
        i += 1
    return lines


def section_foot(style, flavor, name):
    return [
        "Pharmacist verification: pending",
        "Counseling offered at pickup.",
        CLOSERS[style],
        "End of packet " + flavor["packet"] + " for " + name + ".",
    ]


def render(style, facts, profile_cue, event_cues, flavor):
    parts = {
        "head": section_head(style, flavor),
        "purpose": section_purpose(style, facts["profile_status"]),
        "who": section_who(style, facts, flavor),
        "lookup": section_lookup(style, profile_cue, facts["profile_status"]),
        "meds": section_meds(style, facts["current_meds"]),
        "txs": section_txs(style, facts["transactions"], event_cues, flavor),
        "foot": section_foot(style, flavor, facts["patient_name"]),
    }
    chunks = []
    for key in ORDERS[style]:
        chunks.append(NL.join(parts[key]))
    return (NL + NL).join(chunks) + NL


def check_id(row_id):
    if not row_id.startswith("v-"):
        raise RuntimeError("id prefix")
    rest = row_id[2:]
    if rest == "" or len(rest) > 40:
        raise RuntimeError("id length")
    for ch in rest:
        if not (ch.isalnum() or ch == "-"):
            raise RuntimeError("id char")


def check_phrase(phrase):
    if not isinstance(phrase, str) or phrase.strip() == "" or phrase != phrase.strip():
        raise RuntimeError("bad string fact")
    if "  " in phrase or NL in phrase:
        raise RuntimeError("bad string fact")


def check_row(row, profile_cue, event_cues):
    text = row["input"]
    facts = row["facts"]
    if set(facts.keys()) != {"patient_name", "profile_status", "current_meds", "transactions"}:
        raise RuntimeError("fact keys")
    check_id(row["id"])
    if row["sample_no"] != SAMPLE_NO:
        raise RuntimeError("sample")
    if "expected" in row:
        raise RuntimeError("expected key")
    name = facts["patient_name"]
    check_phrase(name)
    if not stated(text, name):
        raise RuntimeError("name missing")
    status = facts["profile_status"]
    if status not in PROFILE_CUES:
        raise RuntimeError("status")
    if status == "no_profile" and facts["current_meds"]:
        raise RuntimeError("new patient with meds")
    if status == "profile_on_file" and not facts["current_meds"]:
        raise RuntimeError("existing without meds")
    for phrase in PROFILE_CUES[status]:
        present = stated(text, phrase)
        if phrase == profile_cue and not present:
            raise RuntimeError("missing profile cue")
        if phrase != profile_cue and present:
            raise RuntimeError("extra profile cue")
    for other_status, phrases in PROFILE_CUES.items():
        if other_status == status:
            continue
        for phrase in phrases:
            if stated(text, phrase):
                raise RuntimeError("cross profile cue")
    if not isinstance(facts["current_meds"], list) or not isinstance(facts["transactions"], list):
        raise RuntimeError("lists")
    if not facts["transactions"]:
        raise RuntimeError("no events")
    for med in facts["current_meds"]:
        if set(med.keys()) != {"drug", "strength"}:
            raise RuntimeError("med keys")
        check_phrase(med["drug"])
        check_phrase(med["strength"])
        if med["drug"] not in DRUGS or med["strength"] not in STRENGTHS:
            raise RuntimeError("med value")
        if not stated(text, med["drug"]) or not stated(text, med["strength"]):
            raise RuntimeError("med missing")
    used_cues = []
    for cue in event_cues:
        if cue not in used_cues:
            used_cues.append(cue)
    implied_refill = "refill request" in used_cues and "refill" not in used_cues
    for event, phrases in EVENT_CUES.items():
        for phrase in phrases:
            need = phrase in used_cues or (phrase == "refill" and implied_refill)
            present = stated(text, phrase)
            if need and not present:
                raise RuntimeError("missing event cue")
            if not need and present:
                raise RuntimeError("extra event cue")
    for tx in facts["transactions"]:
        if set(tx.keys()) != {"drug", "strength", "event"}:
            raise RuntimeError("tx keys")
        check_phrase(tx["drug"])
        check_phrase(tx["strength"])
        if tx["drug"] not in DRUGS or tx["strength"] not in STRENGTHS:
            raise RuntimeError("tx value")
        if tx["event"] not in EVENT_CUES:
            raise RuntimeError("event")
        if not stated(text, tx["drug"]) or not stated(text, tx["strength"]):
            raise RuntimeError("tx missing")
    for token in (
        "no_profile",
        "profile_on_file",
        "new_prescription",
        "dose_change",
        "patient_name",
        "current_meds",
        "profile_status",
        "transactions",
        "sample_no",
    ):
        if token in text:
            raise RuntimeError("schema leak")


def check_set(rows):
    seen_ids = set()
    seen_inputs = set()
    counts = {}
    for row in rows:
        if row["id"] in seen_ids:
            raise RuntimeError("duplicate id")
        seen_ids.add(row["id"])
        folded = fold_text(row["input"])
        if folded in seen_inputs:
            raise RuntimeError("duplicate input")
        seen_inputs.add(folded)
        key = normalize_wording(row["input"])
        counts[key] = counts.get(key, 0) + 1
    if len(rows) >= 2:
        for count in counts.values():
            if count * 2 > len(rows):
                raise RuntimeError("wording variety")
    if len(rows) >= 10:
        statuses = set()
        events = set()
        for row in rows:
            statuses.add(row["facts"]["profile_status"])
            for tx in row["facts"]["transactions"]:
                events.add(tx["event"])
        if "no_profile" not in statuses or "profile_on_file" not in statuses:
            raise RuntimeError("profile status coverage")
        for event in ("new_prescription", "refill", "dose_change", "discontinued"):
            if event not in events:
                raise RuntimeError("event coverage")


def generate(seed, per_task):
    draw = Draw(seed)
    offset = draw.below(10)
    used_names = set()
    rows = []
    i = 0
    while i < per_task:
        spec = SPECS[i % 10]
        style = (i + offset) % 10
        name = make_name(draw, i, used_names)
        meds, txs = build_meds(draw, spec)
        apply_unit_edges(i, meds, txs)
        status = spec["status"]
        profile_cue = PROFILE_CUES[status][(i + offset) % 2]
        event_cues = []
        t_i = 0
        for tx in txs:
            event_cues.append(EVENT_CUES[tx["event"]][(i + t_i + offset) % 2])
            t_i += 1
        flavor = build_flavor(draw, i, name, len(txs))
        facts = {
            "patient_name": name,
            "profile_status": status,
            "current_meds": meds,
            "transactions": txs,
        }
        text = render(style, facts, profile_cue, event_cues, flavor)
        row = {
            "id": f"v-t772-{i:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        check_row(row, profile_cue, event_cues)
        rows.append(row)
        i += 1
    check_set(rows)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    rows = generate(str(args.seed), args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row))
        sys.stdout.write(NL)


if __name__ == "__main__":
    main()
