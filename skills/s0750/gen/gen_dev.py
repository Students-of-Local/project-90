import argparse
import hashlib
import json
import sys

SAMPLE_NO = 750

POOL = {
    "N": [
        ("defendant", "defendent"), ("argument", "arguement"), ("business", "buisness"),
        ("existence", "existance"), ("harassment", "harrassment"), ("knowledge", "knowlege"),
        ("liaison", "liason"), ("maintenance", "maintainance"), ("occasion", "occassion"),
        ("possession", "posession"), ("privilege", "priviledge"), ("questionnaire", "questionaire"),
        ("restaurant", "restaraunt"), ("schedule", "schedual"), ("subpoena", "subpena"),
        ("testimony", "testimoney"), ("exhibit", "exibit"), ("attorney", "attorny"),
        ("evidence", "evidance"), ("transcript", "transcipt"), ("interrogatory", "interogatory"),
        ("objection", "objction"), ("signature", "signiture"), ("agreement", "agreament"),
        ("accident", "acident"), ("address", "adress"), ("environment", "enviroment"),
        ("government", "goverment"), ("lieutenant", "leutenant"), ("neighbor", "nieghbor"),
        ("occurrence", "occurence"), ("pronunciation", "pronounciation"), ("perjury", "purjury"),
    ],
    "A": [
        ("necessary", "neccessary"), ("independent", "independant"), ("relevant", "relevent"),
        ("different", "diffrent"), ("official", "offical"), ("parallel", "parallell"),
        ("noticeable", "noticable"), ("conscious", "concious"),
    ],
    "P": [
        ("received", "recieved"), ("committed", "commited"), ("referred", "refered"),
        ("withheld", "witheld"), ("sustained", "sustaned"), ("overruled", "overuled"),
        ("alleged", "alledged"),
    ],
    "O": [("occurred", "occured")],
    "D": [
        ("definitely", "definately"), ("immediately", "immediatly"),
        ("approximately", "approximatly"), ("truly", "truely"),
    ],
    "B": [
        ("accommodate", "accomodate"), ("recommend", "reccomend"),
        ("embarrass", "embarass"), ("guarantee", "guarentee"),
    ],
}

FRAMES = {
    "N": [
        ("COUNSEL", "When did you first see the {w} in this matter?"),
        ("THE WITNESS", "I gave the {w} to {p} on that Friday."),
        ("THE COURT", "The {w} is noted for the record."),
        ("THE WITNESS", "I do not recall the {w} from that week."),
        ("COUNSEL", "Please describe the {w} for the jury."),
        ("THE CLERK", "The {w} was filed with the court last Tuesday."),
    ],
    "A": [
        ("COUNSEL", "Would you say that answer was {w}?"),
        ("THE WITNESS", "It seemed {w} to me at the time."),
        ("THE COURT", "The Court finds the request {w}."),
    ],
    "P": [
        ("THE WITNESS", "The letter was {w} before the meeting began."),
        ("THE COURT", "The matter was {w} to the other panel."),
        ("COUNSEL", "Was the file {w} by your office?"),
    ],
    "O": [
        ("THE WITNESS", "The incident {w} near the loading dock."),
        ("COUNSEL", "Tell us when the incident {w}."),
    ],
    "D": [
        ("THE WITNESS", "I {w} remember signing the form."),
        ("THE WITNESS", "I returned the call {w}."),
    ],
    "B": [
        ("THE COURT", "Counsel may {w} the request."),
        ("COUNSEL", "Could anyone {w} that claim?"),
    ],
}

FIXED = [
    ("THE COURT", "Please be seated and we will continue."),
    ("COUNSEL", "Thank you, Your Honor."),
    ("THE WITNESS", "Yes, that is correct."),
    ("THE COURT", "Let the record reflect that the jury has returned."),
    ("COUNSEL", "Nothing further at this time."),
    ("THE WITNESS", "I am not sure, but I believe it was in the spring."),
]

NAMES = ["Rosa Delgado", "Tobias Brandt", "Ingrid Sorensen", "Kwame Mensah", "Lena Voss",
         "Hector Quintero", "Mira Castellanos", "Jonas Eklund"]
COURTS = ["Superior Court of Marlow County", "District Court, Eastfield Division",
          "Circuit Court of Pinecrest County", "Tri-County Arbitration Panel"]
SURNAMES = ["Brandt Freight", "Okafor Supply", "Halvorsen Mills", "Delgado Farms", "Nakamura Tools",
            "Whitlock Realty", "Sorensen Marine", "Tran Logistics", "Abernathy Dairy", "Quill Printing"]
REPORTERS = ["Dana Whitcombe", "Priya Nandakumar", "Luis Ferrer", "Greta Lindqvist", "Omar Haddad"]
SUPERVISORS = ["Helen Marsh", "Victor Almeida", "Sana Rahimi", "Colin Fairweather"]
TR_LABELS = ["Transcript excerpt", "Excerpt for proofing", "Rough draft excerpt",
             "Draft transcript text", "Tr. excerpt"]
REF_LABELS = ["Reference word list", "Approved spellings", "Job dictionary",
              "Glossary of correct spellings", "Ref. word list"]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def int(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], "big") % m

    def pick(self, seq):
        return seq[self.int(len(seq))]

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.int(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def tokenize(text):
    toks = []
    cur = []
    for ch in text:
        if ch.isalpha():
            cur.append(ch.lower())
        else:
            if cur:
                toks.append("".join(cur))
                cur = []
    if cur:
        toks.append("".join(cur))
    return toks


def build_transcript(r, seed, n):
    plan = [2, 1, 3, 0, 2, 4, 1, 2, 3, 1]
    e = plan[(n + seed * 3) % 10]
    s_count = max(e + 1, 3 + r.int(2))
    repeat = e >= 2 and r.int(3) == 0
    used = set()

    def draw(t):
        cands = [p for p in POOL[t] if p[0] not in used]
        if not cands:
            t = "N"
            cands = [p for p in POOL[t] if p[0] not in used]
        p = r.pick(cands)
        used.add(p[0])
        return t, p

    types_w = ["N", "N", "N", "A", "P", "D", "B", "O", "N", "P", "A"]
    turns = []  # dict: sp, tpl, word, pair, wrong
    name = r.pick(NAMES)

    def make(t, p, wrong, frame=None):
        if frame is None:
            frame = r.pick(FRAMES[t])
        sp, tpl = frame
        word = p[1] if wrong else p[0]
        text = tpl.format(w=word, p=name)
        return {"sp": sp, "text": text, "pair": p, "wrong": wrong}

    remaining = e
    others = s_count
    if repeat:
        t, p = draw("N")
        fr = r.shuffle(FRAMES["N"])
        turns.append(make(t, p, True, fr[0]))
        turns.append(make(t, p, True, fr[1]))
        remaining = e - 2
        others = s_count - 2
    wrong_idx = set(r.shuffle(list(range(others)))[:remaining])
    for i in range(others):
        t, p = draw(r.pick(types_w))
        turns.append(make(t, p, i in wrong_idx))
    fixed = r.shuffle(FIXED)[:1 + r.int(2)]
    for sp, text in fixed:
        turns.append({"sp": sp, "text": text, "pair": None, "wrong": False})
    turns = r.shuffle(turns)
    transcript = " ".join(f"{t['sp']}: {t['text']}" for t in turns)
    wrongmap = {}
    for t in turns:
        if t["wrong"]:
            wrongmap[t["pair"][1]] = t["pair"][0]
    toks = tokenize(transcript)
    errors = []
    for tok in toks:
        if tok in wrongmap:
            errors.append({"misspelled": tok, "correction": wrongmap[tok]})
    correct = set(toks) - set(wrongmap)
    for v in wrongmap.values():
        correct.add(v)
    return transcript, sorted(correct), errors


def build_input(r, seed, n, transcript, ref_sorted):
    layout = (n + seed) % 4
    ref_first = r.int(2) == 1
    alpha = r.int(2) == 1
    ref = list(ref_sorted) if alpha else r.shuffle(ref_sorted)
    trl = r.pick(TR_LABELS)
    refl = r.pick(REF_LABELS)
    court = r.pick(COURTS)
    a, b = r.shuffle(SURNAMES)[:2]
    rep = r.pick(REPORTERS)
    sup = r.pick(SUPERVISORS)
    dk = f"{r.int(90) + 10}-CV-{r.int(9000) + 1000}"
    job = f"J{seed}{n:02d}-{r.int(900) + 100}"
    p1 = r.int(200) + 5
    l1 = r.int(15) + 1
    l2 = l1 + r.int(8) + 6
    ref_csv = ", ".join(ref)

    if layout == 0:
        head = (f"{court}\nMatter: {a} v. {b}   Docket {dk}\n"
                f"Reporter: {rep}   Job ref {job}   Page {p1}\n"
                f"Task: spelling proofread of the rough draft before certification\n")
        tr_block = f"{trl} (page {p1}, lines {l1}-{l2}):\n{transcript}\n"
        rows = ["| entry | word | status |"]
        for i, w in enumerate(ref):
            rows.append(f"| {i + 1:02d} | {w} | approved |")
        ref_block = f"{refl}\n" + "\n".join(rows) + "\n"
        parts = [head, ref_block, tr_block] if ref_first else [head, tr_block, ref_block]
        return "\n".join(parts)
    if layout == 1:
        intro = (f"Hi {rep}, it's {sup} from the scheduling desk. The {a} v. {b} matter "
                 f"(docket {dk}, job {job}) goes out to counsel by end of day Thursday, and the "
                 f"{trl.lower()} below still needs a spelling pass.")
        ex = transcript
        lst = (f"The {refl.lower()} we have on file for this job: {ref_csv}. Please check each "
               f"word in the excerpt against that list and tell me which occurrences are "
               f"misspelled, what the correct spelling is, and how many there are.")
        if ref_first:
            return f"{intro}\n\n{lst}\n\nHere is the text:\n\n{ex}\n\nThanks, {sup}"
        return f"{intro}\n\n{ex}\n\n{lst}\n\nThanks, {sup}"
    if layout == 2:
        d1 = (f"=== Document 1: Job cover sheet ===\nCourt: {court}\nCase: {a} v. {b}, "
              f"docket {dk}\nJob ref {job}; reporter {rep}; pages {p1} to {p1 + 1}\n")
        d2 = f"=== Document 2: {trl} (lines {l1}-{l2}) ===\n{transcript}\n"
        d3 = f"=== Document 3: {refl} ===\n{ref_csv}\n"
        d4 = (f"=== Document 4: Note from {sup} ===\nPlease leave speaker labels alone. "
              f"Compare the draft with the list in the other document and report any "
              f"misspelled words with their corrections.\n")
        mid = [d3, d2] if ref_first else [d2, d3]
        return "\n".join([d1] + mid + [d4])
    tail = (f"[Draft page {p1}, lines {l1}-{l2}, {a} v. {b}, docket {dk}, job {job}, "
            f"reporter {rep}]\n{refl} for this job:\n{ref_csv}\n\n"
            f"Reporter's note from {sup}: please proofread the draft above for spelling "
            f"against this list before it is certified.")
    return f"{transcript}\n\n{tail}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        r = R(args.seed, n)
        transcript, ref, errors = build_transcript(r, args.seed, n)
        text = build_input(r, args.seed, n, transcript, ref)
        key = " ".join(text.lower().split())
        k = 0
        while key in seen:
            k += 1
            text = text + f"\nRevision {k}"
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": {
                "transcript": transcript,
                "reference_words": ref,
                "errors": errors,
            },
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
