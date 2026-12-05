import argparse
import hashlib
import json

SAMPLE = 794

PERF_CUES = {
    "completed_as_planned": ["completed as planned", "technically successful"],
    "completed_modified": ["completed with technique change", "completed with modified approach"],
    "not_completed": ["not completed", "aborted"],
}
INTERP_CUES = {
    "normal": ["no abnormality", "unremarkable"],
    "benign": ["benign-appearing", "consistent with benign"],
    "indeterminate": ["indeterminate", "cannot exclude neoplasm"],
    "suspicious": ["suspicious for malignancy", "highly suspicious"],
}
OUT_CUES = {
    "no_complication": ["no immediate complication", "tolerated well, no complication"],
    "minor_complication": ["minor complication", "self-limited, observed only"],
    "major_complication": ["major complication", "required admission"],
}
ALL_CUES = [cue for group in (PERF_CUES, INTERP_CUES, OUT_CUES) for pair in group.values() for cue in pair]

# performance, interpretation, outcome, fluoro minutes, indexes into the cue lists
PATTERNS = [
    [("completed_as_planned", "normal", "no_complication", 0, 0, 1, 1)],
    [
        ("completed_modified", "benign", "no_complication", 29.5, 1, 1, 0),
        ("completed_as_planned", "indeterminate", "no_complication", 30, 1, 1, 1),
    ],
    [
        ("completed_as_planned", "suspicious", "no_complication", 8.5, 0, 1, 0),
        ("completed_modified", "normal", "minor_complication", 15.5, 0, 0, 1),
        ("not_completed", "benign", "major_complication", 45.5, 1, 0, 1),
    ],
    [
        ("not_completed", "suspicious", "no_complication", 2.5, 0, 0, 1),
        ("completed_as_planned", "indeterminate", "minor_complication", 0, 1, 0, 0),
    ],
    [
        ("completed_as_planned", "normal", "no_complication", 0.5, 1, 0, 0),
        ("completed_modified", "benign", "no_complication", 22.5, 1, 0, 1),
        ("completed_as_planned", "indeterminate", "no_complication", 31.5, 0, 0, 0),
        ("not_completed", "suspicious", "minor_complication", 55.5, 1, 1, 0),
    ],
    [("not_completed", "indeterminate", "major_complication", 30, 0, 1, 0)],
    [
        ("not_completed", "normal", "no_complication", 0, 1, 1, 1),
        ("not_completed", "benign", "no_complication", 12.5, 0, 1, 0),
        ("not_completed", "indeterminate", "no_complication", 41.5, 1, 1, 1),
    ],
    [
        ("completed_modified", "suspicious", "major_complication", 34.5, 0, 0, 0),
        ("completed_as_planned", "benign", "no_complication", 0, 0, 0, 0),
    ],
    [
        ("completed_as_planned", "indeterminate", "minor_complication", 29.5, 1, 1, 1),
        ("completed_modified", "normal", "no_complication", 30.5, 1, 1, 1),
    ],
    [("completed_modified", "suspicious", "no_complication", 72.5, 0, 1, 0)],
]

NAMES = [
    "Tunneled Dialysis Catheter Placement",
    "Pelvic Abscess Aspiration",
    "Shoulder Arthrogram",
    "Right Hip Arthrogram",
    "MRI-guided Breast Biopsy",
    "Barium Swallow Esophagram",
    "Percutaneous Nephrostomy Exchange",
    "Transjugular Liver Biopsy",
    "Stereotactic Breast Core Biopsy",
    "Upper Extremity PICC Placement",
    "IVC Filter Retrieval",
    "Cervical Myelogram",
    "Abdominal Abscess Drainage",
    "Chest Port Placement",
    "Left Parotid Sialography",
    "Lumbar Vertebroplasty",
    "Uterine Fibroid Embolization",
    "Antegrade Pyelogram",
    "Pleural Chest Tube Placement",
    "Knee Joint Aspiration",
]
PREFIXES = ["FL", "XA", "NM", "MG", "RF", "DX", "AN", "HS", "VB"]
SITES = [
    "Westbrook Imaging Pavilion",
    "Quarry Road Radiology",
    "Maple Annex Reading Room",
    "South Wharf Interventional Bay",
    "Kindred Oaks Diagnostic Center",
    "Blue Mesa Hospital Radiology",
    "Lantern Hill Outpatient Imaging",
    "Copper Creek Medical Imaging",
    "Fairhaven Procedure Suite",
    "Red Lantern Community Radiology",
]
READERS = [
    "Dr. Elise Navarro",
    "Dr. Jonah Pfeffer",
    "Dr. Amira Soltani",
    "Dr. Chris Bodine",
    "Dr. Helen Cho",
    "Dr. Marcus Adeyemi",
    "Dr. Ruth Pell",
    "Dr. Victor Lang",
    "Dr. Nadia Berg",
    "Dr. Omar Shahidi",
]
SHIFTS = [
    "weekday morning",
    "weekday evening",
    "weekend day",
    "overnight call",
    "holiday coverage",
    "late clinic",
    "early clinic",
    "midweek afternoon",
    "sunday coverage",
    "pre-dawn list",
]
MARKS = [
    "binder copy",
    "folder copy",
    "jacket copy",
    "archive copy",
    "desk copy",
    "clinic copy",
    "bay copy",
    "file copy",
    "shelf copy",
    "drawer copy",
    "box copy",
    "tray copy",
]

HEADS = [
    "Huddle transcript from the reading room microphone, typed by the coordinator after the list closed. {site}, attending {reader}, {shift} list. The microphone cut out once, and the fellow had to lean closer to the table.",
    "Letter to the referring office, dictated by the attending and left in the outpatient file. {site}. From {reader}. {shift} session. The referring office had already called twice about the images.",
    "Morbidity conference brief pulled from the procedure book for this shift. {site}. Presented by {reader}. {shift} cases. The conference room projector was dim, so people passed the jackets around.",
    "Holding-bay handoff the recovery nurse wrote before anyone left the department. {site}. Reader on the list: {reader}. {shift}. A transport stretcher blocked the bay door for part of the afternoon.",
    "Raw voice-recognition dump from the headset, not yet edited by the transcription desk. {site}. Speaker {reader}. {shift}. The headset beeped and a few words dropped out before the reader started again.",
    "Quality-file narrative the lead tech wrote for the monthly beam review. {site}. Responsible reader {reader}. {shift}. Priors from an outside disk were stacked on the desk.",
    "Addendum packet clipped onto the chart after the attending looked at the images again. {site}. {reader} dictating. {shift}. The original report stayed unsigned until this addendum was dictated.",
    "Weekend call sign-out left on the desk for the person coming on service. {site}. Outgoing reader {reader}. {shift}. The incoming reader was delayed, and this note sat on the keyboard.",
    "Coder query quoting the chart so the encounter can be filed. {site}. Quoted reader {reader}. {shift}. The face sheet was photocopied behind these quotes.",
    "Pages copied from the handwritten procedure book, in bay order rather than clock order. {site}. Book kept for {reader}. {shift}. Ink from the facing page bled through, but the words below are still legible.",
]
FEET = [
    "End of the huddle transcript. The coordinator filed the pages in the reading room binder.",
    "End of the letter. A copy stays in the outpatient correspondence file.",
    "End of the conference brief. The pile goes back to the procedure office.",
    "End of the handoff. The nurse left the sheet on the bay clipboard.",
    "End of the voice dump. Transcription has not cleaned this file.",
    "End of the quality narrative. The lead tech dropped it in the review drawer.",
    "End of the addendum packet. It is clipped behind the original chart.",
    "End of the sign-out. The person coming on has the desk copy.",
    "End of the coder query. The chart quotes above are the whole encounter.",
    "End of the copied book pages. The book itself stays in the bay.",
]
SEPS = [
    "\n\nNext case spoken in the huddle.\n\n",
    "\n\nA further study in the same letter follows.\n\n",
    "\n\nAnother jacket in the same conference pile.\n\n",
    "\n\nNext patient the nurse handed off.\n\n",
    "\n\nNext headset segment.\n\n",
    "\n\nNext folder in the review stack.\n\n",
    "\n\nNext addendum on the clip.\n\n",
    "\n\nNext name on the sign-out.\n\n",
    "\n\nNext encounter in the coder packet.\n\n",
    "\n\nNext page in the procedure book.\n\n",
]
COLORS = [
    "The fellow had the priors open on the second monitor.",
    "Clinic stationery was clipped behind the images.",
    "People around the table had last spring comparison studies.",
    "The patient was awake and talking with the nurse.",
    "A cough in the hallway overlapped a few of the words.",
    "Comparison studies from the outside disk were on the desk.",
    "The earlier dictation stayed in the chart jacket.",
    "The night resident had already pulled the comparison studies.",
    "A photocopy of the order sheet sat behind the quotes.",
    "The page before this one is a blank supply list.",
]
PROC_S = [
    "The examination named on the log is {procedure}.",
    "The study named in this letter is {procedure}.",
    "The conference jacket names {procedure}.",
    "The handoff names the study {procedure}.",
    "The headset names the study {procedure}.",
    "The review folder names {procedure}.",
    "The addendum names the study {procedure}.",
    "The sign-out names the study {procedure}.",
    "The encounter names the exam {procedure}.",
    "{procedure} is the study written on this page.",
]
ACC_S = [
    "The file number on the jacket is {accession}.",
    "Please file this under {accession}.",
    "The jacket number on the slide is {accession}.",
    "The sticker on the chart shows {accession}.",
    "The headset header read {accession} before the dictation.",
    "The review folder {accession} holds the images.",
    "This addendum is tied to {accession}.",
    "The person coming on should open {accession}.",
    "The coder packet is for {accession}.",
    "The sticker at the edge of the page reads {accession}.",
]
DATE_S = [
    "It was done on {procedure_date}.",
    "The service day was {procedure_date}.",
    "The images are from {procedure_date}.",
    "The bay calendar date was {procedure_date}.",
    "The header date spoken aloud was {procedure_date}.",
    "The worksheet day is {procedure_date}.",
    "The original service day remains {procedure_date}.",
    "This was done on {procedure_date} before the handoff.",
    "The date of service printed on the request is {procedure_date}.",
    "This page is dated {procedure_date}.",
]
FLUORO_S = [
    "The control-booth fluoroscopy timer for this stick showed {n} minutes before the coordinator called the reading room.",
    "I clocked fluoroscopy at {n} minutes while the last image was still hanging on the monitor.",
    "Fluoroscopy screen time from the foot pedal landed at {n} minutes once that run finally ended.",
    "The fluoroscopy sheet the nurse handed across listed {n} minutes of beam time for the stick.",
    "When the sterile covers came off, the fluoroscopy tower clock read {n} minutes of live imaging.",
    "The fluoroscopy tally in the margin was {n} minutes after the last exposure stopped.",
    "Adding the fluoroscopy pedal intervals gave {n} minutes for the whole stick on this patient.",
    "Fluoroscopy live imaging ran {n} minutes according to the tower log beside the sterile field.",
    "The fluoroscopy worksheet shows beam time of {n} minutes for that stick alone.",
    "Counting only the fluoroscopy exposures, the book shows {n} minutes beside the case sticker.",
]
PERF_S = [
    "The technologist told the huddle the attempt was {c}.",
    "In the procedure detail I noted that it was {c}.",
    "The operator line quoted for conference says the case was {c}.",
    "The nurse copied the tech flag that the case was {c}.",
    "Headset capture of the operator, the case was {c}.",
    "The lead tech wrote that the case was {c}.",
    "The addendum technical line states the case was {c}.",
    "Sign-out records the attempt as {c}.",
    "The chart quote on how it went says the case was {c}.",
    "The book line for how the case went says it was {c}.",
]
INTERP_S = [
    "The attending spoken impression was recorded as {c}.",
    "What I dictated for the referring office was {c}.",
    "The read entered for conference was {c}.",
    "The nurse heard the reader call the study {c}.",
    "Unedited dictation phrase, {c}.",
    "The review file quotes the impression as {c}.",
    "On looking again, the impression I am leaving is {c}.",
    "Preliminary read left for the incoming reader, {c}.",
    "Quoted impression from the report, {c}.",
    "Ink note of the impression, {c}.",
]
OUT_S = [
    "Holding documented the course as {c}.",
    "After the drape came down the course was {c}.",
    "The reason it is on the conference list is recorded as {c}.",
    "Recovery wrote the course as {c}.",
    "Post-procedure capture, {c}.",
    "The event line in the review file says {c}.",
    "The post-procedure addendum reads {c}.",
    "The overnight handoff rests on the course {c}.",
    "Quoted recovery line, {c}.",
    "Disposition written beside the sticker, {c}.",
]
ORDERS = [
    ["procedure", "color", "accession", "date", "fluoro", "perf", "interp", "outcome"],
    ["date", "procedure", "interp", "color", "accession", "perf", "fluoro", "outcome"],
    ["outcome", "color", "procedure", "accession", "date", "perf", "interp", "fluoro"],
    ["procedure", "outcome", "date", "color", "fluoro", "interp", "perf", "accession"],
    ["accession", "fluoro", "color", "procedure", "perf", "date", "outcome", "interp"],
    ["date", "fluoro", "outcome", "procedure", "color", "interp", "accession", "perf"],
    ["interp", "outcome", "fluoro", "color", "perf", "date", "procedure", "accession"],
    ["perf", "procedure", "date", "interp", "color", "fluoro", "outcome", "accession"],
    ["accession", "procedure", "date", "outcome", "color", "interp", "perf", "fluoro"],
    ["procedure", "date", "color", "outcome", "interp", "fluoro", "perf", "accession"],
]


def bounded_count(text, phrase, ignore_case=False):
    hay = text.lower() if ignore_case else text
    needle = phrase.lower() if ignore_case else phrase
    count = 0
    start = 0
    while True:
        at = hay.find(needle, start)
        if at < 0:
            return count
        before = hay[at - 1] if at else ""
        after_i = at + len(needle)
        after = hay[after_i] if after_i < len(hay) else ""
        if (not before or not before.isalnum()) and (not after or not after.isalnum()):
            count += 1
        start = at + 1


def has_bounded(text, phrase):
    return bounded_count(text, phrase, False) > 0


def has_number(text, token):
    start = 0
    while True:
        at = text.find(token, start)
        if at < 0:
            return False
        before = text[at - 1] if at else " "
        after = text[at + len(token)] if at + len(token) < len(text) else " "
        if before not in "0123456789." and after not in "0123456789.":
            return True
        start = at + 1


def fold_ws(text):
    return " ".join(text.lower().split())


def input_template(text):
    chars = []
    i = 0
    while i < len(text):
        if text[i].isdigit():
            while i < len(text) and text[i].isdigit():
                i += 1
            chars.append("0")
        else:
            chars.append(text[i])
            i += 1
    raw = "".join(chars)
    out = []
    i = 0
    while i < len(raw):
        if raw[i].isspace():
            while i < len(raw) and raw[i].isspace():
                i += 1
            out.append(" ")
        else:
            out.append(raw[i])
            i += 1
    return "".join(out)


def ok_id(value):
    if not value.startswith("v-"):
        return False
    rest = value[2:]
    return 1 <= len(rest) <= 40 and all(ch.isalnum() or ch == "-" for ch in rest)


class Bag:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def i(self, mod):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest[:8], "big") % mod

    def shuffle(self, items):
        pool = list(items)
        for j in range(len(pool) - 1, 0, -1):
            k = self.i(j + 1)
            pool[j], pool[k] = pool[k], pool[j]
        return pool


def fluoro_value(raw):
    if isinstance(raw, bool):
        raise SystemExit("self-check failed: number")
    if isinstance(raw, int):
        return raw
    text = f"{raw:.1f}"
    if text.endswith(".0"):
        return int(text[:-2])
    return float(text)


def fluoro_text(value):
    if isinstance(value, int):
        return str(value)
    return f"{value:.1f}"


def take_date(bag, used):
    for _ in range(80):
        year = 2024 + bag.i(3)
        month = 1 + bag.i(12)
        day = 1 + bag.i(28)
        iso = f"{year:04d}-{month:02d}-{day:02d}"
        if iso not in used:
            used.add(iso)
            return iso
    raise SystemExit("self-check failed: date")


def take_acc(bag, used, texts):
    for _ in range(80):
        prefix = PREFIXES[bag.i(len(PREFIXES))]
        number = 10000 + bag.i(90000)
        acc = f"{prefix}-{number}"
        digits = str(number)
        if acc in used:
            continue
        if any(text != "0" and text in digits for text in texts):
            continue
        used.add(acc)
        return acc
    raise SystemExit("self-check failed: accession")


def mark_for(index):
    if index < len(MARKS):
        return MARKS[index]
    return MARKS[index % len(MARKS)] + " plus " + MARKS[(index // len(MARKS)) % len(MARKS)]


def section(tid, proc):
    sentences = {
        "procedure": PROC_S[tid].format(procedure=proc["procedure"]),
        "accession": ACC_S[tid].format(accession=proc["accession"]),
        "date": DATE_S[tid].format(procedure_date=proc["procedure_date"]),
        "fluoro": FLUORO_S[tid].format(n=proc["fluoro_text"]),
        "perf": PERF_S[tid].format(c=proc["performance_cue"]),
        "interp": INTERP_S[tid].format(c=proc["interpretation_cue"]),
        "outcome": OUT_S[tid].format(c=proc["outcome_cue"]),
        "color": COLORS[tid],
    }
    return " ".join(sentences[key] for key in ORDERS[tid])


def render(tid, ctx, procs, mark):
    body = SEPS[tid].join(section(tid, proc) for proc in procs)
    head = HEADS[tid].format(site=ctx["site"], reader=ctx["reader"], shift=ctx["shift"])
    head = head + " Filed under the " + mark + "."
    foot = FEET[tid]
    return head + "\n\n" + body + "\n\n" + foot


def static_clean():
    chunks = HEADS + FEET + SEPS + COLORS + PROC_S + ACC_S + DATE_S + FLUORO_S
    chunks += PERF_S + INTERP_S + OUT_S + SITES + READERS + SHIFTS + MARKS + NAMES
    blob = "\n".join(chunks)
    for cue in ALL_CUES:
        if bounded_count(blob, cue, True):
            raise SystemExit("self-check failed: cue")


def check_section(text, proc):
    expected = {proc["performance_cue"], proc["interpretation_cue"], proc["outcome_cue"]}
    found = {cue for cue in ALL_CUES if bounded_count(text, cue, True)}
    if found != expected:
        raise SystemExit("self-check failed: cue")
    for key in ("accession", "procedure", "procedure_date"):
        if not has_bounded(text, proc[key]):
            raise SystemExit("self-check failed: fact")
    if not has_number(text, proc["fluoro_text"]):
        raise SystemExit("self-check failed: number")


def check_document(text, procs):
    needed = {}
    for proc in procs:
        for cue in (proc["performance_cue"], proc["interpretation_cue"], proc["outcome_cue"]):
            needed[cue] = needed.get(cue, 0) + 1
    for cue, count in needed.items():
        if bounded_count(text, cue, True) < count:
            raise SystemExit("self-check failed: cue")
    for cue in ALL_CUES:
        if cue not in needed and bounded_count(text, cue, True):
            raise SystemExit("self-check failed: cue")


def check_rows(rows):
    seen_id = set()
    seen_in = set()
    seen_tmpl = {}
    enums = {"performance": set(), "interpretation": set(), "outcome": set()}
    allowed = {
        "performance": set(PERF_CUES),
        "interpretation": set(INTERP_CUES),
        "outcome": set(OUT_CUES),
    }
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            raise SystemExit("self-check failed: keys")
        if not ok_id(row["id"]) or row["id"] in seen_id or row["sample_no"] != SAMPLE:
            raise SystemExit("self-check failed: id")
        seen_id.add(row["id"])
        folded = fold_ws(row["input"])
        if folded in seen_in:
            raise SystemExit("self-check failed: unique")
        seen_in.add(folded)
        tmpl = input_template(row["input"])
        seen_tmpl[tmpl] = seen_tmpl.get(tmpl, 0) + 1
        facts = row["facts"]
        if set(facts) != {"procedures"} or not isinstance(facts["procedures"], list) or not facts["procedures"]:
            raise SystemExit("self-check failed: facts")
        for proc in facts["procedures"]:
            if set(proc) != {
                "accession", "procedure", "procedure_date", "performance",
                "fluoro_minutes", "interpretation", "outcome",
            }:
                raise SystemExit("self-check failed: facts")
            for key, values in allowed.items():
                if proc[key] not in values:
                    raise SystemExit("self-check failed: enum")
                enums[key].add(proc[key])
            if isinstance(proc["fluoro_minutes"], bool) or not isinstance(proc["fluoro_minutes"], (int, float)):
                raise SystemExit("self-check failed: number")
            for key in ("accession", "procedure", "procedure_date"):
                if not isinstance(proc[key], str) or not proc[key].strip():
                    raise SystemExit("self-check failed: fact")
                if not has_bounded(row["input"], proc[key]):
                    raise SystemExit("self-check failed: fact")
            if not has_number(row["input"], fluoro_text(fluoro_value(proc["fluoro_minutes"]))):
                raise SystemExit("self-check failed: number")
    n = len(rows)
    if n >= 2:
        for values in enums.values():
            if len(values) < 2:
                raise SystemExit("self-check failed: variety")
        if max(seen_tmpl.values()) > n // 2:
            raise SystemExit("self-check failed: variety")


def build(seed, per_task):
    static_clean()
    bag = Bag(seed)
    names = bag.shuffle(NAMES)
    sites = bag.shuffle(SITES)
    readers = bag.shuffle(READERS)
    shifts = bag.shuffle(SHIFTS)
    rotation = bag.i(10)
    used_dates = set()
    used_acc = set()
    name_at = 0
    rows = []
    for index in range(per_task):
        pattern = PATTERNS[index % len(PATTERNS)]
        if index % 10 == 1:
            if name_at >= len(names):
                names = bag.shuffle(NAMES)
                name_at = 0
            chosen = [names[name_at]] * len(pattern)
            name_at += 1
        else:
            chosen = []
            guard = 0
            while len(chosen) < len(pattern):
                guard += 1
                if guard > 100:
                    raise SystemExit("self-check failed: name")
                if name_at >= len(names):
                    names = bag.shuffle(NAMES)
                    name_at = 0
                candidate = names[name_at]
                name_at += 1
                if candidate in chosen:
                    continue
                chosen.append(candidate)
        dates = [take_date(bag, used_dates) for _ in pattern]
        dates.sort()
        if index % 10 in (1, 4):
            dates.reverse()
        texts = [fluoro_text(fluoro_value(item[3])) for item in pattern]
        procs = []
        for item, name, day in zip(pattern, chosen, dates):
            perf, interp, outcome, raw, pi, ii, oi = item
            value = fluoro_value(raw)
            proc = {
                "accession": take_acc(bag, used_acc, texts),
                "procedure": name,
                "procedure_date": day,
                "performance": perf,
                "performance_cue": PERF_CUES[perf][pi],
                "fluoro_minutes": value,
                "fluoro_text": fluoro_text(value),
                "interpretation": interp,
                "interpretation_cue": INTERP_CUES[interp][ii],
                "outcome": outcome,
                "outcome_cue": OUT_CUES[outcome][oi],
            }
            procs.append(proc)
        tid = (index + rotation) % 10
        ctx = {
            "site": sites[index % len(sites)],
            "reader": readers[index % len(readers)],
            "shift": shifts[index % len(shifts)],
        }
        for proc in procs:
            check_section(section(tid, proc), proc)
        rendered = render(tid, ctx, procs, mark_for(index))
        check_document(rendered, procs)
        facts = {
            "procedures": [
                {
                    "accession": proc["accession"],
                    "procedure": proc["procedure"],
                    "procedure_date": proc["procedure_date"],
                    "performance": proc["performance"],
                    "fluoro_minutes": proc["fluoro_minutes"],
                    "interpretation": proc["interpretation"],
                    "outcome": proc["outcome"],
                }
                for proc in procs
            ]
        }
        rows.append({
            "id": f"v-t794-{index:02d}",
            "sample_no": SAMPLE,
            "input": rendered,
            "facts": facts,
        })
    check_rows(rows)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 1:
        raise SystemExit("self-check failed: count")
    for row in build(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
