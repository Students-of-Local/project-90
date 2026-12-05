import argparse
import datetime
import hashlib
import json

FIRST = ["Mara", "Theo", "Imani", "Jonas", "Priya", "Lucas", "Nadia", "Owen", "Selah", "Kiran",
         "Odette", "Rafael", "Yuki", "Tamsin", "Basil", "Leona", "Dmitri", "Esme", "Hugo", "Anika"]
LAST = ["Ellison", "Brandt", "Okafor", "Lindqvist", "Moreau", "Castellano", "Whitfield", "Nakamura",
        "Abara", "Duvall", "Hartigan", "Sorensen", "Pellegrino", "Vasquez", "Tillman", "Raghavan",
        "Kowalczyk", "Mbeki", "Fairweather", "Ostrander", "Delacroix", "Yoshida"]
LABELS = [
    "Produce /s/ in initial position of words",
    "Produce /r/ in medial position of words",
    "Follow two-step directions",
    "Name common objects from pictures",
    "Use past tense -ed in sentences",
    "Answer wh- questions about a brief story",
    "Produce /k/ in final position of words",
    "Use regular plural -s in short phrases",
    "Request items using a complete sentence",
    "Maintain topic for three conversational turns",
    "Identify categories for pictured items",
    "Produce two-syllable words without syllable deletion",
    "Use pronouns he and she correctly in sentences",
    "Retell a brief story in sequence",
    "Initiate greetings with peers",
    "Decrease repetitions during structured speaking tasks",
    "Produce /l/ blends in conversation",
    "Use a soft vocal onset during reading aloud",
    "Follow one-step directions with visual cues",
    "Label emotions from pictured faces",
    "Use a communication device to make requests",
    "Produce /th/ in initial position of words",
    "Answer yes/no questions accurately",
    "Describe an object using three attributes",
    "Sequence a three-step routine verbally",
]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
TRIALS = [5, 6, 7, 9, 10, 12, 15, 20, 25, 30]
SCENS = [("met", "none"), ("met_exact", "none"), ("prog", "none"), ("same", "none"),
         ("regress", "none"), ("single_above", "none"), ("single_same", "none"),
         ("single_below", "none"), ("prog", "high"), ("regress", "high"), ("met", "low"),
         ("same", "high")]
NOTES = ["good attention", "needed repeated models", "distracted by noise", "engaged and cooperative",
         "minimal cues needed", "caregiver observed", "slow start, improved", "used visual prompts",
         "self-corrected often", "enjoyed the activity"]
METAS = ["Clinic: Harbor Speech and Hearing", "Setting: individual treatment, clinic room",
         "Supervising SLP: R. Alvarez, CCC-SLP", "Prepared by: SLPA T. Nwosu",
         "Reporting period: current treatment block", "Service: speech-language therapy, twice weekly",
         "Diagnosis category: articulation and language"]


class Rng:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def raw(self):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], "big")

    def below(self, k):
        return self.raw() % k

    def between(self, a, b):
        return a + self.below(b - a + 1)

    def pick(self, seq):
        return seq[self.below(len(seq))]

    def shuffle(self, seq):
        lst = list(seq)
        for i in range(len(lst) - 1, 0, -1):
            j = self.below(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def pc(c, t):
    return (200 * c + t) // (2 * t)


def find(r, desired, pred):
    best = None
    for t in r.shuffle(TRIALS):
        cand = None
        for c in range(t + 1):
            p = pc(c, t)
            if pred(p):
                dist = abs(p - desired)
                if cand is None or dist < cand[0]:
                    cand = (dist, c, t)
        if cand is None:
            continue
        if cand[0] <= 6:
            return (cand[1], cand[2])
        if best is None or cand[0] < best[0]:
            best = cand
    if best is None:
        return (0, 10)
    return (best[1], best[2])


def make_calendar(r, count):
    d = datetime.date(2025, r.between(1, 9), r.between(1, 25))
    out = []
    for _ in range(count):
        out.append(d)
        d = d + datetime.timedelta(days=r.between(2, 8))
    return out


def fmt_date(d, style):
    if style == 0:
        return f"{d.month:02d}/{d.day:02d}"
    if style == 1:
        return f"{MONTHS[d.month - 1]} {d.day}"
    if style == 2:
        return f"{d.month:02d}-{d.day:02d}"
    return d.isoformat()


def build_objective(r, label, scen, cal, dstyle):
    base, trap = scen
    target = 5 * r.between(12, 18)
    baseline = 5 * r.between(3, (target - 15) // 5)
    anyp = lambda p: True
    fulls = []
    if base == "single_above":
        fulls = [find(r, min(target - 5, baseline + r.between(2, 4) * 5), lambda p: baseline < p < target)]
    elif base == "single_same":
        fulls = [find(r, baseline, lambda p: p == baseline)]
    elif base == "single_below":
        fulls = [find(r, max(0, baseline - 15), lambda p: p < baseline)]
    else:
        nfull = r.between(2, 4)
        early = [find(r, max(0, min(100, baseline + r.between(-1, 2) * 5)), anyp) for _ in range(nfull - 2)]
        if base == "met_exact":
            prev = find(r, max(5, target - r.between(2, 5) * 5), lambda p: p < target)
            final = find(r, target, lambda p: p == target)
        elif base == "met":
            prev = find(r, max(5, target - r.between(2, 5) * 5), lambda p: p < target)
            add = r.pick([0, 5, 10])
            final = find(r, min(100, target + add), lambda p: p >= target)
        elif base == "prog":
            lo = max(5, baseline - 5) // 5
            hi = max(lo, (target - 15) // 5)
            prev = find(r, 5 * r.between(lo, hi), lambda p: p <= target - 10)
            pp = pc(*prev)
            final = find(r, min(target - 5, pp + r.between(1, 4) * 5), lambda p: pp < p < target)
        elif base == "same":
            prev = find(r, 5 * r.between(max(baseline, 20) // 5, (target - 10) // 5), lambda p: p < target)
            pp = pc(*prev)
            final = find(r, pp, lambda p: p == pp)
        else:  # regress
            prev = find(r, 5 * r.between(max(baseline, 30) // 5, (target - 5) // 5),
                        lambda p: 25 <= p < target)
            pp = pc(*prev)
            final = find(r, max(0, pp - r.between(1, 5) * 5), lambda p: p < pp)
        fulls = early + [prev, final]
    items = [{"type": "full", "c": c, "t": t} for (c, t) in fulls]
    for _ in range(r.pick([0, 0, 1, 1, 2])):
        pos = r.below(len(items))
        t = r.pick([3, 4, 5, 6])
        items.insert(pos, {"type": "partial", "c": r.between(0, t), "t": t})
    if trap == "high":
        t = r.pick([3, 4, 5])
        items.append({"type": "partial", "c": t, "t": t})
    elif trap == "low":
        t = r.pick([4, 5, 6])
        items.append({"type": "partial", "c": r.between(0, 1), "t": t})
    idxs = sorted(r.shuffle(list(range(len(cal))))[:len(items)])
    sessions = []
    for it, ix in zip(items, idxs):
        sessions.append({"date": fmt_date(cal[ix], dstyle), "session_type": it["type"],
                         "correct": it["c"], "trials": it["t"], "_idx": ix})
    return {"label": label, "target_percent": target, "baseline_percent": baseline, "sessions": sessions}


def cue_cell(r, typ):
    if typ == "full":
        return r.pick(["full session", "full"])
    return r.pick(["partial session", "cut short", "left early"])


def cue_note(r, typ):
    if typ == "full":
        return r.pick(["full session", "full"])
    return r.pick(["partial session", "cut short", "client left early"])


def render_table(r, name, objs, st, v):
    pct = st["pct"]
    out = []
    if v == 0:
        out.append(f"{name} - speech-language treatment data sheet")
    elif v == 1:
        out.append("SPEECH-LANGUAGE TREATMENT DATA SHEET")
        out.append(f"Client: {name}")
    else:
        out.append(f"Treatment data sheet kept for {name} (individual speech-language therapy)")
    for m in r.shuffle(METAS)[:r.between(2, 3)]:
        out.append(m)
    out.append("")
    sep = r.pick([" | ", "\t", " ; "])
    notes = r.below(10) < 7
    cols = ["date", "score", "type"] + (["note"] if notes else [])
    if r.below(2):
        cols = r.shuffle(cols)
    names = {"date": r.pick(["Date", "Session date"]),
             "score": r.pick(["Score", "Correct/Trials", "Trials correct"]),
             "type": r.pick(["Session", "Type", "Length"]),
             "note": "Comments"}
    hs = r.below(4)
    ci = r.below(2)
    swap = r.below(2)
    for i, o in enumerate(objs, 1):
        lab = o["label"]
        title = [f"Objective {i}: {lab}", f"{i}. {lab}", f"STG {i} - {lab}", f"Obj {i}: {lab}"][hs]
        parts = [f"{st['cw']}: {pct(o['target_percent'])}", f"{st['bw']}: {pct(o['baseline_percent'])}"]
        if swap:
            parts.reverse()
        if ci:
            out.append(title + "  [" + ", ".join(parts) + "]")
        else:
            out.append(title)
            out.append("   " + "   ".join(parts))
        out.append(sep.join(names[c] for c in cols))
        for s in o["sessions"]:
            cell = {"date": s["date"], "score": f"{s['correct']}/{s['trials']}",
                    "type": cue_cell(r, s["session_type"]), "note": r.pick(NOTES)}
            out.append(sep.join(cell[c] for c in cols))
        out.append("")
    out.append("Progress summary: to be completed by the SLPA from the data above.")
    return "\n".join(out)


def prose_sess(r, s):
    d = s["date"]
    score = f"{s['correct']}/{s['trials']}" if r.below(3) else f"{s['correct']} of {s['trials']}"
    if s["session_type"] == "full":
        return r.pick([f"{d} (full session) {score}", f"on {d} a full session, {score}",
                       f"{d} full, {score} correct"])
    return r.pick([f"{d} partial session, {score}", f"on {d} the session was cut short, {score}",
                   f"{d} client left early, {score}"])


def render_prose(r, name, objs, st, v):
    pct = st["pct"]
    cwp = r.pick(["criterion", "mastery criterion", "target"])
    bwp = r.pick(["baseline", "starting level", "BL"])
    if v == 0:
        intro = f"{name} was seen for individual speech-language treatment during this block, and these are the assistant's data entries."
    elif v == 1:
        intro = f"Running treatment data for {name} follow, written up from the session sheets."
    else:
        intro = f"Clinic notes: the client, {name}, has been working on the objectives below under the supervising SLP."
    paras = [intro]
    ords = ["First", "Second", "Third", "Fourth"]
    for i, o in enumerate(objs):
        lab = o["label"]
        sess = "; ".join(prose_sess(r, s) for s in o["sessions"])
        t = pct(o["target_percent"])
        b = pct(o["baseline_percent"])
        form = r.below(3)
        if form == 0:
            paras.append(f'{ords[i]} objective: "{lab}". The {cwp} is {t} and the {bwp} was {b}. Data: {sess}.')
        elif form == 1:
            paras.append(f'Working on "{lab}" (baseline {b}, criterion {t}). Sessions: {sess}.')
        else:
            paras.append(f'Objective "{lab}" has a {cwp} of {t}; before treatment the client was at {b}. Scored sessions: {sess}.')
    paras.append(r.pick(["The caregiver was updated on home practice.",
                         "Next block will continue with the same targets pending the supervisor's review.",
                         "The client was cooperative throughout and the supervising SLP reviewed the sheet."]))
    return "\n\n".join(paras)


def render_packet(r, name, objs, st, v):
    pct = st["pct"]
    out = []
    if v == 0:
        out.append(f"{name} - speech-language treatment packet")
    elif v == 1:
        out.append("Speech-language treatment packet")
        out.append(f"Client: {name}")
    else:
        out.append(f"Speech-language treatment packet prepared for {name} by the clinic assistant")
    out.append("")
    out.append("[1] MEMO FROM SUPERVISING SLP")
    out.append(r.pick([
        "Please review the plan and the session notes below and document progress toward each objective for the chart.",
        "Attached are the plan and the notes from this block. Write up where each objective stands for the record."]))
    out.append("")
    out.append("[2] TREATMENT PLAN")
    ps = r.below(2)
    for i, o in enumerate(objs, 1):
        if ps:
            out.append(f"  {i}. {o['label']} - {st['cw']} {pct(o['target_percent'])}; {st['bw']} {pct(o['baseline_percent'])}")
        else:
            out.append(f"  {i}. {o['label']}")
            out.append(f"     {st['cw']}: {pct(o['target_percent'])}, {st['bw']}: {pct(o['baseline_percent'])}")
    out.append("")
    by = {}
    for o in objs:
        for s in o["sessions"]:
            by.setdefault(s["_idx"], []).append((o["label"], s))
    k = 3
    lf = r.below(2)
    for ix in sorted(by):
        date = by[ix][0][1]["date"]
        out.append(f"[{k}] SESSION NOTE {date}")
        for lab, s in by[ix]:
            cue = cue_note(r, s["session_type"])
            score = f"{s['correct']}/{s['trials']}"
            if lf:
                out.append(f"  {lab}: {score}, {cue}")
            else:
                out.append(f"  {lab} ({cue}): {score}")
        out.append(f"  Comments: {r.pick(NOTES)}")
        out.append("")
        k += 1
    return "\n".join(out).rstrip()


def build_case(seed, n):
    r = Rng(seed, n)
    idx = seed * 10 + n
    first = FIRST[idx % len(FIRST)]
    last = LAST[(idx * 3 + r.below(4)) % len(LAST)]
    if r.below(5) == 0:
        name = f"{first} {chr(65 + r.below(26))}. {last}"
    else:
        name = f"{first} {last}"
    nobj = r.pick([1, 2, 2, 3, 3, 4])
    labels = r.shuffle(LABELS)[:nobj]
    cal = make_calendar(r, 8)
    dstyle = r.below(4)
    objs = []
    for j, lab in enumerate(labels):
        scen = SCENS[(idx * 5 + j * 7) % len(SCENS)]
        objs.append(build_objective(r, lab, scen, cal, dstyle))
    st = {"cw": r.pick(["Criterion", "Mastery criterion", "Target", "Crit"]),
          "bw": r.pick(["Baseline", "BL", "Starting level"])}
    if r.below(3) == 0:
        st["pct"] = lambda p: f"{p} percent"
    else:
        st["pct"] = lambda p: f"{p}%"
    layout = idx % 3
    v = (idx // 3) % 3
    if layout == 0:
        text = render_table(r, name, objs, st, v)
    elif layout == 1:
        text = render_prose(r, name, objs, st, v)
    else:
        text = render_packet(r, name, objs, st, v)
    facts_objs = []
    for o in objs:
        facts_objs.append({
            "label": o["label"],
            "target_percent": o["target_percent"],
            "baseline_percent": o["baseline_percent"],
            "sessions": [{"date": s["date"], "session_type": s["session_type"],
                          "correct": s["correct"], "trials": s["trials"]} for s in o["sessions"]],
        })
    return text, {"client": name, "objectives": facts_objs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build_case(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            text = text + "\nChart reviewed."
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t872-{n:02d}", "sample_no": 872, "input": text, "facts": facts}
        print(json.dumps(row, ensure_ascii=True))


if __name__ == "__main__":
    main()
