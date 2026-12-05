import argparse
import hashlib
import json
import sys

SAMPLE_NO = 794

PROCEDURES = [
    "Chest CT with contrast",
    "Right knee MRI without contrast",
    "Abdominal ultrasound",
    "Lumbar spine radiograph",
    "CT angiography of the head",
    "Bilateral screening mammogram",
    "Fluoroscopic barium swallow",
    "Thyroid ultrasound",
    "Pelvic MRI with contrast",
    "Portable chest radiograph",
    "MR cholangiopancreatography",
    "Left shoulder arthrogram",
    "Renal ultrasound",
    "CT pulmonary angiogram",
    "Whole-body bone scan",
    "Noncontrast head CT",
    "Cervical spine MRI",
    "Right upper quadrant ultrasound",
    "Ventilation perfusion lung scan",
    "Two-view hip radiograph",
]
RADIOLOGISTS = [
    "Dr. Helen Cho",
    "Dr. Mateo Ruiz",
    "Dr. Clara Ibarra",
    "Dr. Jonah Soltesz",
    "Dr. Ingrid Briggs",
    "Dr. Owen Farooq",
    "Dr. Yasmin Bretz",
    "Dr. Colin Kemal",
    "Dr. Ruth Lang",
    "Dr. Peter Adler",
    "Dr. Naomi Drummond",
    "Dr. Felix Okada",
]
SITES = [
    "Northline Imaging Pavilion",
    "Cedar Annex Radiology",
    "Millwright Community Hospital",
    "Redcedar Diagnostic Center",
    "Oakbend Outpatient Imaging",
    "Fairlane Memorial Imaging",
    "Westfield Regional Medical Center",
    "Brookhaven Imaging Suite",
    "Lantern Hill Hospital",
    "Copperline Medical Plaza",
]
ROOMS = [
    "North Bay",
    "East Bay",
    "West Bay",
    "South Bay",
    "Inner Bay",
    "Outer Bay",
    "Window Bay",
    "Corridor Bay",
    "End Bay",
    "Side Bay",
]
TECHS = [
    "Maya Ellison",
    "Chris Adelman",
    "Robin Sato",
    "Evan Brooks",
    "Priya Shah",
    "Lila Ortega",
    "Samir Dutta",
    "Greta Holm",
    "Noah Pell",
    "Willa Trent",
]
REFERRERS = [
    "Jordan Hale",
    "Pat Moretti",
    "Alex Santos",
    "Riley Chen",
    "Soren Lind",
    "Quinn Blake",
    "Morgan Kaplan",
    "Casey Marlow",
    "Avery Nyberg",
    "Drew Crowe",
]
INDICATIONS = [
    "cough for several weeks",
    "pain after a twist",
    "discomfort under the right ribs",
    "chronic low back pain",
    "sudden headache",
    "a routine visit",
    "difficulty swallowing solids",
    "a palpable nodule in the neck",
    "lower abdominal pain",
    "shortness of breath",
    "follow-up of a known liver lesion",
    "pain that limits lifting",
    "flank pain",
    "tightness on exertion",
    "a survey before therapy",
]
SCANNERS = [
    "Siemens Force gantry",
    "GE Revolution gantry",
    "Philips Ingenia gantry",
    "Canon Aquilion gantry",
    "Hologic Selenia unit",
    "backup gantry",
]
JACKETS = [
    "cedar folder",
    "maple folder",
    "birch folder",
    "alder folder",
    "spruce folder",
    "holly folder",
    "aspen folder",
    "poplar folder",
    "willow folder",
    "rowan folder",
    "yew folder",
    "larch folder",
]
PERF_VALUES = ["completed", "partial", "cancelled"]
INTERP_VALUES = ["normal", "abnormal", "indeterminate"]
OUT_VALUES = ["no complication", "minor complication", "major complication"]
PERF_CUES = {
    "completed": ["completed", "performed in full"],
    "partial": ["partially performed", "partial"],
    "cancelled": ["cancelled", "aborted"],
}
INTERP_CUES = {
    "normal": ["interpretation normal", "unremarkable"],
    "abnormal": ["interpretation abnormal", "abnormal findings"],
    "indeterminate": ["indeterminate", "inconclusive"],
}
OUT_CUES = {
    "no complication": ["no complications", "uneventful"],
    "minor complication": ["minor complication"],
    "major complication": ["major complication", "serious adverse event"],
}
PERF_EXTRA = {
    "completed": "Every sequence requested on the order was stored.",
    "partial": "Some sequences were not stored.",
    "cancelled": "The patient left the department before further images were stored.",
}
OUT_EXTRA = {
    "no complication": "Vital signs on departure were charted by the technologist.",
    "minor complication": "The patient was observed in the department and then discharged.",
    "major complication": "The charge nurse was called to the room and a safety report was opened.",
}
ARCHIVE = {
    "completed": "The image set was archived under the accession on this page.",
    "partial": "Only the images that were acquired were archived.",
    "cancelled": "No image set was archived for this visit.",
}
SYLLABLES = ("ka", "lo", "mi", "ne", "pa", "re", "su", "ti")


class Stream:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def integer(self):
        raw = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(raw, "big")

    def shuffle(self, items):
        out = list(items)
        for i in range(len(out) - 1, 0, -1):
            j = self.integer() % (i + 1)
            out[i], out[j] = out[j], out[i]
        return out


def folio(n):
    parts = []
    x = n + 1
    while x:
        parts.append(SYLLABLES[x % 8])
        x //= 8
    return "-".join(reversed(parts))


def with_commas(value):
    text = str(value)
    parts = []
    while text:
        parts.append(text[-3:])
        text = text[:-3]
    return ",".join(reversed(parts))


def cue_for(stream, table, value, n):
    options = table[value]
    return options[(stream.integer() + n) % len(options)]


def layout_dictation(c):
    return "\n".join([
        c["site"],
        "Department of Radiology",
        "Dictation draft released to the chart",
        f"File-room jacket: {c['jacket']}. Folio {c['folio']}.",
        f"Accession {c['acc']}. Medical record {c['mrn']}.",
        f"Patient age {c['age']}. Start time {c['slot']}.",
        f"Referring clinician {c['referrer']}.",
        f"Place {c['room']}. Equipment {c['scanner']}. Technologist {c['tech']}.",
        f"Reason for the examination: {c['indication']}.",
        c["archive"],
        f"Contrast volume {c['ml']} mL. Dose length product {c['dlp']}.",
        "This draft is the chart documentation for the procedure on this accession.",
        f"Examination title: {c['name']}.",
        f"Date of service: {c['date']}.",
        f"Reading radiologist: {c['rad']}.",
        f"Performance recorded on the draft: {c['pc']}.",
        c["perf_extra"],
        f"Impression recorded on the draft: {c['ic']}.",
        f"Outcome recorded on the draft: {c['oc']}.",
        c["out_extra"],
        "End of dictation draft.",
    ])


def layout_handoff(c):
    return "\n".join([
        f"Recovery handoff, {c['site']}",
        "Written for the floor team after the patient left the scanner.",
        f"File-room jacket: {c['jacket']}. Folio {c['folio']}.",
        f"What the floor needs to know about the course: {c['oc']}.",
        c["out_extra"],
        f"Radiologist still on the chart: {c['rad']}.",
        f"Wet read left at the desk: {c['ic']}.",
        f"How far the acquisition got: {c['pc']}.",
        c["perf_extra"],
        f"Wristband day: {c['date']}.",
        f"This handoff is for {c['name']}.",
        f"Accession {c['acc']}. Medical record {c['mrn']}. Age {c['age']}.",
        f"Slot {c['slot']}. Place {c['room']}. Equipment {c['scanner']}.",
        f"Technologist {c['tech']}. Referring clinician {c['referrer']}.",
        f"Reason: {c['indication']}.",
        f"Contrast volume {c['ml']} mL. Dose length product {c['dlp']}.",
        c["archive"],
        "This handoff carries the documentation the floor keeps for the procedure.",
    ])


def layout_register(c):
    rows = [
        ("Jacket", c["jacket"]),
        ("Folio", c["folio"]),
        ("Service date", c["date"]),
        ("Examination", c["name"]),
        ("Signing radiologist", c["rad"]),
        ("Extent of acquisition", c["pc"]),
        ("Dictated impression text", c["ic"]),
        ("Course after departure", c["oc"]),
        ("Accession", c["acc"]),
        ("Medical record", c["mrn"]),
        ("Age", c["age"]),
        ("Place", c["room"]),
        ("Equipment", c["scanner"]),
        ("Technologist", c["tech"]),
        ("Referrer", c["referrer"]),
        ("Reason", c["indication"]),
        ("Contrast mL", c["ml"]),
        ("Dose length product", c["dlp"]),
        ("Slot", c["slot"]),
    ]
    lines = [
        c["site"],
        "Daily procedure register, radiology department",
        "One entry from the book. Clerical fields sit under the clinical lines.",
        c["archive"],
        c["perf_extra"],
        c["out_extra"],
        "This register entry is the department record for the procedure.",
    ]
    lines.extend(f"{label}: {value}" for label, value in rows)
    return "\n".join(lines)


def layout_fax(c):
    return "\n".join([
        "FAX TRANSMITTAL",
        f"To the clinic of {c['referrer']}",
        f"From radiology records at {c['site']}",
        f"File-room jacket: {c['jacket']}. Folio {c['folio']}.",
        f"Please file this with medical record {c['mrn']}, accession {c['acc']}.",
        f"Patient age {c['age']}. Appointment slot {c['slot']}.",
        f"{c['rad']} read the study in the {c['room']} on the {c['scanner']}.",
        f"Technologist {c['tech']} was at the console.",
        f"The clinic reason was {c['indication']}.",
        f"Contrast volume {c['ml']} mL. Dose length product {c['dlp']}.",
        c["archive"],
        f"Service day on the fax: {c['date']}.",
        f"Examination named on the fax: {c['name']}.",
        f"Course named on the fax: {c['oc']}.",
        c["out_extra"],
        f"Impression named on the fax: {c['ic']}.",
        f"Performance named on the fax: {c['pc']}.",
        c["perf_extra"],
        "This fax is the copy of the documentation sent for the procedure.",
        "Call the reading room if the chart needs a correction.",
    ])


def layout_safety(c):
    return "\n".join([
        "RADIOLOGY SAFETY LOG",
        c["site"],
        f"File-room jacket: {c['jacket']}. Folio {c['folio']}.",
        f"Entry slot {c['slot']}.",
        f"Procedure involved: {c['name']}.",
        f"Person documenting: {c['rad']}.",
        f"Calendar day of the entry: {c['date']}.",
        f"Event classification in this log: {c['oc']}.",
        c["out_extra"],
        f"Extent written beside the event: {c['pc']}.",
        c["perf_extra"],
        f"Diagnostic comment written beside the event: {c['ic']}.",
        f"Accession {c['acc']}. Medical record {c['mrn']}. Age {c['age']}.",
        f"Place {c['room']}. Equipment {c['scanner']}. Technologist {c['tech']}.",
        f"Referring clinician {c['referrer']}. Reason: {c['indication']}.",
        f"Contrast volume {c['ml']} mL. Dose length product {c['dlp']}.",
        c["archive"],
        "This safety entry documents the procedure from arrival through departure.",
        "The log was closed after the patient left the department.",
    ])


def layout_minutes(c):
    return "\n".join([
        "READOUT CONFERENCE MINUTES",
        c["site"],
        f"Session day {c['date']}. File-room jacket: {c['jacket']}. Folio {c['folio']}.",
        f"Presenter {c['rad']} brought accession {c['acc']} from the {c['room']}.",
        f"The slide title was {c['name']}.",
        f"Technologist {c['tech']} had run the {c['scanner']} at {c['slot']}.",
        f"History on the slide: {c['indication']}. Age {c['age']}. Medical record {c['mrn']}.",
        f"Referring clinician {c['referrer']}. Contrast volume {c['ml']} mL. Dose length product {c['dlp']}.",
        c["archive"],
        f"The conference kept the performance wording {c['pc']}.",
        c["perf_extra"],
        f"The conference kept the impression wording {c['ic']}.",
        f"The conference kept the outcome wording {c['oc']}.",
        c["out_extra"],
        "These minutes document the procedure that was presented.",
        "No second case was on the agenda.",
    ])


def layout_addendum(c):
    return "\n".join([
        "ADDENDUM TO THE RADIOLOGY REPORT",
        c["site"],
        "This addendum records the final documentation and does not replace the images.",
        f"File-room jacket: {c['jacket']}. Folio {c['folio']}.",
        f"Examination named in the header being corrected: {c['name']}.",
        f"Original service date {c['date']}.",
        f"Performance wording after review: {c['pc']}.",
        c["perf_extra"],
        f"Outcome wording after review: {c['oc']}.",
        c["out_extra"],
        f"Addendum author {c['rad']}.",
        f"Impression wording after review: {c['ic']}.",
        f"Accession {c['acc']}. Medical record {c['mrn']}. Age {c['age']}. Slot {c['slot']}.",
        f"Place {c['room']}. Equipment {c['scanner']}. Technologist {c['tech']}.",
        f"Referring clinician {c['referrer']}. History: {c['indication']}.",
        f"Contrast volume {c['ml']} mL. Dose length product {c['dlp']}.",
        c["archive"],
        "This addendum is the final documentation for the procedure.",
        "End of addendum.",
    ])


def layout_worksheet(c):
    return "\n".join([
        "TECHNOLOGIST WORKSHEET",
        c["site"],
        f"File-room jacket: {c['jacket']}. Folio {c['folio']}.",
        "Study ordered",
        c["name"],
        "After the patient left the room",
        c["oc"],
        c["out_extra"],
        "Identifiers",
        f"Accession {c['acc']}",
        f"Medical record {c['mrn']}",
        f"Service day {c['date']}",
        f"Slot {c['slot']}",
        f"Place {c['room']}",
        f"Age {c['age']}",
        "People",
        f"Technologist {c['tech']}",
        f"Referring clinician {c['referrer']}",
        f"Radiologist who gave the wet read: {c['rad']}",
        "Acquisition",
        f"Equipment {c['scanner']}",
        f"Contrast volume {c['ml']} mL",
        f"Dose length product {c['dlp']}",
        f"Reason {c['indication']}",
        c["archive"],
        "Wet read",
        c["ic"],
        "Acquisition comment",
        c["pc"],
        c["perf_extra"],
        "This worksheet holds the documentation the radiologist signed for the procedure.",
    ])


def layout_letter(c):
    return "\n".join([
        c["site"],
        "Office of Radiology Records",
        f"File-room jacket: {c['jacket']}. Folio {c['folio']}.",
        f"Records received the chart for accession {c['acc']}, medical record {c['mrn']}.",
        f"The patient is {c['age']} years old and was sent by {c['referrer']} for {c['indication']}.",
        f"The visit used the {c['scanner']} in the {c['room']}. Technologist {c['tech']} started at {c['slot']}.",
        f"Contrast charted at {c['ml']} mL. The console listed dose length product {c['dlp']}.",
        c["archive"],
        c["perf_extra"],
        c["out_extra"],
        (
            f"{c['rad']} signed the chart on {c['date']} for {c['name']}. "
            f"The sign-out describes the acquisition as {c['pc']}, "
            f"gives the impression as {c['ic']}, "
            f"and records the later course as {c['oc']}."
        ),
        "This letter files the documentation for the procedure.",
        "Filed by the records desk for the reading room.",
    ])


def layout_abstract(c):
    return "\n".join([
        "RADIOLOGY CODING ABSTRACT",
        f"Facility {c['site']}",
        "The coder must keep the clinical lines below unchanged.",
        f"File-room jacket: {c['jacket']}. Folio {c['folio']}.",
        f"Patient age {c['age']}. Medical record {c['mrn']}. Accession {c['acc']}.",
        f"Appointment day {c['date']} at {c['slot']}.",
        f"Place {c['room']}. Equipment {c['scanner']}. Technologist {c['tech']}.",
        f"Ordering clinician {c['referrer']}. Reason {c['indication']}.",
        f"Contrast volume {c['ml']} mL. Dose length product {c['dlp']}.",
        c["archive"],
        c["out_extra"],
        "Clinical lines, copied as written, follow.",
        f"Course line: {c['oc']}.",
        f"Examination line: {c['name']}.",
        f"Impression line: {c['ic']}.",
        f"Performance line: {c['pc']}.",
        c["perf_extra"],
        f"Reader line: {c['rad']}.",
        "This abstract keeps the clinical documentation for the procedure.",
        "Units for the technical component are listed as 1.",
    ])


LAYOUTS = [
    layout_dictation,
    layout_handoff,
    layout_register,
    layout_fax,
    layout_safety,
    layout_minutes,
    layout_addendum,
    layout_worksheet,
    layout_letter,
    layout_abstract,
]


def appears(text, phrase, fold):
    if not phrase or not phrase.strip():
        return False
    hay = text.casefold() if fold else text
    needle = phrase.casefold() if fold else phrase
    start = 0
    nlen = len(needle)
    while True:
        at = hay.find(needle, start)
        if at < 0:
            return False
        before = hay[at - 1] if at else ""
        after_at = at + nlen
        after = hay[after_at] if after_at < len(hay) else ""
        if (not before or not before.isalnum()) and (not after or not after.isalnum()):
            return True
        start = at + 1


def input_template(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            while i < n and text[i].isdigit():
                i += 1
            out.append("0")
        elif text[i].isspace():
            while i < n and text[i].isspace():
                i += 1
            out.append(" ")
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def folded(text):
    return " ".join(text.split()).lower()


def iso_date(text):
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        return False
    year, month, day = text[0:4], text[5:7], text[8:10]
    if not (year.isdigit() and month.isdigit() and day.isdigit()):
        return False
    return 1 <= int(month) <= 12 and 1 <= int(day) <= 28


def all_cues():
    found = []
    for table in (PERF_CUES, INTERP_CUES, OUT_CUES):
        for phrases in table.values():
            found.extend(phrases)
    return found


def build_rows(seed, per_task):
    stream = Stream(seed)
    pools = {
        "procedures": stream.shuffle(PROCEDURES),
        "rads": stream.shuffle(RADIOLOGISTS),
        "sites": stream.shuffle(SITES),
        "rooms": stream.shuffle(ROOMS),
        "techs": stream.shuffle(TECHS),
        "referrers": stream.shuffle(REFERRERS),
        "indications": stream.shuffle(INDICATIONS),
        "scanners": stream.shuffle(SCANNERS),
        "jackets": stream.shuffle(JACKETS),
    }
    rot_p = stream.integer() % 3
    rot_i = stream.integer() % 3
    rot_o = stream.integer() % 3
    rot_l = stream.integer() % len(LAYOUTS)
    rows = []
    for n in range(per_task):
        perf = PERF_VALUES[(rot_p + n) % 3]
        interp = INTERP_VALUES[(rot_i + n) % 3]
        outc = OUT_VALUES[(rot_o + n) % 3]
        pc = cue_for(stream, PERF_CUES, perf, n)
        ic = cue_for(stream, INTERP_CUES, interp, n)
        oc = cue_for(stream, OUT_CUES, outc, n)
        year = 2023 + stream.integer() % 4
        month = 1 + stream.integer() % 12
        day = 1 + stream.integer() % 28
        date = f"{year:04d}-{month:02d}-{day:02d}"
        age = str(19 + stream.integer() % 70)
        acc = str(100000 + stream.integer() % 900000)
        mrn = str(1000000 + stream.integer() % 9000000)
        ml = str(stream.integer() % 151)
        dlp = with_commas(200 + stream.integer() % 4800)
        hour = 7 + stream.integer() % 11
        minute = (stream.integer() % 12) * 5
        slot = f"{hour:02d}:{minute:02d}"
        ctx = {
            "name": pools["procedures"][n % len(pools["procedures"])],
            "date": date,
            "rad": pools["rads"][n % len(pools["rads"])],
            "pc": pc,
            "ic": ic,
            "oc": oc,
            "site": pools["sites"][n % len(pools["sites"])],
            "room": pools["rooms"][n % len(pools["rooms"])],
            "tech": pools["techs"][n % len(pools["techs"])],
            "referrer": pools["referrers"][n % len(pools["referrers"])],
            "indication": pools["indications"][n % len(pools["indications"])],
            "scanner": pools["scanners"][n % len(pools["scanners"])],
            "jacket": pools["jackets"][n % len(pools["jackets"])],
            "folio": folio(n),
            "acc": acc,
            "mrn": mrn,
            "age": age,
            "slot": slot,
            "ml": ml,
            "dlp": dlp,
            "archive": ARCHIVE[perf],
            "perf_extra": PERF_EXTRA[perf],
            "out_extra": OUT_EXTRA[outc],
        }
        text = LAYOUTS[(rot_l + n) % len(LAYOUTS)](ctx)
        digest = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()
        facts = {
            "procedure": {
                "name": ctx["name"],
                "date": date,
                "radiologist": ctx["rad"],
                "performed": perf,
                "interpretation": interp,
                "outcome": outc,
            }
        }
        rows.append({
            "id": f"v-{digest[:8]}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
            "_cues": (pc, ic, oc),
        })
    return rows


def audit(rows):
    seen_ids = set()
    seen_inputs = set()
    templates = {}
    enums = {"performed": set(), "interpretation": set(), "outcome": set()}
    cues = all_cues()
    for row in rows:
        ident = row["id"]
        body = ident[2:]
        if not (ident.startswith("v-") and 1 <= len(body) <= 40 and all(ch.isalnum() or ch == "-" for ch in body)):
            return False
        if ident in seen_ids:
            return False
        seen_ids.add(ident)
        if set(row) != {"id", "sample_no", "input", "facts", "_cues"}:
            return False
        if type(row["sample_no"]) is not int or row["sample_no"] != SAMPLE_NO:
            return False
        key = folded(row["input"])
        if key in seen_inputs:
            return False
        seen_inputs.add(key)
        tmpl = input_template(row["input"])
        templates[tmpl] = templates.get(tmpl, 0) + 1
        proc = row["facts"].get("procedure")
        if set(row["facts"]) != {"procedure"} or not isinstance(proc, dict):
            return False
        if set(proc) != {"name", "date", "radiologist", "performed", "interpretation", "outcome"}:
            return False
        if proc["performed"] not in PERF_VALUES or proc["interpretation"] not in INTERP_VALUES or proc["outcome"] not in OUT_VALUES:
            return False
        if not all(isinstance(proc[field], str) and proc[field].strip() for field in ("name", "date", "radiologist")):
            return False
        if not iso_date(proc["date"]):
            return False
        enums["performed"].add(proc["performed"])
        enums["interpretation"].add(proc["interpretation"])
        enums["outcome"].add(proc["outcome"])
        text = row["input"]
        for field in ("name", "date", "radiologist"):
            if not appears(text, proc[field], False):
                return False
        chosen = row["_cues"]
        if chosen[0] not in PERF_CUES[proc["performed"]]:
            return False
        if chosen[1] not in INTERP_CUES[proc["interpretation"]]:
            return False
        if chosen[2] not in OUT_CUES[proc["outcome"]]:
            return False
        chosen_set = set(chosen)
        for phrase in cues:
            hit = appears(text, phrase, True)
            if phrase in chosen_set and not hit:
                return False
            if phrase not in chosen_set and hit:
                return False
    if len(rows) >= 2:
        if any(len(values) < 2 for values in enums.values()):
            return False
        if templates and max(templates.values()) > len(rows) // 2:
            return False
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 0:
        sys.exit(1)
    rows = build_rows(args.seed, args.per_task)
    if not audit(rows):
        sys.stderr.write("generator audit failed\n")
        sys.exit(1)
    for row in rows:
        public = {
            "id": row["id"],
            "sample_no": row["sample_no"],
            "input": row["input"],
            "facts": row["facts"],
        }
        sys.stdout.write(json.dumps(public, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
