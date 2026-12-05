import argparse
import hashlib
import json
import sys
import datetime


class Rng:
    def __init__(self, seed, n):
        self.base = f"{seed}-{n}"
        self.k = 0

    def r(self, m):
        h = hashlib.sha256(f"{self.base}-{self.k}".encode()).hexdigest()
        self.k += 1
        return int(h[:12], 16) % m

    def ch(self, seq):
        return seq[self.r(len(seq))]

    def sample(self, seq, k):
        pool = list(seq)
        out = []
        for _ in range(k):
            out.append(pool.pop(self.r(len(pool))))
        return out


LABELS = [
    "Produce /s/ in word-initial position",
    "Produce /r/ in conversation",
    "Follow two-step directions",
    "Use three-word phrases",
    "Name 10 common objects",
    "Maintain fluent speech in conversation",
    "Answer wh-questions about a short story",
    "Use past tense -ed in sentences",
    "Request items using a core-word phrase",
    "Produce /k/ and /g/ in word-final position",
    "Identify rhyming word pairs",
    "Use plural -s in structured tasks",
    "Retell a story with beginning, middle and end",
    "Take turns in a 3-turn conversation exchange",
    "Use a slow rate with easy onset",
    "Label emotions from picture cards",
    "Produce /l/ blends in words",
    "Sequence four picture cards",
    "Use pronouns he and she correctly",
    "Respond to yes/no questions",
    "Greet a peer with eye contact",
    "Use voice at a comfortable loudness level",
    "Imitate vowel sounds in CV syllables",
    "Describe an object using two attributes",
]
SCEN = ["met", "near", "progressing", "no_change", "regressed", "dropped", "not_assessed"]
CLINICS = ["Lakeside Speech Clinic", "Maple Grove Therapy Center", "Northfield Learning Services",
           "Harbor Pediatric Rehab", "Cedar Valley Communication Center", "Brookside School District"]
CLINICIANS = ["J. Alvarez", "M. Okafor", "T. Lindqvist", "R. Banerjee", "S. Whitcombe", "K. Duarte"]
SETTINGS = ["school", "outpatient clinic", "teletherapy", "home visit", "classroom pull-out"]
DATA_CUES = ["attended", "data collected", "seen"]
NO_CUES = ["cancelled", "no show", "client absent", "not targeted"]
NOTES_D = ["", "cues faded", "needed models", "good carryover", "distracted", "independent"]
NOTES_N = ["family illness", "rescheduled", "clinic closed", "field trip", "no call"]


def rise(k, lo, hi):
    return [lo + (hi - lo) * (i + 1) // (k + 1) for i in range(k)]


def build_obj(rng, label, scen, dates7):
    T = rng.ch([60, 65, 70, 75, 80, 85, 90])
    R = 1 + rng.r(3)
    lo = 20 if scen == "regressed" else 10
    bmax = min(55, T - 25)
    B = rng.ch(list(range(lo, bmax + 1, 5)))
    total = 20 if scen in ("no_change", "regressed") else rng.ch([10, 12, 15, 20, 20, 25])
    nm = (T * total + 99) // 100 - 1
    hm = nm + 1
    if scen == "not_assessed":
        n_total = 1 + rng.r(3)
        d = 0
        m = n_total
        kinds = []
    else:
        d = 3 + rng.r(3)
        m = rng.r(3)
        n_total = d + m
        if scen == "met":
            kinds = [("miss", p) for p in rise(d - R, B, T - 5)] + [("hit", 0)] * R
        elif scen == "near":
            kinds = [("miss", p) for p in rise(d - R, B, T - 10)] + [("near", 0)] + [("hit", 0)] * (R - 1)
        elif scen == "progressing":
            kinds = [("miss", B + (T - 10 - B) * (i + 1) // d) for i in range(d)]
        elif scen == "no_change":
            kinds = [("pct", B + 5 * (rng.r(3) - 1)) for _ in range(d - 1)] + [("pct", B)]
        elif scen == "regressed":
            kinds = [("pct", B + 5 * (1 + rng.r(3))) for _ in range(d - 1)] + [("pct", B - 10)]
        else:
            h = min(R, d - 1)
            kinds = [("miss", p) for p in rise(d - 1 - h, B, T - 15)] + [("hit", 0)] * h + [("miss", T - 10)]
    nd = set(rng.sample(list(range(n_total)), m))
    idxs = sorted(rng.sample(list(range(7)), n_total))
    sessions = []
    ki = 0
    for pos in range(n_total):
        date = dates7[idxs[pos]]
        if pos in nd:
            sessions.append({"date": date, "ok": False, "c": 0, "t": 0, "cue": rng.ch(NO_CUES),
                             "note": rng.ch(NOTES_N), "mins": 0})
        else:
            kind, p = kinds[ki]
            ki += 1
            if kind == "hit":
                if rng.r(2) == 0:
                    c = hm
                else:
                    c = min(total, hm + rng.r(total - hm + 1))
            elif kind == "near":
                c = nm
            elif kind == "miss":
                c = min(nm, max(0, (p * total + 50) // 100))
            else:
                c = min(total, max(0, (p * total + 50) // 100))
            sessions.append({"date": date, "ok": True, "c": c, "t": total, "cue": rng.ch(DATA_CUES),
                             "note": rng.ch(NOTES_D), "mins": rng.ch([20, 30, 45])})
    return {"label": label, "T": T, "R": R, "B": B, "sessions": sessions}


def crit_line(style, o, P):
    T, R, B = P(o["T"]), o["R"], P(o["B"])
    if style == 0:
        return f"Criterion: {T} accuracy in {R} consecutive sessions | Baseline: {B}"
    if style == 1:
        return f"Baseline {B}; target {T}; to be met in {R} consecutive sessions"
    if style == 2:
        return f"Mastery: {T} across {R} sessions in a row (baseline {B})"
    return f"Goal {T} | {R} consecutive sessions required | BL {B}"


def render_a(rng, cid, objs, clinic, clinician, setting):
    P = lambda v: f"{v}%"
    lines = []
    if rng.r(2):
        lines.append(f"{cid} - Speech-Language Therapy Data Sheet")
        lines.append(f"Clinic: {clinic} | Clinician: {clinician}, SLPA | Setting: {setting}")
    else:
        lines.append(f"{clinic} - Therapy Data Sheet")
        lines.append(f"{cid} | Clinician: {clinician}, SLPA | Setting: {setting}")
    cs = rng.r(4)
    ts = rng.r(3)
    ns = rng.r(2)
    for n, o in enumerate(objs, 1):
        lines.append("")
        lines.append(f"Objective {n}: {o['label']}" if ns else f"{n}. {o['label']}")
        lines.append("   " + crit_line(cs, o, P))
        if ts == 0:
            lines.append("   Date | Status | Correct/Total | Min | Note")
        elif ts == 1:
            lines.append("   Date | Correct | Total | Status")
        else:
            lines.append("   Status | Date | Trials (correct of total)")
        for s in o["sessions"]:
            if ts == 0:
                lines.append(f"   {s['date']} | {s['cue']} | {s['c']}/{s['t']} | {s['mins'] or '-'} | {s['note'] or '-'}")
            elif ts == 1:
                lines.append(f"   {s['date']} | {s['c']} | {s['t']} | {s['cue']}")
            else:
                lines.append(f"   {s['cue']} | {s['date']} | {s['c']} of {s['t']}")
    return "\n".join(lines)


def render_b(rng, cid, objs, clinic, clinician, setting):
    pw = rng.r(2)
    P = (lambda v: f"{v} percent") if pw else (lambda v: f"{v}%")
    if rng.r(2):
        intro = (f"{cid} is seen for speech-language therapy at {clinic} with {clinician}, SLPA, in a {setting} setting. "
                 f"The data below were pulled from the treatment objectives sheet.")
    else:
        intro = (f"Please write up progress for {cid}, who attends therapy at {clinic} ({setting}). "
                 f"Notes from the SLPA data sheet follow.")
    ps = rng.r(2)
    es = rng.r(2)
    paras = [intro]
    for n, o in enumerate(objs, 1):
        if ps:
            head = (f"Objective {n}, {o['label']}, has a criterion of {P(o['T'])} accuracy over "
                    f"{o['R']} consecutive sessions and a baseline of {P(o['B'])}.")
        else:
            head = (f"For objective {n} ({o['label']}) the target is {P(o['T'])} for {o['R']} sessions in a row, "
                    f"starting from a baseline of {P(o['B'])}.")
        ents = []
        for s in o["sessions"]:
            if es:
                ents.append(f"{s['date']} logged as {s['cue']}, {s['c']} of {s['t']} trials correct")
            else:
                ents.append(f"on {s['date']} ({s['cue']}) {s['c']}/{s['t']} correct")
        paras.append(head + " Session record: " + "; ".join(ents) + ".")
    return "\n\n".join(paras)


def render_c(rng, cid, objs, clinic, clinician, setting):
    P = lambda v: f"{v}%"
    out = ["--- DOC 1: Intake summary ---",
           f"{cid}, referred for speech-language services. Site: {clinic}. Setting: {setting}. "
           f"Supervising SLP reviews data monthly; treatment provided by {clinician}, SLPA.",
           "",
           "--- DOC 2: Treatment plan (objectives) ---"]
    cs = rng.r(4)
    for n, o in enumerate(objs, 1):
        out.append(f"Obj {n}: {o['label']}")
        out.append("   " + crit_line(cs, o, P))
    out.append("")
    out.append("--- DOC 3: Session log ---")
    rows = []
    for n, o in enumerate(objs, 1):
        for k, s in enumerate(o["sessions"]):
            rows.append((s["date"], n, k, s))
    rows.sort(key=lambda x: (x[0], x[1], x[2]))
    ls = rng.r(2)
    for date, n, k, s in rows:
        if ls:
            out.append(f"{date} | Obj {n} | {s['cue']} | {s['c']}/{s['t']}")
        else:
            out.append(f"{date}  Obj {n}  {s['cue']}  correct {s['c']}, total {s['t']}")
    out.append("")
    out.append("--- DOC 4: Therapist note ---")
    out.append("Carryover practice sent home with caregiver; next team review at end of month.")
    return "\n".join(out)


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seed, N = a.seed, a.per_task
    seen = set()
    for i in range(N):
        rng = Rng(seed, i)
        idx = seed * N + i
        letters = "ABCDEFGHJKLMNPRSTVW"
        cid = f"Client {rng.ch(letters)}{rng.ch(letters)}-{1000 + rng.r(9000)}"
        start = datetime.date(2025, 1, 6) + datetime.timedelta(days=rng.r(300))
        dates7 = []
        cur = start
        for _ in range(7):
            dates7.append(cur.isoformat())
            cur = cur + datetime.timedelta(days=rng.ch([2, 3, 5, 7]))
        nobj = 2 + rng.r(3)
        forced = SCEN[idx % 7]
        mode = rng.r(10)
        scens = [forced]
        for _ in range(nobj - 1):
            if forced == "met" and mode < 5:
                scens.append("met")
            elif forced != "met" and mode < 4:
                scens.append(rng.ch([x for x in SCEN if x != "met"]))
            else:
                scens.append(rng.ch(SCEN))
        labels = rng.sample(LABELS, nobj)
        objs = [build_obj(rng, labels[k], scens[k], dates7) for k in range(nobj)]
        clinic = rng.ch(CLINICS)
        clinician = rng.ch(CLINICIANS)
        setting = rng.ch(SETTINGS)
        layout = idx % 3
        if layout == 0:
            text = render_a(rng, cid, objs, clinic, clinician, setting)
        elif layout == 1:
            text = render_b(rng, cid, objs, clinic, clinician, setting)
        else:
            text = render_c(rng, cid, objs, clinic, clinician, setting)
        if norm(text) in seen:
            text += f"\nForm ref {i}-{seed}"
        seen.add(norm(text))
        facts = {
            "client_id": cid,
            "objectives": [
                {
                    "label": o["label"],
                    "target_percent": o["T"],
                    "required_sessions": o["R"],
                    "baseline_percent": o["B"],
                    "sessions": [
                        {
                            "session_date": s["date"],
                            "session_status": "data_taken" if s["ok"] else "no_data",
                            "trials_correct": s["c"],
                            "trials_total": s["t"],
                        }
                        for s in o["sessions"]
                    ],
                }
                for o in objs
            ],
        }
        row = {"id": f"d-s{seed}-t872-{i:02d}", "sample_no": 872, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
