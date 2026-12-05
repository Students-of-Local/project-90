#!/usr/bin/env python3
# Blind validation cases for proofreading transcript spelling.

import argparse
import hashlib
import json
import sys

NL = "\n"
SAMPLE_NO = 750

PAIRS = [
    ("defendant", "defendent"),
    ("plaintiff", "plantiff"),
    ("subpoena", "subpoina"),
    ("affidavit", "affidavid"),
    ("testimony", "testamony"),
    ("counsel", "councel"),
    ("proceeding", "proceding"),
    ("hearsay", "heresay"),
    ("precedent", "precident"),
    ("acquittal", "aquittal"),
    ("arraignment", "arraigment"),
    ("bailiff", "baliff"),
    ("committee", "commitee"),
    ("demeanor", "demeaner"),
    ("exhibit", "exibit"),
    ("forfeiture", "forfieture"),
    ("indictment", "inditement"),
    ("jurisdiction", "juristiction"),
    ("objection", "objecion"),
    ("sentencing", "sentancing"),
    ("stipulation", "stipulaton"),
    ("verdict", "verdit"),
    ("allegation", "alegation"),
    ("attorney", "attourney"),
    ("bankruptcy", "bankrupcy"),
    ("continuance", "continuence"),
    ("deposition", "deposistion"),
    ("estoppel", "estopel"),
    ("evidence", "evidance"),
    ("fiduciary", "fiducary"),
    ("garnishment", "garnisment"),
    ("grievance", "greivance"),
    ("harassment", "harrasment"),
    ("impeachment", "impeachmant"),
    ("injunction", "injuncton"),
    ("interrogatory", "interogatory"),
    ("litigation", "litigaton"),
    ("magistrate", "magistrat"),
    ("misdemeanor", "misdemenor"),
    ("mistrial", "mistiral"),
    ("negligence", "negligance"),
    ("ordinance", "ordinence"),
    ("probation", "probaton"),
    ("prosecutor", "prosecuter"),
    ("restitution", "restituton"),
    ("revocation", "revocaton"),
    ("settlement", "settelment"),
    ("summons", "sumons"),
    ("warrant", "warrent"),
    ("perjury", "pejury"),
    ("transcript", "transcipt"),
    ("calendar", "calander"),
    ("paragraph", "paragrapgh"),
    ("recognizance", "reconizance"),
    ("redaction", "redacton"),
    ("statute", "stattute"),
    ("tenancy", "tenacy"),
    ("testator", "testater"),
    ("trespass", "tresspass"),
    ("beneficiary", "benficiary"),
    ("contempt", "contemt"),
    ("creditor", "credtior"),
    ("custody", "custudy"),
    ("disclosure", "discloure"),
    ("guardian", "gaurdian"),
    ("partition", "partiton"),
    ("pleading", "pleadng"),
    ("provision", "provison"),
    ("surety", "suretey"),
    ("waiver", "waivor"),
    ("felony", "felonly"),
    ("notary", "notory"),
    ("sidebar", "sidbar"),
    ("recess", "reccess"),
    ("rebuttal", "rebuttle"),
    ("subrogation", "subrogatoin"),
    ("usury", "usuary"),
    ("venue", "veneu"),
    ("judgment", "judgemnt"),
    ("liability", "liabilty"),
    ("damages", "damges"),
    ("contract", "contrcat"),
    ("signature", "signiture"),
    ("occurrence", "occurence"),
    ("codicil", "codicile"),
    ("bailment", "bailmant"),
    ("juror", "jurror"),
]

FILLERS = [
    "witness", "motion", "brief", "notice", "service", "complaint",
    "caption", "margin", "docket", "minutes", "binder", "podium",
    "microphone", "gallery", "hallway", "folder", "stamp", "packet",
    "receipt", "colloquy", "excerpt", "passage", "laptop", "schedule",
    "party", "oath", "index", "badge", "ledger", "drawer",
    "envelope", "notepad", "pencil",
]

WRONG_SET = set()
CORRECT_SET = set()
FILLER_SET = set()

COURTS = [
    "CALDER COUNTY CIRCUIT COURT",
    "MERRIN VALE DISTRICT COURT",
    "SABLE HARBOR MUNICIPAL COURT",
    "OSTERMERE PARISH TRIAL COURT",
    "BRINDLE RIDGE SUPERIOR COURT",
    "FENLOW TOWNSHIP JUSTICE COURT",
    "QUILL COUNTY COURT OF COMMON PLEAS",
    "HESTEL BEND FAMILY COURT",
    "PELLAM COUNTY CRIMINAL COURT",
    "YARROW FALLS PROBATE COURT",
]

REPORTERS = [
    "L. Calder",
    "N. Merrin",
    "A. Sable",
    "P. Ostler",
    "R. Brindle",
    "F. Fenlow",
    "S. Quill",
    "T. Hestel",
    "W. Pellam",
    "Y. Yarrow",
]

MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

LABELS = [
    "DEPOSITION PACKET",
    "SCOPIST MEMO",
    "CAPTION ASSIGNMENT",
    "HEARING PAGE",
    "DAILY PAGE",
    "CROSS EXAMINATION",
    "READBACK PACKET",
    "ALLOCUTION PAGE",
    "READ BACK REQUEST",
    "BENCH CONFERENCE",
]

INSTRUCTIONS = [
    "Proofread the transcript for correct spelling of words before release.",
    "Proofread this transcript page for spelling of the spoken words.",
    "Please proofread the transcript words for spelling.",
    "Proofread every word of the transcript for spelling.",
    "The assignment is to proofread the transcript for spelling of words.",
    "Proofread the attached transcript by checking spelling of words.",
    "Desk note: proofread the transcript for spelling of words.",
    "Proofread the transcript excerpt so the spelling of words is right.",
    "Reporter asks that you proofread the transcript for spelling of words.",
    "Proofread the transcript colloquy for spelling of words.",
]

PHRASES = [
    "Rough page pulled for spelling review before the certified copy is released.",
    "Scopist flagged this excerpt for the proof desk.",
    "Dictionary entries were taken from the reporter notebook for this job.",
    "Realtime feed captured below and names follow the job list.",
    "Proof desk copy and spoken words remain as taken while spellings follow the attached list.",
    "Page held for a spelling check prior to filing.",
    "Unedited colloquy on this job and spoken forms sit with the spelling list.",
    "Caption draft retained with the assignment glossary.",
    "Daily pages follow and the spelling list is attached.",
    "Bench copy set aside for a spelling pass.",
]

CLOSINGS = [
    "End of job. Do not certify from this copy.",
    "Filed for the proof desk.",
    "Certificate reserved until the pass is finished.",
    "Return the page to the reporter.",
    "A page break follows the list.",
    "Do not certify until the pass is done.",
    "Hold the page for the reporter.",
    "Stop at the end of this excerpt.",
    "Release the page after the pass.",
    "Seal this copy for the file.",
]

SYL = [
    "al", "ben", "cor", "del", "elm", "fen", "glen", "har", "jor", "kel",
    "lan", "mar", "nel", "ost", "pel", "quin", "ros", "sel", "tan", "ver", "wen",
]


def assert_pool():
    global WRONG_SET, CORRECT_SET, FILLER_SET
    corrects = [a for a, _b in PAIRS]
    wrongs = [b for _a, b in PAIRS]
    if len(set(corrects)) != len(corrects) or len(set(wrongs)) != len(wrongs):
        raise RuntimeError("duplicate spelling")
    if set(corrects) & set(wrongs):
        raise RuntimeError("pair overlap")
    if set(FILLERS) & set(corrects) or set(FILLERS) & set(wrongs):
        raise RuntimeError("filler overlap")
    if len(set(FILLERS)) != len(FILLERS) or len(FILLERS) < 6 or len(PAIRS) < 4:
        raise RuntimeError("pool too small")
    for word in corrects + wrongs + list(FILLERS):
        if (not word) or word.strip() != word or (not word.isalpha()) or word != word.lower():
            raise RuntimeError("bad pool word")
    WRONG_SET = set(wrongs)
    CORRECT_SET = set(corrects)
    FILLER_SET = set(FILLERS)


def digest_for(seed, n, block):
    if block == 0:
        return hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return hashlib.sha256(f"{seed}-{n}-{block}".encode()).digest()


class Bag:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.block = 0
        self.data = b""
        self.pos = 0

    def _fill(self):
        self.data = digest_for(self.seed, self.n, self.block)
        self.block += 1
        self.pos = 0

    def byte(self):
        if self.pos >= len(self.data):
            self._fill()
        value = self.data[self.pos]
        self.pos += 1
        return value

    def pick(self, k):
        number = 0
        for _ in range(4):
            number = (number << 8) | self.byte()
        return number % k

    def shuffle(self, items):
        out = list(items)
        for i in range(len(out) - 1, 0, -1):
            j = self.pick(i + 1)
            out[i], out[j] = out[j], out[i]
        return out


def alpha_tokens(text):
    tokens = []
    cur = []
    for ch in text:
        if ch.isalpha():
            cur.append(ch)
        elif cur:
            tokens.append("".join(cur))
            cur = []
    if cur:
        tokens.append("".join(cur))
    return tokens


def has_token(text, word):
    n = len(word)
    start = 0
    while True:
        i = text.find(word, start)
        if i < 0:
            return False
        left = i == 0 or (not text[i - 1].isalpha())
        right = i + n == len(text) or (not text[i + n].isalpha())
        if left and right:
            return True
        start = i + 1


def slots_for(mode, pairs, fillers):
    if mode == 0:
        return [(w, None) for w in fillers[:6]]
    if mode == 1:
        bad = pairs[0]
        return [(bad[1], bad)] + [(w, None) for w in fillers[:5]]
    if mode == 2:
        bad = pairs[0]
        return [(w, None) for w in fillers[:5]] + [(bad[1], bad)]
    if mode == 3:
        b0, b1, b2 = pairs[0], pairs[1], pairs[2]
        f = fillers[:3]
        return [
            (f[0], None),
            (b0[1], b0),
            (f[1], None),
            (b1[1], b1),
            (b2[1], b2),
            (f[2], None),
        ]
    if mode == 4:
        a, b = pairs[0], pairs[1]
        f = fillers[:3]
        return [
            (a[1], a),
            (f[0], None),
            (b[1], b),
            (f[1], None),
            (f[2], None),
            (b[1], b),
        ]
    b = pairs[:4]
    f = fillers[:2]
    return [
        (b[0][1], b[0]),
        (f[0], None),
        (b[1][1], b[1]),
        (b[2][1], b[2]),
        (f[1], None),
        (b[3][1], b[3]),
    ]


def style0(s, who):
    return NL.join([
        f"Q. Did the file contain the {s[0]} beside the {s[1]} today?",
        f"A. Yes, it held the {s[2]} and the {s[3]} together.",
        f"Q. Was the {s[4]} read to the {s[5]} aloud?",
        "A. It was read slowly, then the clerk stopped.",
        f"MR. {who.upper()}: The clerk may step down.",
    ])


def style1(s, who):
    return (
        f"and the {s[0]} sat near the {s[1]} on that rough page. "
        f"Counsel for {who.upper()} noted the {s[2]} and the {s[3]} and the {s[4]} "
        f"before the {s[5]} was mentioned at the close."
    )


def style2(s, who):
    return NL.join([
        f"[09:14:02] {who.upper()} mentioned the {s[0]} after the {s[1]} today.",
        f"[09:14:18] another voice repeated the {s[2]} and the {s[3]} again.",
        f"[09:15:01] the room heard the {s[4]} then the {s[5]} clearly.",
    ])


def style3(s, who):
    return NL.join([
        f"THE COURT: We will take up the {s[0]} and the {s[1]} next.",
        f"MS. {who.upper()}: The item is with the {s[2]} and the {s[3]} now, Your Honor.",
        f"THE COURT: Then mark the {s[4]} and hold the {s[5]} aside.",
    ])


def style4(s, who):
    return NL.join([
        f"14        and the {s[0]} remained with the {s[1]} overnight",
        f"15        until the {s[2]} arrived today",
        f"16        so the {s[3]} followed the {s[4]} quietly",
        f"17        and the {s[5]} stayed on the table",
        f"18        as {who.upper()} requested a read back",
    ])


def style5(s, who):
    return NL.join([
        f"Q. I show you the {s[0]} now. Do you recognize the {s[1]} here?",
        f"A. I recognize the {s[2]} today.",
        f"Q. Did the {s[3]} match the {s[4]} then?",
        f"A. Only the {s[5]} matched.",
        f"MR. {who.upper()}: No further questions on that point.",
    ])


def style6(s, who):
    return NL.join([
        f"(The clerk hands up the {s[0]} now.)",
        f"THE WITNESS: I saw the {s[1]} next to the {s[2]} today.",
        "(A pause.)",
        f"THE WITNESS: Then I saw the {s[3]} and the {s[4]} and the {s[5]} together.",
        f"MR. {who.upper()}: Let the record reflect that exchange.",
    ])


def style7(s, who):
    return NL.join([
        f"THE DEFENDANT: I signed the {s[0]} after I saw the {s[1]} today.",
        f"THE COURT: The item and the {s[2]} and the {s[3]} are in the file.",
        f"THE DEFENDANT: I also remember the {s[4]} and the {s[5]} clearly.",
        f"MS. {who.upper()}: The minute entry says taken under study.",
    ])


def style8(s, who):
    return NL.join([
        f"MS. {who.upper()}: Could the reporter read back the {s[0]} now?",
        f"THE REPORTER: Reading back the {s[1]} and the {s[2]} slowly.",
        f"MS. {who.upper()}: And after that moment, the {s[3]} as well?",
        f"THE REPORTER: The item held the {s[4]} and then the {s[5]} closed the answer.",
    ])


def style9(s, who):
    return NL.join([
        "(At the bench, outside the hearing of the jury.)",
        f"THE COURT: Keep the {s[0]} off the open record, along with the {s[1]} today.",
        f"MR. {who.upper()}: We agree on the {s[2]} now. The {s[3]} is disputed.",
        f"THE COURT: Seal the {s[4]} soon. Leave the {s[5]} in the public file.",
    ])


STYLES = [style0, style1, style2, style3, style4, style5, style6, style7, style8, style9]


def glossary_block(words, kind):
    if kind == 0:
        return "Job dictionary" + NL + NL.join(words)
    if kind == 1:
        return "Notebook spellings" + NL + " | ".join(words)
    if kind == 2:
        return "Style sheet" + NL + " / ".join(words)
    return "Spelling cards" + NL + NL.join(f"entry {w}" for w in words)


def make_head(n, bag, who):
    month = MONTHS[bag.pick(len(MONTHS))].upper()
    day = bag.pick(28) + 1
    year = 2014 + bag.pick(14)
    docket_a = bag.pick(90) + 10
    docket_b = bag.pick(9000) + 1000
    lot = "lot"
    for _ in range(3):
        lot += SYL[bag.pick(len(SYL))]
    guard = 0
    while lot in WRONG_SET or lot in CORRECT_SET or lot in FILLER_SET:
        lot += "x"
        guard += 1
        if guard > 5:
            break
    lines = [
        LABELS[n % 10],
        f"IN THE {COURTS[n % 10]}",
        f"OFFICIAL REPORTER {who.upper()}",
        f"DOCKET CV-{docket_a}-{docket_b}",
        f"PAGE {n + 12}",
        f"{month} {day}, {year}",
        f"CONTROL {lot}",
        INSTRUCTIONS[n % 10],
        PHRASES[n % 10],
    ]
    return NL.join(lines)


def assemble(kind, head, transcript, glossary, closing):
    if kind == 0:
        parts = [head, "", "EXCERPT", transcript, "", glossary, "", closing, ""]
    elif kind == 1:
        parts = [glossary, "", head, "", "SPOKEN ROUGH", transcript, "", closing, ""]
    elif kind == 2:
        parts = [head, "", glossary, "", "BODY", transcript, "", closing, ""]
    elif kind == 3:
        parts = ["SCOPIST TICKET", head, "", transcript, "", glossary, "", closing, ""]
    elif kind == 4:
        parts = [transcript, "", head, "", glossary, "", closing, ""]
    elif kind == 5:
        parts = [head, "", "ROUGH PASS", transcript, "", "WORD LIST", glossary, "", closing, ""]
    elif kind == 6:
        parts = [glossary, "", "ROUGH CAPTION", transcript, "", head, "", closing, ""]
    elif kind == 7:
        parts = [
            head, "", transcript, "", "NOTE",
            "Compare the spoken lines with the entries below.",
            glossary, "", closing, "",
        ]
    elif kind == 8:
        parts = ["ASSIGNMENT", glossary, "", transcript, "", head, "", closing, ""]
    else:
        parts = [head, "", "COLLOQUY", transcript, "", "ENTRIES", glossary, "", closing, ""]
    return NL.join(parts)


def id_ok(value):
    if not value.startswith("v-"):
        return False
    body = value[2:]
    if not (1 <= len(body) <= 40):
        return False
    for ch in body:
        if not (ch.isalpha() or ch.isdigit() or ch == "-"):
            return False
    return True


def check_row(row):
    if set(row) != {"id", "sample_no", "input", "facts"}:
        raise RuntimeError("row keys")
    if "expected" in row or "expected" in row["facts"]:
        raise RuntimeError("unexpected key")
    if not id_ok(row["id"]):
        raise RuntimeError("bad id")
    if row["sample_no"] != SAMPLE_NO or not isinstance(row["sample_no"], int):
        raise RuntimeError("sample_no")
    facts = row["facts"]
    if set(facts) != {"transcript", "reference_words", "errors"}:
        raise RuntimeError("fact keys")
    transcript = facts["transcript"]
    refs = facts["reference_words"]
    errors = facts["errors"]
    text = row["input"]
    if not isinstance(transcript, str) or transcript.strip() == "":
        raise RuntimeError("transcript")
    if transcript not in text:
        raise RuntimeError("transcript missing from input")
    if not isinstance(refs, list) or not refs:
        raise RuntimeError("refs")
    if not isinstance(errors, list):
        raise RuntimeError("errors")
    if len(refs) != len(set(refs)):
        raise RuntimeError("duplicate reference")
    tokens = alpha_tokens(transcript)
    for word in refs:
        if not isinstance(word, str) or word.strip() == "" or word != word.lower() or not word.isalpha():
            raise RuntimeError("bad reference word")
        if not has_token(text, word):
            raise RuntimeError("reference not stated")
    corrections = set()
    for err in errors:
        if set(err) != {"misspelled", "correction"}:
            raise RuntimeError("error keys")
        miss = err["misspelled"]
        fix = err["correction"]
        if not isinstance(miss, str) or not isinstance(fix, str):
            raise RuntimeError("error types")
        if miss.strip() == "" or fix.strip() == "" or miss != miss.lower() or fix != fix.lower():
            raise RuntimeError("error case")
        if not miss.isalpha() or not fix.isalpha() or miss == fix:
            raise RuntimeError("error spelling")
        if miss not in WRONG_SET or fix not in CORRECT_SET:
            raise RuntimeError("unknown spelling")
        if not has_token(text, miss) or not has_token(text, fix):
            raise RuntimeError("error not stated")
        if fix in tokens:
            raise RuntimeError("correction leaked into transcript")
        corrections.add(fix)
        if fix not in refs:
            raise RuntimeError("correction missing from reference")
    bad_tokens = [tok for tok in tokens if tok in WRONG_SET]
    if bad_tokens != [err["misspelled"] for err in errors]:
        raise RuntimeError("misspellings out of order")
    for word in refs:
        if word not in corrections and word not in tokens:
            raise RuntimeError("reference word absent from excerpt")
    lowered = text.lower()
    if "proofread" not in lowered or "transcript" not in lowered or "spelling" not in lowered:
        raise RuntimeError("task not exercised")
    if len(text) < len(transcript) + 80:
        raise RuntimeError("thin document")


def build_row(seed, n, offset):
    bag = Bag(seed, n)
    pairs = bag.shuffle(PAIRS)
    fillers = bag.shuffle(FILLERS)
    mode = (n + offset) % 6
    slots = slots_for(mode, pairs, fillers)
    who = REPORTERS[n % 10]
    surname = who.split()[-1]
    transcript = STYLES[n % 10]([surface for surface, _bad in slots], surname)
    refs = []
    seen = set()
    errors = []
    for surface, bad in slots:
        if bad is None:
            word = surface
        else:
            word = bad[0]
            errors.append({"misspelled": bad[1], "correction": bad[0]})
        if word not in seen:
            seen.add(word)
            refs.append(word)
    refs = bag.shuffle(refs)
    head = make_head(n, bag, who)
    glossary = glossary_block(refs, n % 4)
    doc = assemble(n % 10, head, transcript, glossary, CLOSINGS[n % 10])
    row = {
        "id": f"v-t750-{n:02d}",
        "sample_no": SAMPLE_NO,
        "input": doc,
        "facts": {
            "transcript": transcript,
            "reference_words": refs,
            "errors": errors,
        },
    }
    check_row(row)
    return row


def fold_space(text):
    return " ".join(text.lower().split())


def norm_wording(text):
    raw = text.lower()
    out = []
    i = 0
    while i < len(raw):
        if raw[i].isdigit():
            while i < len(raw) and raw[i].isdigit():
                i += 1
            out.append("0")
        elif raw[i].isspace():
            while i < len(raw) and raw[i].isspace():
                i += 1
            out.append(" ")
        else:
            out.append(raw[i])
            i += 1
    return "".join(out).strip()


def generate(seed, per_task):
    assert_pool()
    offset = digest_for(seed, 0, 0)[0] % 6
    rows = []
    seen_ids = set()
    seen_fold = set()
    norms = []
    for n in range(per_task):
        row = build_row(seed, n, offset)
        if row["id"] in seen_ids:
            raise RuntimeError("duplicate id")
        seen_ids.add(row["id"])
        folded = fold_space(row["input"])
        if folded in seen_fold:
            raise RuntimeError("duplicate input")
        seen_fold.add(folded)
        norms.append(norm_wording(row["input"]))
        rows.append(row)
    if per_task >= 2:
        counts = {}
        for item in norms:
            counts[item] = counts.get(item, 0) + 1
        if max(counts.values()) * 2 > per_task:
            raise RuntimeError("wording not varied")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 0:
        raise SystemExit(2)
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == "__main__":
    main()
