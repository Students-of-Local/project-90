import argparse
import hashlib
import json
import sys


SAMPLE_NO = 772

NAMES = [
    "Helen Pember", "Jonas Okada", "Ellis Herrin", "Nora Dalca", "Caleb Morel",
    "Omar Krantz", "Lila Solano", "Seth Pfeiffer", "Amina Adeyemi", "Hugo Novak",
    "Greta Brennan", "Ivan Cho", "Willa Elwood", "Nico Santos", "Sara Berg",
    "Felix Malik", "Ruth Ibanez", "Priya Voss", "Leah Okonkwo", "Edwin Choate",
    "Marisol Trent", "Patrick Keene", "Doris Lang", "Yusuf Rahman",
]

DRUGS = [
    ("Lisinopril", ["5 mg", "10 mg", "20 mg", "40 mg"]),
    ("Metformin", ["500 mg", "850 mg", "1000 mg"]),
    ("Atorvastatin", ["10 mg", "20 mg", "40 mg", "80 mg"]),
    ("Amlodipine", ["5 mg", "10 mg"]),
    ("Sertraline", ["25 mg", "50 mg", "100 mg"]),
    ("Levothyroxine", ["25 mcg", "50 mcg", "75 mcg", "88 mcg", "100 mcg", "125 mcg", "150 mcg"]),
    ("Albuterol", ["90 mcg", "180 mcg"]),
    ("Omeprazole", ["20 mg", "40 mg"]),
    ("Losartan", ["25 mg", "50 mg", "100 mg"]),
    ("Gabapentin", ["100 mg", "300 mg", "400 mg", "600 mg"]),
    ("Warfarin", ["1 mg", "2 mg", "5 mg"]),
    ("Metoprolol", ["25 mg", "50 mg", "100 mg"]),
    ("Furosemide", ["20 mg", "40 mg", "80 mg"]),
    ("Montelukast", ["4 mg", "5 mg", "10 mg"]),
    ("Pantoprazole", ["20 mg", "40 mg"]),
    ("Rosuvastatin", ["5 mg", "10 mg", "20 mg", "40 mg"]),
    ("Escitalopram", ["5 mg", "10 mg", "20 mg"]),
    ("Trazodone", ["50 mg", "100 mg", "150 mg"]),
    ("Prednisone", ["5 mg", "10 mg", "20 mg", "50 mg"]),
    ("Glipizide", ["5 mg", "10 mg"]),
    ("Duloxetine", ["20 mg", "30 mg", "60 mg"]),
    ("Famotidine", ["20 mg", "40 mg"]),
    ("Spironolactone", ["25 mg", "50 mg", "100 mg"]),
    ("Allopurinol", ["100 mg", "300 mg"]),
    ("Fluticasone", ["50 mcg", "100 mcg", "250 mcg"]),
    ("Budesonide", ["90 mcg", "180 mcg"]),
    ("Clopidogrel", ["75 mg", "300 mg"]),
]

ALLERGENS = [
    ("Sulfamethoxazole", ["400 mg", "800 mg"]),
    ("Penicillin", ["250 mg", "500 mg"]),
    ("Codeine", ["15 mg", "30 mg"]),
    ("Aspirin", ["81 mg", "325 mg"]),
    ("Ibuprofen", ["200 mg", "400 mg", "600 mg", "800 mg"]),
    ("Cephalexin", ["250 mg", "500 mg"]),
    ("Ciprofloxacin", ["250 mg", "500 mg", "750 mg"]),
    ("Erythromycin", ["250 mg", "500 mg"]),
    ("Naproxen", ["250 mg", "500 mg"]),
    ("Tramadol", ["50 mg", "100 mg"]),
]

PROFILE_CUES = {
    "no": ["no profile on file", "new patient registration"],
    "yes": ["existing profile on file", "returning patient"],
}
ORDER_CUES = {
    "new_rx": ["new prescription", "new Rx"],
    "refill": ["refill", "refill request"],
    "dose_change": ["dose change", "strength change"],
    "discontinue": ["discontinue", "stop order"],
}

SITES = [
    ("HARBOR LANE PHARMACY", "Marrow, Ohio", "1400 Wharf Road", "Fax transcription for the profile bench"),
    ("CEDAR POST APOTHECARY", "Pellam, Iowa", "88 Cedar Post Road", "Workstation print of the medication list"),
    ("MILLWRIGHT DRUG", "Sable Fork, Vermont", "15 Mill Street", "Long-term care change sheet"),
    ("NORTH WHARF PHARMACY", "Glen Harbor, Michigan", "420 North Wharf", "Clinic packet transcribed at the counter"),
    ("ORCHARD BENCH PHARMACY", "Red Hollow, Kansas", "9 Orchard Bench", "Ticket stack for the profile desk"),
    ("KESTREL COMMUNITY PHARMACY", "Low Ridge, Maine", "220 Low Ridge Road", "Mail-order profile amendment"),
    ("BRIGHTWATER PHARMACY", "Copper Bend, Idaho", "64 Copper Bend", "Stop and change batch"),
    ("RED CLAY DRUGS", "West Marlin, Oregon", "301 West Marlin", "Medication reconciliation worksheet"),
    ("LANTERN HILL PHARMACY", "Quiet Cove, Delaware", "12 Quiet Cove", "Chart with a blank medication roster"),
    ("FIELDING PARK PHARMACY", "Ash Meadow, Wyoming", "77 Ash Meadow", "Daily profile register"),
]
OPEN_LINE = [
    "Open a profile and write down the medications taken.",
    "Create the chart and file each medication taken.",
    "Start the medication list from this intake packet.",
    "Record the medications taken for this first chart.",
    "File a medication list for this person today.",
    "Build the profile medication list from the attached requests.",
    "Enter the medications taken onto a blank chart.",
    "Make the profile and list every medication taken.",
    "Put the medication list on a new chart.",
    "Write the medications taken into the profile.",
]
KEEP_LINE = [
    "Keep the profile current, including the medications taken.",
    "Revise the list of medications taken on this chart.",
    "Post these requests on the profile medication list.",
    "Update the medications this person takes.",
    "Maintain the profile and the medication list.",
    "Reconcile the medications taken with the requests below.",
    "Apply the basket to the stored list of medications taken.",
    "Change the profile medication list as the requests say.",
    "Keep the medications taken on this chart correct.",
    "Work the profile list of medications taken.",
]
CLOSINGS = [
    "Bench release pending a pharmacist check.",
    "Filed in the profile drawer after posting.",
    "Technician copy, not a label.",
    "Scan this page into the chart.",
    "Hold the paper with the profile.",
    "Night basket, profile desk.",
    "Do not hand this page to the patient.",
    "Attach this page to the chart.",
    "Profile desk copy.",
    "End of transcription.",
]
SECTION_ORDER = ["OAPD", "APDO", "ADOP", "POAD", "OPDA", "DOAP", "PAOD", "DPOA", "AODP", "ODPA"]
DEMO_ORDER = [
    ("date", "id", "cue", "name"),
    ("name", "id", "cue", "date"),
    ("cue", "name", "date", "id"),
    ("id", "date", "name", "cue"),
    ("name", "date", "id", "cue"),
    ("date", "name", "cue", "id"),
    ("id", "name", "date", "cue"),
    ("cue", "date", "id", "name"),
    ("name", "cue", "id", "date"),
    ("id", "cue", "date", "name"),
]
NAME_LABEL = [
    "Legal name", "Person", "Patient name", "Name on the chart", "Full name",
    "Profile name", "Written name", "Name", "Patient", "Chart name",
]
ID_LABEL = [
    "Chart", "Patient ID", "Profile key", "ID on the sheet", "Record key",
    "Patient key", "File id", "ID", "Chart id", "Patient number",
]
DATE_LABEL = [
    "Update date", "Date of update", "Profile update", "Updated on", "Update written",
    "Chart update", "Update posted", "Date updated", "Update day", "Record update",
]
CUE_LABEL = [
    "Marker", "File note", "Chart flag", "Visit kind", "Profile flag",
    "How the chart stands", "File status", "Chart standing", "Status line", "File marker",
]
ALLERGY_HEAD = [
    "Allergy block", "Known drug allergies", "Sensitivities recorded", "Adverse drug names",
    "Allergy roster", "Drug allergy entries", "Sensitivity list", "Allergen names supplied",
    "Charted allergies", "Names of drug allergies",
]
EMPTY_ALLERGY = [
    "None reported on this sheet", "No allergens were named", "Allergy names: none",
    "No drug allergy was given", "None listed", "No known drug allergy was written down",
    "Allergy roster empty", "No allergen name appears", "Nothing was entered for allergies",
    "No allergy name was supplied",
]
PROFILE_HEAD = [
    "Medications stored before this packet", "List of medications taken",
    "Roster already kept for this person", "Medications on the chart",
    "What this person is taking", "Stored medication lines",
    "Profile medication roster", "Medications taken, as filed",
    "Lines on the medication list", "Current taken-medication rows",
]
EMPTY_PROFILE = [
    "No medication lines are stored", "Nothing is filed under medications taken",
    "The roster of medications taken is blank", "No current medication was on the chart",
    "Medication list has no rows", "No stored medication lines",
    "Profile medication roster is empty", "No medications taken were filed",
    "The medication list has no entries", "No taken-medication rows are present",
]
ORDER_HEAD = [
    "Tickets to apply", "Orders in the basket", "Requests attached", "Items for the technician",
    "Work to post on the profile", "Order log", "Changes handed to the bench",
    "Requested medication actions", "Scripts and changes", "Posting queue",
]


def mix(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


class Seq(object):
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def draw(self):
        value = mix(self.seed, self.n)
        self.n += 1
        return value

    def randint(self, lo, hi):
        return lo + self.draw() % (hi - lo + 1)

    def choice(self, seq):
        return seq[self.randint(0, len(seq) - 1)]

    def shuffle(self, seq):
        items = list(seq)
        for i in range(len(items) - 1, 0, -1):
            j = self.randint(0, i)
            items[i], items[j] = items[j], items[i]
        return items


def fail(msg):
    sys.stderr.write(msg + "\n")
    raise SystemExit(1)


def med(drug, strength):
    return {"drug": drug, "strength": strength}


def rx(drug, strength, kind):
    return {"drug": drug, "strength": strength, "order_type": kind}


def other_strength(rng, options, current):
    return rng.choice([item for item in options if item != current])


def scenario(rng, kind):
    drugs = rng.shuffle(DRUGS)
    allergens = rng.shuffle(ALLERGENS)
    di = 0
    ai = 0

    def drug():
        nonlocal di
        item = drugs[di]
        di += 1
        return item

    def allergen():
        nonlocal ai
        item = allergens[ai]
        ai += 1
        return item

    if kind == 0:
        a, b = drug(), drug()
        allergies, profile, orders, on_file = [], [], [
            rx(a[0], rng.choice(a[1]), "new_rx"),
            rx(b[0], rng.choice(b[1]), "new_rx"),
        ], "no"
    elif kind == 1:
        al, d = allergen(), drug()
        allergies, profile, orders, on_file = [al[0]], [], [
            rx(d[0], rng.choice(d[1]), "new_rx"),
            rx(al[0], rng.choice(al[1]), "new_rx"),
        ], "no"
    elif kind == 2:
        a, b, c = drug(), drug(), drug()
        allergies, profile, orders, on_file = [], [], [
            rx(a[0], rng.choice(a[1]), "new_rx"),
            rx(b[0], rng.choice(b[1]), "refill"),
            rx(c[0], rng.choice(c[1]), "discontinue"),
        ], "no"
    elif kind == 3:
        al1, al2 = allergen(), allergen()
        a, b, c = drug(), drug(), drug()
        allergies, profile, orders, on_file = [al1[0], al2[0]], [], [
            rx(a[0], rng.choice(a[1]), "new_rx"),
            rx(b[0], rng.choice(b[1]), "new_rx"),
            rx(c[0], rng.choice(c[1]), "new_rx"),
        ], "no"
    elif kind == 4:
        al = allergen()
        a, b, c, d, e = drug(), drug(), drug(), drug(), drug()
        sa, sb, sc = rng.choice(a[1]), rng.choice(b[1]), rng.choice(c[1])
        allergies = [al[0]]
        profile = [med(a[0], sa), med(b[0], sb), med(c[0], sc)]
        orders = [
            rx(a[0], other_strength(rng, a[1], sa), "dose_change"),
            rx(b[0], sb, "refill"),
            rx(c[0], sc, "discontinue"),
            rx(d[0], rng.choice(d[1]), "new_rx"),
            rx(al[0], rng.choice(al[1]), "new_rx"),
            rx(e[0], rng.choice(e[1]), "refill"),
        ]
        on_file = "yes"
    elif kind == 5:
        a, b, c = drug(), drug(), drug()
        sa, sb, sc = rng.choice(a[1]), rng.choice(b[1]), rng.choice(c[1])
        allergies = []
        profile = [med(a[0], sa), med(b[0], sb), med(c[0], sc)]
        orders = [rx(a[0], sa, "new_rx"), rx(b[0], sb, "refill")]
        on_file = "yes"
    elif kind == 6:
        al = allergen()
        a, b = drug(), drug()
        sal, sa, sb = rng.choice(al[1]), rng.choice(a[1]), rng.choice(b[1])
        allergies = [al[0]]
        profile = [med(al[0], sal), med(a[0], sa), med(b[0], sb)]
        orders = [
            rx(al[0], sal, "discontinue"),
            rx(a[0], sa, "discontinue"),
            rx(b[0], sb, "discontinue"),
        ]
        on_file = "yes"
    elif kind == 7:
        a, b, c = drug(), drug(), drug()
        sa, sb = rng.choice(a[1]), rng.choice(b[1])
        allergies = []
        profile = [med(a[0], sa), med(b[0], sb)]
        orders = [
            rx(a[0], other_strength(rng, a[1], sa), "dose_change"),
            rx(b[0], other_strength(rng, b[1], sb), "dose_change"),
            rx(c[0], rng.choice(c[1]), "new_rx"),
        ]
        on_file = "yes"
    elif kind == 8:
        al = allergen()
        a, b = drug(), drug()
        allergies = [al[0]]
        profile = []
        orders = [
            rx(a[0], rng.choice(a[1]), "new_rx"),
            rx(b[0], rng.choice(b[1]), "new_rx"),
        ]
        on_file = "yes"
    else:
        al1, al2 = allergen(), allergen()
        a, b, c, d, e = drug(), drug(), drug(), drug(), drug()
        sal = rng.choice(al1[1])
        sa, sb, sc = rng.choice(a[1]), rng.choice(b[1]), rng.choice(c[1])
        allergies = [al1[0], al2[0]]
        profile = [med(al1[0], sal), med(a[0], sa), med(b[0], sb), med(c[0], sc)]
        orders = [
            rx(al1[0], sal, "refill"),
            rx(a[0], other_strength(rng, a[1], sa), "dose_change"),
            rx(e[0], rng.choice(e[1]), "discontinue"),
            rx(d[0], rng.choice(d[1]), "new_rx"),
        ]
        on_file = "yes"
    return on_file, rng.shuffle(allergies), rng.shuffle(profile), rng.shuffle(orders)


def order_cues(orders, index):
    seen = {}
    cues = []
    for item in orders:
        kind = item["order_type"]
        used = seen.get(kind, 0)
        cues.append(ORDER_CUES[kind][(used + index) % 2])
        seen[kind] = used + 1
    return cues


def order_line(item, cue, style):
    drug, strength = item["drug"], item["strength"]
    if style == 0:
        return cue + " :: " + drug + " " + strength
    if style == 1:
        return drug + " " + strength + " // " + cue
    if style == 2:
        return drug + " / " + cue + " / " + strength
    if style == 3:
        return strength + " ; " + cue + " ; " + drug
    if style == 4:
        return drug + " | " + strength + " | " + cue
    if style == 5:
        return cue + " -- " + strength + " -- " + drug
    if style == 6:
        return drug + ", " + strength + ", " + cue
    if style == 7:
        return "Requested " + strength + " for " + drug + ". Action " + cue + "."
    if style == 8:
        return drug + " (" + strength + ") marked " + cue
    return "[" + cue + "] " + strength + " " + drug


def profile_line(item, style):
    drug, strength = item["drug"], item["strength"]
    if style == 0:
        return drug + " " + strength
    if style == 1:
        return strength + " | " + drug
    if style == 2:
        return drug + ": " + strength
    if style == 3:
        return strength + " of " + drug
    if style == 4:
        return drug + " @ " + strength
    if style == 5:
        return drug + " -- " + strength
    if style == 6:
        return strength + " (" + drug + ")"
    if style == 7:
        return "Taking " + drug + " at " + strength
    if style == 8:
        return drug + " listed at " + strength
    return strength + " " + drug


def birth_date(rng, style):
    if style not in (1, 4, 7):
        return None
    year = rng.randint(1946, 1998)
    month = rng.randint(1, 12)
    day = rng.randint(1, 28)
    return f"{year:04d}-{month:02d}-{day:02d}"


def demographics(facts, cue, style, birth):
    values = {
        "name": (NAME_LABEL[style], facts["patient_name"]),
        "id": (ID_LABEL[style], facts["patient_id"]),
        "date": (DATE_LABEL[style], facts["update_date"]),
        "cue": (CUE_LABEL[style], cue),
    }
    lines = []
    if birth is not None:
        lines.append("Birth date: " + birth)
    for key in DEMO_ORDER[style]:
        label, value = values[key]
        lines.append(label + ": " + value)
    return lines


def allergy_section(facts, style):
    lines = [ALLERGY_HEAD[style]]
    names = facts["allergies"]
    if not names:
        lines.append(EMPTY_ALLERGY[style])
    elif style % 2 == 0:
        lines.extend(names)
    else:
        lines.append(" ; ".join(names))
    return lines


def profile_section(facts, style):
    lines = [PROFILE_HEAD[style]]
    rows = facts["profile_list"]
    if not rows:
        lines.append(EMPTY_PROFILE[style])
    else:
        for item in rows:
            lines.append(profile_line(item, style))
    return lines


def order_section(facts, cues, style):
    lines = [ORDER_HEAD[style]]
    rows = facts["new_orders"]
    if not rows:
        lines.append("No requests are attached")
    else:
        for item, cue in zip(rows, cues):
            lines.append(order_line(item, cue, style))
    return lines


def render(style, facts, cue, cues, birth):
    store, place, street, desk = SITES[style]
    job = OPEN_LINE[style] if facts["profile_on_file"] == "no" else KEEP_LINE[style]
    sections = {
        "D": demographics(facts, cue, style, birth),
        "A": allergy_section(facts, style),
        "P": profile_section(facts, style),
        "O": order_section(facts, cues, style),
    }
    lines = [store, place, "Street: " + street, desk, job]
    for key in SECTION_ORDER[style]:
        lines.append("")
        lines.extend(sections[key])
    lines.append("")
    lines.append(CLOSINGS[style])
    return "\n".join(lines)


def extra_name(index):
    alphabet = "ABCDEFGHJKLMNPRSTUVWXYZ"
    first = alphabet[index % len(alphabet)]
    second = alphabet[(index // len(alphabet)) % len(alphabet)]
    return "Casey " + first + second + "mill"


def build_rows(seed, per_task):
    rng = Seq(seed)
    names = rng.shuffle(NAMES)
    rows = []
    used_ids = set()
    for index in range(per_task):
        style = index % 10
        name = names[index] if index < len(names) else extra_name(index)
        on_file, allergies, profile, orders = scenario(rng, style)
        number = rng.randint(10000, 99999)
        while number in used_ids:
            number = 10000 + (number + 1) % 90000
        used_ids.add(number)
        year = rng.randint(2024, 2026)
        month = rng.randint(1, 12)
        day = rng.randint(1, 28)
        facts = {
            "patient_name": name,
            "patient_id": f"PT-{number}",
            "profile_on_file": on_file,
            "update_date": f"{year:04d}-{month:02d}-{day:02d}",
            "allergies": allergies,
            "profile_list": profile,
            "new_orders": orders,
        }
        cue = PROFILE_CUES[on_file][index % 2]
        cues = order_cues(orders, index)
        text = render(style, facts, cue, cues, birth_date(rng, style))
        rows.append({
            "id": f"v-t772-{index:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    return rows


def bounded(text, phrase, ignore_case):
    if not phrase.strip():
        return False
    hay = text.lower() if ignore_case else text
    needle = phrase.lower() if ignore_case else phrase
    start = 0
    while True:
        at = hay.find(needle, start)
        if at < 0:
            return False
        end = at + len(needle)
        before_ok = at == 0 or not hay[at - 1].isalnum()
        after_ok = end == len(hay) or not hay[end].isalnum()
        if before_ok and after_ok:
            return True
        start = at + 1


def count_bounded(text, phrase):
    hay = text.lower()
    needle = phrase.lower()
    found = 0
    start = 0
    while True:
        at = hay.find(needle, start)
        if at < 0:
            return found
        end = at + len(needle)
        before_ok = at == 0 or not hay[at - 1].isalnum()
        after_ok = end == len(hay) or not hay[end].isalnum()
        if before_ok and after_ok:
            found += 1
            start = end
        else:
            start = at + 1


def input_template(text):
    replaced = []
    in_digits = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                replaced.append("0")
                in_digits = True
        else:
            in_digits = False
            replaced.append(ch)
    raw = "".join(replaced)
    out = []
    in_space = False
    for ch in raw:
        if ch.isspace():
            if not in_space:
                out.append(" ")
                in_space = True
        else:
            in_space = False
            out.append(ch)
    return "".join(out)


def folded(text):
    return " ".join(text.lower().split())


def audit(rows):
    if len(rows) >= 2:
        profiles = {row["facts"]["profile_on_file"] for row in rows}
        kinds = {item["order_type"] for row in rows for item in row["facts"]["new_orders"]}
        if len(rows) >= 10 and (profiles != {"yes", "no"} or len(kinds) < 4):
            fail("enum coverage failed")
        shared = {}
        for row in rows:
            key = input_template(row["input"])
            shared[key] = shared.get(key, 0) + 1
        if max(shared.values()) > len(rows) // 2:
            fail("template variety failed")
    seen_ids = set()
    seen_inputs = set()
    catalog = [name for name, _opts in DRUGS] + [name for name, _opts in ALLERGENS]
    profile_phrases = [phrase for group in PROFILE_CUES.values() for phrase in group]
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            fail("row keys failed")
        ident = row["id"]
        if ident[:2] != "v-" or not (1 <= len(ident) - 2 <= 40):
            fail("id failed")
        facts = row["facts"]
        if set(facts) != {
            "patient_name", "patient_id", "profile_on_file", "update_date",
            "allergies", "profile_list", "new_orders",
        }:
            fail("facts keys failed")
        text = row["input"]
        if ident in seen_ids or folded(text) in seen_inputs:
            fail("duplicate row")
        seen_ids.add(ident)
        seen_inputs.add(folded(text))
        if facts["profile_on_file"] == "no" and facts["profile_list"]:
            fail("new chart has a stored list")
        strings = [facts["patient_name"], facts["patient_id"], facts["update_date"]]
        strings.extend(facts["allergies"])
        for item in facts["profile_list"]:
            strings.extend([item["drug"], item["strength"]])
        for item in facts["new_orders"]:
            strings.extend([item["drug"], item["strength"]])
        for value in strings:
            if not value.strip() or not bounded(text, value, False):
                fail("string fact missing")
        cue = PROFILE_CUES[facts["profile_on_file"]][int(ident.rsplit("-", 1)[1]) % 2]
        if not bounded(text, cue, True):
            fail("profile cue missing")
        for phrase in profile_phrases:
            if phrase != cue and count_bounded(text, phrase):
                fail("opposite profile cue in input")
        mentioned = set(facts["allergies"])
        mentioned.update(item["drug"] for item in facts["profile_list"])
        mentioned.update(item["drug"] for item in facts["new_orders"])
        for name in catalog:
            if name not in mentioned and bounded(text, name, False):
                fail("extra drug name")
        order_names = [item["drug"] for item in facts["new_orders"]]
        if len(order_names) != len(set(order_names)):
            fail("duplicate order drug")
        profile_names = [item["drug"] for item in facts["profile_list"]]
        if len(profile_names) != len(set(name.lower() for name in profile_names)):
            fail("duplicate profile drug")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 0:
        fail("per-task must be >= 0")
    rows = build_rows(args.seed, args.per_task)
    audit(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
