import argparse
import datetime
import hashlib
import json
import string
import sys

NL = chr(10)
SAMPLE_NO = 868

FIRSTS = [
    "Cedric", "Helen", "Priya", "Jonah", "Adele", "Marcus", "Lila", "Owen",
    "Felix", "Naomi", "Calvin", "Esther", "Ingrid", "Simon", "Petra", "Andre",
    "Willa", "Leona", "Caleb", "Miriam", "Victor", "Rosa", "Denis", "Farah",
    "Luis", "Gwen", "Pavel", "Thea", "Ruben", "Nadia",
]

LASTS = [
    "Okonkwo", "Navarro", "Brennan", "Vasquez", "Decker", "Petrov", "Adler",
    "Brooks", "Duarte", "Ellison", "Mahoney", "Ibarra", "Feldman", "Kruger",
    "Santos", "Moreau", "Benedetti", "Callahan", "Osterman", "Yeung", "Padilla",
    "Corbett", "Nilsson", "Agrawal", "Moretti", "Bassett", "Lindgren",
    "Cavalcanti", "Johansson", "Kowalczyk",
]

MARKERS = [
    "cedar", "poplar", "willow", "maple", "birch", "alder", "spruce", "hazel",
    "rowan", "yew",
]

REPORT_TYPES = [
    "operative",
    "discharge_summary",
    "consultation",
    "progress_note",
    "radiology",
]

CHANNELS = ["printed", "electronic"]

REPORT_CUES = {
    "operative": ["operative report", "op note", "procedure performed"],
    "discharge_summary": ["discharge summary", "discharged"],
    "consultation": ["consultation", "consult"],
    "progress_note": ["progress note", "follow-up visit"],
    "radiology": ["radiology", "imaging study", "x-ray report"],
}

CHANNEL_CUES = {
    "printed": ["print copy", "paper copy", "printed"],
    "electronic": ["electronic", "EHR", "secure message"],
}

CUE_FRAMES = [
    "The voice file heading reads {cue}.",
    "The sleeve names the piece {cue}.",
    "The dictator announced the piece as {cue}.",
    "The folder stamp shows {cue}.",
    "The work slip calls this {cue}.",
    "The voice system title line is {cue}.",
    "The packet cover classifies it as {cue}.",
    "The service ticket calls it {cue}.",
    "The author labeled the audio {cue}.",
    "The coversheet title is {cue}.",
]

CHANNEL_SENTENCE = {
    "print copy": "Send back a print copy with this packet.",
    "paper copy": "Send back a paper copy with this packet.",
    "printed": "Return the dictated report in printed form.",
    "electronic": "Return the dictated report in electronic form.",
    "EHR": "Post this return in the EHR for the author.",
    "secure message": "Send this return by secure message.",
}

BODIES = {
    "operative": [
        "Laparoscopic cholecystectomy was completed through 4 small incisions. Estimated blood loss was {a} mL. Sponge and needle counts were correct. The patient went to recovery in stable condition.",
        "Repair of a right inguinal hernia used mesh and a layered closure. Blood loss was {a} mL. Instrument count was correct. The patient awakened without distress.",
        "Tonsil tissue was removed under general anesthesia. Blood loss was {a} mL. Cautery controlled bleeding. The patient was extubated and moved to recovery.",
        "A palmar incision released the carpal tunnel. The nerve was free at closure. Blood loss was {a} mL. A soft dressing was applied.",
        "Blood loss was {a} mL and counts were correct.",
    ],
    "discharge_summary": [
        "The hospital course treated pneumonia with intravenous antibiotics for {a} days. Breathing improved and fever resolved. A clinic appointment is planned in {b} weeks.",
        "Chest pain resolved during observation. Serial enzymes stayed within range. Activity may resume as tolerated, with a clinic visit in {b} weeks.",
        "Fluids and antibiotics were given for a urinary infection over {a} days. Diet at departure is regular. A clinic appointment is planned in {b} weeks.",
        "Observation for fainting lasted {a} days. Heart rhythm stayed regular. Walking is allowed as tolerated and a clinic visit is planned in {b} weeks.",
        "Antibiotics ran for {a} days and a clinic visit is planned in {b} weeks.",
    ],
    "consultation": [
        "I was asked to comment on a falling hemoglobin. The exam shows pale conjunctiva and a soft systolic murmur. I recommend iron labs and a return visit in {b} weeks.",
        "The rhythm is irregularly irregular at {a} beats per minute. I recommend rate control and a discussion of anticoagulation with the primary team.",
        "A diabetic ulcer on the sole measures {a} cm across. Pedal pulses are present. I recommend offloading and a wound check in {b} weeks.",
        "Serum sodium is {a}. I recommend a fluid limit and a repeat lab in {b} weeks.",
        "I recommend a repeat lab in {b} weeks.",
    ],
    "progress_note": [
        "Knee pain is milder after therapy. Flexion reaches {a} degrees. Current medicines stay the same. The next visit is in {b} weeks.",
        "Home blood pressure readings average {a} over {c}. Weight is unchanged. The regimen continues, and labs are due in {b} weeks.",
        "Headache days this month fell to {a}. The neurologic exam is nonfocal. Continue the present dose and come back in {b} weeks.",
        "The rash is fading. Itch is mild. Continue the cream for {b} weeks and call sooner if it spreads.",
        "Symptoms are improved and the next visit is in {b} weeks.",
    ],
    "radiology": [
        "Frontal and lateral views of the chest show clear lungs and a normal heart size. No pleural fluid is seen. Impression: no acute cardiopulmonary abnormality.",
        "Views of the left wrist show no fracture and no dislocation. Alignment is anatomic. The soft tissues are unremarkable.",
        "An abdominal series shows a nonobstructive bowel gas pattern. No free air is identified under the diaphragm. Impression: no acute obstruction.",
        "The cardiothoracic ratio is {a} percent of the thoracic width. The lungs are clear. Impression: no acute finding.",
        "No acute abnormality is seen.",
    ],
}

EDGES = [
    "",
    " Dressings listed were gauze, tape, and a splint.",
    " A fluid balance -5 mL was written on the flow sheet.",
    " A recorded volume was 1,250 mL.",
    " Readings recorded were 5, 10, and 12.",
    " Items accounted for were sponges, needles, and clamps.",
]

KEYS = [
    "date",
    "physician",
    "patient",
    "mrn",
    "marker",
    "cue_sentence",
    "channel_sentence",
    "text",
]


def layout_text():
    blocks = []

    def add(lines):
        blocks.append(NL.join(lines))

    add([
        "NORTHWIND COMMUNITY HOSPITAL",
        "Transcription Department memorandum",
        "",
        "Use this memorandum to return a dictated report for the physician's review, signature, and corrections and for inclusion in patients' medical records.",
        "",
        "On {date}, Dr. {physician} dictated after seeing {patient}.",
        "The chart jacket lists MRN {mrn}.",
        "",
        "{cue_sentence} {channel_sentence}",
        "",
        "Transcript of the dictation:",
        "{text}",
        "End of transcript.",
        "",
        "Author signs here: ____________________",
        "Typed by the transcription desk. Route the signed original to file room bin west. Reference batch {marker}.",
    ])
    add([
        "LAKESHORE GENERAL",
        "Health Information Management",
        "Harbor Lane",
        "Millhaven",
        "",
        "Use this letter to return the dictated report for physician review, to request a signature, to invite corrections, and to authorize inclusion in patients' medical records.",
        "",
        "Dr. {physician} dictated this visit with {patient} on {date}.",
        "The face sheet shows MRN {mrn} for this encounter.",
        "",
        "{cue_sentence} {channel_sentence}",
        "",
        "Dictation transcript:",
        "{text}",
        "End of dictation.",
        "",
        "Sign beneath this letter: ____________________",
        "Prepared by Health Information Management. Reference batch {marker}.",
    ])
    add([
        "PORTAGE VALLEY HOSPITAL",
        "Night dictation log, station north",
        "",
        "Please return this dictated report on the channel named below. The physician's review, a signature, and corrections are required before inclusion in the patient's medical record.",
        "",
        "{date} | patient {patient} | MRN {mrn} | dictator Dr. {physician}",
        "",
        "{cue_sentence} {channel_sentence}",
        "",
        "Narrative captured from the voice file:",
        "{text}",
        "Voice file ends there.",
        "",
        "The night desk leaves the signature block empty: ____________________",
        "Entered by the night desk. Reference batch {marker}.",
    ])
    add([
        "ASHFORD OUTPATIENT PAVILION",
        "Chart completion slip",
        "",
        "Health Information Management asked the desk to return the dictated report. It is ready for the physician's review and signature. Corrections can be marked on the draft. Then file it for inclusion in patients' medical records.",
        "",
        "Date of service: {date}",
        "Dictator: Dr. {physician}",
        "Tab name: {patient}",
        "MRN: {mrn}",
        "",
        "{cue_sentence} {channel_sentence}",
        "",
        "Typed narrative:",
        "{text}",
        "Typing ends there.",
        "",
        "Deficiency hold until the author signs: ____________________",
        "Posted by the deficiency desk. Reference batch {marker}.",
    ])
    add([
        "NORTHLINE COURIER",
        "Chart run sheet",
        "",
        "Courier instructions say to return the dictated report for the physician's review. Obtain a signature. Accept handwritten corrections. Deliver the signed pages for inclusion in the patient's medical record.",
        "",
        "This parcel carries the chart for {patient}, dictated by Dr. {physician}, for the visit on {date}.",
        "The parcel label shows MRN {mrn}.",
        "",
        "{cue_sentence} {channel_sentence}",
        "",
        "The typed dictation inside the parcel:",
        "{text}",
        "Parcel text ends there.",
        "",
        "The driver does not sign; the author signs: ____________________",
        "Logged by the courier window. Reference batch {marker}.",
    ])
    add([
        "HILLCREST SPECIALTY CLINIC",
        "Medical records inclusion request",
        "",
        "The transcription desk will return the dictated report tonight for physician review, for a signature, and for corrections, after which the file room completes inclusion in patients' medical records.",
        "",
        "Author: Dr. {physician}",
        "Service date: {date}",
        "Person treated: {patient}",
        "MRN: {mrn}",
        "",
        "{cue_sentence} {channel_sentence}",
        "",
        "Body of the dictation:",
        "{text}",
        "Request text ends there.",
        "",
        "Release line for the author: ____________________",
        "Queued by the file room. Reference batch {marker}.",
    ])
    add([
        "MEADOWBROOK SURGERY CENTER",
        "Physician review packet",
        "",
        "This packet exists to return the dictated report for the physician's review, a signature, corrections, and inclusion in the patient's medical record.",
        "",
        "Transcript begins below.",
        "{text}",
        "Packet text ends there.",
        "",
        "Demographics confirmed after the audio for {patient}, encounter date {date}, dictating physician Dr. {physician}.",
        "The jacket tab reads MRN {mrn}.",
        "",
        "{cue_sentence} {channel_sentence}",
        "",
        "Folder flap for the author: ____________________",
        "Assembled for the signature folder. Reference batch {marker}.",
    ])
    add([
        "HARBOR TYPING SERVICE",
        "Delivery sheet for a finished dictation",
        "",
        "Use this delivery sheet to return the dictated report. The dictating physician still owes a review, a signature, and any corrections. The file room then completes inclusion in patients' medical records.",
        "",
        "Typed from Dr. {physician} for {patient} on {date}.",
        "The service ticket cites MRN {mrn}.",
        "",
        "{cue_sentence} {channel_sentence}",
        "",
        "Verbatim transcript:",
        "{text}",
        "Delivery text ends there.",
        "",
        "Vendor sheet sign-off by the author: ____________________",
        "Closed by the vendor desk. Reference batch {marker}.",
    ])
    add([
        "STONEBRIDGE HEALTH",
        "Correction turnaround",
        "",
        "After earlier markup, use this turnaround to return the dictated report for the physician's review. Please add a signature, confirm the corrections, and release it for inclusion in the patient's medical record.",
        "",
        "The earlier draft for {patient}, dated {date}, was marked by Dr. {physician}.",
        "Corrected pages stay with MRN {mrn}.",
        "",
        "{cue_sentence} {channel_sentence}",
        "",
        "Corrected transcript:",
        "{text}",
        "Turnaround text ends there.",
        "",
        "Corrections confirmed, then the author signs: ____________________",
        "Retyped by the correction desk. Reference batch {marker}.",
    ])
    add([
        "ELM STREET MEDICAL ARTS",
        "Front desk handoff",
        "",
        "Clinic staff should return the dictated report for the physician's review. Leave the signature block blank. Keep a margin for corrections. File the final for inclusion in patients' medical records.",
        "",
        "{cue_sentence} {channel_sentence}",
        "",
        "Audio transcript:",
        "{text}",
        "Desk text ends there.",
        "",
        "The schedule shows Dr. {physician} saw {patient} on {date}.",
        "The schedule column lists MRN {mrn}.",
        "",
        "Reception walks this to the author: ____________________",
        "Handed off by reception. Reference batch {marker}.",
    ])
    return blocks


LAYOUTS = layout_text()


def is_word_char(ch):
    return ch == "_" or ("0" <= ch <= "9") or ("A" <= ch <= "Z") or ("a" <= ch <= "z")


def phrase_count(text, phrase):
    if not phrase:
        return 0
    count = 0
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return count
        before = i == 0 or not is_word_char(text[i - 1])
        end = i + len(phrase)
        after = end == len(text) or not is_word_char(text[end])
        if before and after:
            count += 1
            start = end
        else:
            start = i + 1


def fill(template, mapping):
    parts = template.split("{")
    out = [parts[0]]
    for part in parts[1:]:
        key, rest = part.split("}", 1)
        if key not in mapping:
            raise RuntimeError("unknown placeholder")
        out.append(mapping[key])
        out.append(rest)
    return "".join(out)


class Stream:
    def __init__(self, seed, n):
        self._buf = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self._i = 0

    def byte(self):
        if self._i >= len(self._buf):
            self._buf = hashlib.sha256(self._buf).digest()
            self._i = 0
        value = self._buf[self._i]
        self._i += 1
        return value


def shuffled(items, stream):
    data = list(items)
    i = len(data) - 1
    while i > 0:
        j = stream.byte() % (i + 1)
        data[i], data[j] = data[j], data[i]
        i -= 1
    return data


def cycle(values, n, stream):
    src = list(values)
    seq = []
    while len(seq) < n:
        seq.extend(src)
    seq = seq[:n]
    rot = stream.byte() % n
    return seq[rot:] + seq[:rot]


def choose_cues(values, table, shift):
    seen = {}
    chosen = []
    for value in values:
        k = seen.get(value, 0)
        seen[value] = k + 1
        options = table[value]
        chosen.append(options[(k + shift) % len(options)])
    return chosen


def cue_hits(text, table):
    folded = text.casefold()
    hits = []
    for value, cues in table.items():
        for cue in cues:
            count = phrase_count(folded, cue.casefold())
            if count:
                hits.append((value, cue, count))
    return hits


def fold_space(text):
    return " ".join(text.split())


def digit_fold(text):
    chars = []
    in_digit = False
    for ch in text:
        if ch.isdigit():
            if not in_digit:
                chars.append("0")
                in_digit = True
        else:
            in_digit = False
            chars.append(ch)
    return "".join(chars)


def make_mrn(stream, i):
    letters = string.ascii_uppercase
    first = letters[stream.byte() % 26]
    second = letters[stream.byte() % 26]
    number = 10000 + (stream.byte() * 256 + stream.byte()) % 90000
    kind = i % 3
    if kind == 0:
        return first + "-" + f"{number:05d}"
    if kind == 1:
        return first + second + "-" + f"{number:05d}"
    tail = stream.byte() % 10
    return first + "-" + f"{number:05d}" + "-" + str(tail)


def make_date(stream, i):
    slot = i % 10
    if slot == 0:
        return "2024-02-29"
    if slot == 1:
        return "2025-01-31"
    if slot == 2:
        return "2026-12-31"
    offset = stream.byte() * 256 + stream.byte()
    when = datetime.date(2024, 3, 1) + datetime.timedelta(days=offset % 700)
    return when.isoformat()


def report_body(rtype, stream, i):
    roll = stream.byte()
    a = 12 + stream.byte() % 70
    b = 1 + stream.byte() % 8
    c = 70 + stream.byte() % 40
    if i % 10 == 7:
        variant = len(BODIES[rtype]) - 1
        edge = ""
    elif i % 10 == 4:
        variant = 0
        edge = EDGES[i % len(EDGES)]
    else:
        variant = roll % len(BODIES[rtype])
        edge = EDGES[i % len(EDGES)]
    body = BODIES[rtype][variant].format(a=a, b=b, c=c)
    return body + edge


def people(seed, n):
    stream = Stream(seed, "868-names")
    firsts = shuffled(FIRSTS, stream)
    lasts = shuffled(LASTS, stream)
    if n * 2 > len(firsts) or n * 2 > len(lasts):
        raise RuntimeError("name pool too small")
    patients = []
    physicians = []
    for i in range(n):
        patients.append(firsts[i] + " " + lasts[i])
        physicians.append(firsts[n + i] + " " + lasts[n + i])
    return patients, physicians


def library_check():
    if set(FIRSTS) & set(LASTS):
        raise RuntimeError("name lists overlap")
    if len(FIRSTS) != len(set(FIRSTS)) or len(LASTS) != len(set(LASTS)):
        raise RuntimeError("duplicate name")
    if len(LAYOUTS) != 10 or len(CUE_FRAMES) != 10:
        raise RuntimeError("layout count")
    if phrase_count("consultation", "consult") != 0:
        raise RuntimeError("consult boundary")
    if phrase_count("lists MRN A-12345-2.", "A-12345-2") != 1:
        raise RuntimeError("mrn token")
    blobs = []
    for bodies in BODIES.values():
        for body in bodies:
            blobs.append(body.format(a=17, b=3, c=88))
    blobs.extend(EDGES)
    blob = NL.join(blobs)
    if cue_hits(blob, REPORT_CUES) or cue_hits(blob, CHANNEL_CUES):
        raise RuntimeError("cue inside report library")
    for token in FIRSTS + LASTS + MARKERS:
        if phrase_count(blob.casefold(), token.casefold()):
            raise RuntimeError("name collides with report text")
    static_names = NL.join(LAYOUTS)
    static_names = static_names.replace("{cue_sentence}", "ZZQCUE")
    static_names = static_names.replace("{channel_sentence}", "ZZQCHAN")
    for token in FIRSTS + LASTS + MARKERS:
        if phrase_count(static_names.casefold(), token.casefold()):
            raise RuntimeError("name collides with template")
    if cue_hits(static_names, REPORT_CUES) or cue_hits(static_names, CHANNEL_CUES):
        raise RuntimeError("cue inside template")
    for template in LAYOUTS:
        for key in KEYS:
            if template.count("{" + key + "}") != 1:
                raise RuntimeError("placeholder")
    for cue, sentence in CHANNEL_SENTENCE.items():
        values = cue_hits(sentence, CHANNEL_CUES)
        if len(values) != 1 or values[0][1].casefold() != cue.casefold() or values[0][2] != 1:
            raise RuntimeError("channel sentence")
        if cue_hits(sentence, REPORT_CUES):
            raise RuntimeError("channel sentence report cue")
    for frame in CUE_FRAMES:
        sample = frame.replace("{cue}", "ZZQCUE")
        if cue_hits(sample, REPORT_CUES) or cue_hits(sample, CHANNEL_CUES):
            raise RuntimeError("cue frame")
        if sample.count("ZZQCUE") != 1:
            raise RuntimeError("cue frame placeholder")


def build(seed, n):
    library_check()
    if n <= 0:
        return []
    patients, physicians = people(seed, n)
    type_seq = cycle(REPORT_TYPES, n, Stream(seed, "868-types"))
    channel_seq = cycle(CHANNELS, n, Stream(seed, "868-channels"))
    layout_seq = cycle(range(len(LAYOUTS)), n, Stream(seed, "868-layouts"))
    report_shift = Stream(seed, "868-report-cues").byte()
    channel_shift = Stream(seed, "868-channel-cues").byte()
    report_cue_seq = choose_cues(type_seq, REPORT_CUES, report_shift)
    channel_cue_seq = choose_cues(channel_seq, CHANNEL_CUES, channel_shift)
    rows = []
    for i in range(n):
        stream = Stream(seed, "868-" + str(i))
        patient = patients[i]
        physician = physicians[i]
        rtype = type_seq[i]
        channel = channel_seq[i]
        report_cue = report_cue_seq[i]
        channel_cue = channel_cue_seq[i]
        layout = layout_seq[i]
        iso = make_date(stream, i)
        mrn = make_mrn(stream, i)
        text = report_body(rtype, stream, i)
        cue_sentence = CUE_FRAMES[layout].replace("{cue}", report_cue)
        mapping = {
            "date": iso,
            "physician": physician,
            "patient": patient,
            "mrn": mrn,
            "marker": MARKERS[i % len(MARKERS)],
            "cue_sentence": cue_sentence,
            "channel_sentence": CHANNEL_SENTENCE[channel_cue],
            "text": text,
        }
        document = fill(LAYOUTS[layout], mapping)
        facts = {
            "patient_name": patient,
            "record_number": mrn,
            "encounter_date": iso,
            "physician_name": physician,
            "report_type": rtype,
            "report_text": text,
            "delivery_channel": channel,
        }
        rows.append({
            "id": "v-t868-" + f"{i:02d}",
            "sample_no": SAMPLE_NO,
            "input": document,
            "facts": facts,
        })
    check_rows(rows, n)
    return rows


def check_rows(rows, n):
    seen_input = set()
    seen_wording = set()
    seen_id = set()
    report_values = set()
    channel_values = set()
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            raise RuntimeError("row keys")
        ident = row["id"]
        if not ident.startswith("v-"):
            raise RuntimeError("id prefix")
        body = ident[2:]
        if not body or len(body) > 40:
            raise RuntimeError("id length")
        for ch in body:
            if not (ch.isalnum() or ch == "-"):
                raise RuntimeError("id char")
        if ident in seen_id:
            raise RuntimeError("duplicate id")
        seen_id.add(ident)
        if row["sample_no"] != SAMPLE_NO:
            raise RuntimeError("sample")
        facts = row["facts"]
        if list(facts) != [
            "patient_name",
            "record_number",
            "encounter_date",
            "physician_name",
            "report_type",
            "report_text",
            "delivery_channel",
        ]:
            raise RuntimeError("fact keys")
        for key, value in facts.items():
            if not isinstance(value, str) or value.strip() != value or not value.strip():
                raise RuntimeError("fact string")
        text = row["input"]
        if not isinstance(text, str):
            raise RuntimeError("input type")
        folded = fold_space(text.casefold())
        if folded in seen_input:
            raise RuntimeError("duplicate input")
        seen_input.add(folded)
        wording = fold_space(digit_fold(text.casefold()))
        if wording in seen_wording:
            raise RuntimeError("duplicate wording")
        seen_wording.add(wording)
        for token in facts["patient_name"].split() + facts["physician_name"].split():
            if phrase_count(text, token) != 1:
                raise RuntimeError("name token")
        if phrase_count(text, facts["patient_name"]) != 1:
            raise RuntimeError("patient")
        if phrase_count(text, facts["physician_name"]) != 1:
            raise RuntimeError("physician")
        if phrase_count(text, facts["record_number"]) != 1:
            raise RuntimeError("mrn")
        if text.count(facts["encounter_date"]) != 1:
            raise RuntimeError("date")
        if text.count(facts["report_text"]) != 1:
            raise RuntimeError("report text")
        if text.count("Dr.") != 1:
            raise RuntimeError("doctor title")
        if text.count("MRN") != 1:
            raise RuntimeError("mrn label")
        folded_text = text.casefold()
        for needle in ("return", "dictated report", "physician", "review", "signature", "corrections", "inclusion"):
            if phrase_count(folded_text, needle) < 1:
                raise RuntimeError("coverage")
        if phrase_count(folded_text, "medical record") < 1 and phrase_count(folded_text, "medical records") < 1:
            raise RuntimeError("coverage record")
        report_hits = cue_hits(text, REPORT_CUES)
        channel_hits = cue_hits(text, CHANNEL_CUES)
        if len(report_hits) != 1 or report_hits[0][2] != 1 or report_hits[0][0] != facts["report_type"]:
            raise RuntimeError("report cue")
        if len(channel_hits) != 1 or channel_hits[0][2] != 1 or channel_hits[0][0] != facts["delivery_channel"]:
            raise RuntimeError("channel cue")
        report_values.add(facts["report_type"])
        channel_values.add(facts["delivery_channel"])
    if n >= 2 and (len(report_values) < 2 or len(channel_values) < 2):
        raise RuntimeError("enum variety")
    if n >= 5 and report_values != set(REPORT_TYPES):
        raise RuntimeError("report coverage")
    if n >= 6:
        joined = NL.join(row["facts"]["report_text"] for row in rows)
        if "-5" not in joined or "1,250" not in joined or "5, 10, and 12" not in joined:
            raise RuntimeError("edges")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args(argv)
    rows = build(args.seed, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=False))
        sys.stdout.write(NL)


if __name__ == "__main__":
    main()
