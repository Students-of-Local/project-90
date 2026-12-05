import argparse
import hashlib
import json

PLACES = ["Harbor Pier", "Market Street", "Dock Crane", "Rooftop", "Alley Door", "Canal Bridge",
          "Station Platform", "Orchard Gate", "Lighthouse Stairs", "Night Diner", "Salt Flats",
          "Train Yard", "Clock Tower", "Fish Market", "Hill Road", "Ferry Landing", "Garden Wall",
          "Quarry Edge", "Bus Depot", "Mill Pond"]
SHOTS = ["Wide", "Pan", "Close", "Dusk", "Medium", "Tilt", "Insert", "Tracking", "Overhead",
         "Two Shot", "Dawn", "Reverse"]
SHOWS = ["Harbor Lights", "Paper Kites", "Northline", "Salt Road", "Glass Orchard", "Quiet Harvest",
         "Second Tide", "Copper Hill", "Low Season", "Winter Ferry"]
LABS = ["Brightgate Labs", "Mill Creek Film Lab", "Redfern Film Services", "Ashford Lab",
        "Tern Street Processing", "Halden Film Works"]
NOTES = ["pickup", "VFX plate", "temp mix", "approved", "hold for review", "alt angle",
         "title behind", "reuse of earlier shot", "director pick", "stock insert"]
PFX = ["KJ", "KN", "KK", "KL", "KM", "KP", "EK", "FJ"]
LABELS = [("Clip", "Key No", "Src In", "Src Out", "Dur"),
          ("Clip name", "Keycode", "Source In", "Source Out", "Duration"),
          ("Shot", "KN", "TC IN", "TC OUT", "Listed Dur"),
          ("Name", "Edge code", "IN", "OUT", "Length")]
EVLAB = [("keycode", "source in", "source out", "duration"),
         ("key number", "TC in", "TC out", "dur"),
         ("edge code", "in", "out", "listed length"),
         ("KN", "src in", "src out", "runtime")]
LABKEYCOL = ["Printed key", "Edge code", "Key No", "Keycode"]
CUES = {24: ["24 fps", "24fps", "24 fps NDF"], 25: ["25 fps", "25fps", "25 fps NDF"],
        30: ["30 fps", "30fps", "30 fps NDF"]}
RATE_LINES = ["Frame rate: {c}", "Timebase {c}", "Counter set to {c}", "Rate {c}", "Running at {c}"]


class Rng:
    def __init__(self, seed, idx, salt):
        self.seed = seed
        self.base = idx * 1000 + salt * 100000
        self.k = 0

    def n(self):
        self.k += 1
        d = hashlib.sha256(f"{self.seed}-{self.base + self.k}".encode()).digest()
        return int.from_bytes(d[:8], "big")

    def rint(self, a, b):
        return a + self.n() % (b - a + 1)

    def pick(self, seq):
        return seq[self.n() % len(seq)]

    def shuffle(self, lst):
        keyed = sorted((self.n(), i) for i in range(len(lst)))
        return [lst[i] for _, i in keyed]


def fmt(fr, rate):
    f = fr % rate
    s = (fr // rate) % 60
    m = (fr // (rate * 60)) % 60
    h = fr // (rate * 3600)
    return f"{h:02d}:{m:02d}:{s:02d}:{f:02d}"


def corrupt(tc, r, rate):
    h, m, s, f = tc.split(":")
    t = r.n() % 4
    if t in (0, 1):
        f = f"{rate + r.rint(0, 5):02d}"
    elif t == 2:
        s = f"{r.rint(60, 99):02d}"
    else:
        m = f"{r.rint(60, 99):02d}"
    return f"{h}:{m}:{s}:{f}"


def tc_for(kind, rate, r):
    if kind == "before":
        fin = r.rint(rate * 30, rate * 3600 * 3)
        back = r.rint(1, rate * 8)
        fout = fin - back
        dur = back if r.n() % 2 else r.rint(rate, rate * 10)
        return fmt(fin, rate), fmt(fout, rate), fmt(dur, rate)
    fin = r.rint(rate * 30, rate * 3600 * 9)
    if r.n() % 3 == 0:
        fin = fin - fin % rate + rate - 1
    d = r.rint(rate, rate * 14)
    fout = fin + d
    if kind == "ok":
        return fmt(fin, rate), fmt(fout, rate), fmt(d, rate)
    if kind == "dur":
        delta = r.pick([1, -1, rate, -rate, r.rint(2, 9), -r.rint(2, 9)])
        d2 = d + delta
        if d2 <= 0:
            d2 = d + abs(delta)
        if d2 == d:
            d2 = d + 1
        return fmt(fin, rate), fmt(fout, rate), fmt(d2, rate)
    # invalid code
    a, b, c = fmt(fin, rate), fmt(fout, rate), fmt(d, rate)
    if r.n() % 10 < 7:
        a = corrupt(a, r, rate)
    else:
        b = corrupt(b, r, rate)
    return a, b, c


def fmtkey(p, ro, g3, g4, off):
    return f"{p} {ro:02d} {g3:04d} {g4:04d}+{off:02d}"


def mismatch(parts, own, others, r):
    p, ro, g3, g4, off = parts
    t = r.n() % 5
    cand = None
    if t == 4 and others:
        cand = r.pick(others)
    elif t == 3:
        cand = fmtkey(p, ro + 1 if ro < 99 else ro - 1, g3, g4, off)
    elif t == 2:
        p2 = r.pick([x for x in PFX if x != p])
        cand = fmtkey(p2, ro, g3, g4, off)
    elif t == 1:
        cand = fmtkey(p, ro, g3, g4, (off + r.rint(1, 7)) % 16)
    else:
        s = f"{g4:04d}"
        if s[1] != s[2]:
            s = s[0] + s[2] + s[1] + s[3]
            cand = fmtkey(p, ro, g3, int(s), off)
    if cand is None or cand == own:
        cand = fmtkey(p, ro, g3, (g4 + r.rint(1, 9)) % 10000, off)
    return cand


def malformed(parts, r):
    p, ro, g3, g4, off = parts
    v = r.n() % 7
    if v == 0:
        return f"{p} {ro:02d} {g3:04d} {g4:04d}"
    if v == 1:
        return f"{p} {ro:02d} {g3 % 1000:03d} {g4:04d}+{off:02d}"
    if v == 2:
        s = f"{g4:04d}"
        pos = r.rint(0, 3)
        s = s[:pos] + "O" + s[pos + 1:]
        return f"{p} {ro:02d} {g3:04d} {s}+{off:02d}"
    if v == 3:
        return f"{p} {ro:02d} {g3:04d} {g4:04d}{r.rint(0, 9)}+{off:02d}"
    if v == 4:
        return f"{p} {ro:02d} {g3:04d} {g4:04d}+{off % 10}"
    if v == 5:
        return f"{p} {ro:02d} {g3:04d} {g4:04d}-{off:02d}"
    return f"{p[0]} {ro:02d} {g3:04d} {g4:04d}+{off:02d}"


def ftfmt(ft, comma):
    return f"{ft:,}" if (comma and ft >= 1000) else str(ft)


def build_case(seed, idx, salt):
    r = Rng(seed, idx, salt)
    rate = [24, 25, 30][(idx + seed) % 3]
    n = r.rint(2, 6)
    places = r.shuffle(PLACES)[:n + 2]
    prefix = r.pick(PFX)
    roll = r.rint(10, 99)
    g3base = r.rint(0, 9000)
    used = set()
    parts_list = []
    names = []
    for k in range(n):
        shot = r.pick(SHOTS)
        name = places[k] + " " + shot
        st = r.n() % 8
        if st == 0:
            name = name.lower()
        elif st == 1:
            name = name.upper()
        elif st == 2:
            name = name + f" T{r.rint(1, 6)}"
        names.append(name)
        while True:
            g4 = r.rint(0, 9999)
            if g4 not in used:
                used.add(g4)
                break
        parts_list.append((prefix, roll, g3base + k * r.rint(5, 40), g4, r.rint(0, 15)))
    lab_keys = [fmtkey(*p) for p in parts_list]
    clips = []
    for k in range(n):
        own = lab_keys[k]
        others = [x for j, x in enumerate(lab_keys) if j != k]
        kk = r.pick(["match"] * 5 + ["mismatch"] * 3 + ["malformed"] * 2)
        if kk == "match":
            cut = own
        elif kk == "mismatch":
            cut = mismatch(parts_list[k], own, others, r)
        else:
            cut = malformed(parts_list[k], r)
        tk = r.pick(["ok"] * 4 + ["invalid"] * 2 + ["before"] * 2 + ["dur"] * 2)
        a, b, c = tc_for(tk, rate, r)
        clips.append({"clip_name": names[k], "key_number_cut": cut, "key_number_lab": own,
                      "tc_in": a, "tc_out": b, "tc_duration": c})
    comma = r.n() % 2 == 0
    lab_rows = []
    for k in range(n):
        lab_rows.append((names[k], lab_keys[k], ftfmt(r.rint(380, 2400), comma)))
    nd = r.rint(0, 2)
    for j in range(nd):
        dn = places[n + j] + " " + r.pick(SHOTS)
        while True:
            g4 = r.rint(0, 9999)
            if g4 not in used:
                used.add(g4)
                break
        dk = fmtkey(prefix, roll, r.rint(0, 9999), g4, r.rint(0, 15))
        lab_rows.append((dn, dk, ftfmt(r.rint(380, 2400), comma)))
    lab_rows = r.shuffle(lab_rows)
    cue = r.pick(CUES[rate])
    case = {
        "r": r, "rate": rate, "clips": clips, "lab_rows": lab_rows, "cue": cue,
        "rate_line": r.pick(RATE_LINES).format(c=cue),
        "show": r.pick(SHOWS), "reel": r.rint(1, 9), "lab": r.pick(LABS),
        "rollid": r.rint(100, 999),
        "notes": [r.pick(NOTES) for _ in range(n)],
        "trk": [r.pick(["V1", "V2", "V3"]) for _ in range(n)],
        "extra_lab_names": [row[0] for row in lab_rows if row[0] not in names],
    }
    return case


def r_table(c):
    r = c["r"]
    L = r.pick(LABELS)
    cmap = {"name": L[0], "key": L[1], "in": L[2], "out": L[3], "dur": L[4]}
    fkey = {"name": "clip_name", "key": "key_number_cut", "in": "tc_in", "out": "tc_out",
            "dur": "tc_duration"}
    order = r.shuffle(["name", "key", "in", "out", "dur"])
    top = r.n() % 2 == 0
    lines = []
    lines.append(f"{c['show']} - reel {c['reel']} cut list for conform" + (f" ({c['rate_line']})" if top else ""))
    lines.append("Sent to " + c["lab"] + " for the negative check")
    lines.append("")
    lines.append(" | ".join(["Ev"] + [cmap[o] for o in order] + ["Trk", "Note"]))
    for k, cl in enumerate(c["clips"]):
        cells = [f"{k + 1:03d}"] + [cl[fkey[o]] for o in order] + [c["trk"][k], c["notes"][k]]
        lines.append(" | ".join(cells))
    lines.append("")
    lines.append(f"{c['lab']} lab report, roll {c['rollid']}")
    lines.append(" | ".join(["Clip", r.pick(LABKEYCOL), "Footage"]))
    for nm, key, ft in c["lab_rows"]:
        lines.append(f"{nm} | {key} | {ft} ft")
    lines.append("")
    if not top:
        lines.append(c["rate_line"] + " for the whole reel")
    lines.append("Prints pulled from the camera rolls; check every row before lock")
    return "\n".join(lines)


def r_prose(c):
    r = c["r"]
    start_name = r.n() % 2 == 0
    q = r.pick(['"', ""])
    T = [
        "{N} is logged with key number {kc} and runs from {i} to {o}, with a listed duration of {d} on the sheet",
        "On the cut list, {N} shows {kc} as its key number, source in {i}, source out {o} and duration {d} in the last column",
        "For {N} the editor typed the keycode {kc}; the in point reads {i}, the out point reads {o} and the length is given as {d} on that line",
    ]
    sents = []
    for k, cl in enumerate(c["clips"]):
        first = (k == 0 and start_name)
        N = cl["clip_name"] if (first or not q) else q + cl["clip_name"] + q
        t = T[0] if first else r.pick(T)
        sents.append(t.format(N=N, kc=cl["key_number_cut"], i=cl["tc_in"], o=cl["tc_out"],
                              d=cl["tc_duration"]) + ".")
    LT = [
        "The lab report prints {kl} for {N}, among other rolls on that sheet.",
        "Lab sheet entry for {N}: {kl}, footage {ft} ft in the roll.",
        "{N} is listed by the lab as {kl} on the negative report.",
    ]
    lab_s = []
    for nm, key, ft in c["lab_rows"]:
        N = q + nm + q
        if nm in c["extra_lab_names"]:
            lab_s.append(f"The lab also printed {N} as {key}, which is not in this reel at all.")
        else:
            lab_s.append(r.pick(LT).format(N=N, kl=key, ft=ft))
    closing = "Please flag every clip whose numbers do not hold up against the lab."
    if start_name:
        paras = [" ".join(sents),
                 f"That is reel {c['reel']} of {c['show']}, exported at {c['cue']} for the conform.",
                 f"{c['lab']} sent back roll {c['rollid']}. " + " ".join(lab_s), closing]
    else:
        intro = r.pick([
            f"{c['lab']} sent back its report for reel {c['reel']} of {c['show']}, and the cut list was exported at {c['cue']}. Here is what each side says.",
            f"Conform notes, {c['show']}, reel {c['reel']}. The sequence runs at {c['cue']}, and the lab report for roll {c['rollid']} came back today.",
        ])
        paras = [intro, " ".join(sents), " ".join(lab_s), closing]
    return "\n\n".join(paras)


def r_packet(c):
    r = c["r"]
    L = r.pick(LABELS)
    order = r.shuffle(["key", "in", "out", "dur"])
    lines = ["--- MESSAGE ---",
             f"Subject: {c['show']} reel {c['reel']}: key number and timecode check",
             f"Hi, the lab sent the report back this morning. {c['rate_line']}; please check the list below against it before we lock.",
             "", "--- CUT LIST ---"]
    for k, cl in enumerate(c["clips"]):
        seg = {"key": f"{L[1]} {cl['key_number_cut']}", "in": f"{L[2]} {cl['tc_in']}",
               "out": f"{L[3]} {cl['tc_out']}", "dur": f"{L[4]} {cl['tc_duration']}"}
        lines.append(f"EV{k + 1:03d} {cl['clip_name']}; " + "; ".join(seg[o] for o in order) + f"; {c['trk'][k]}")
    lines.append("")
    lines.append(f"--- LAB REPORT ({c['lab']}, roll {c['rollid']}) ---")
    for nm, key, ft in c["lab_rows"]:
        lines.append(f"{nm} => {key} ({ft} ft)")
    lines.append("")
    lines.append("--- NOTE ---")
    lines.append(f"Reel {c['reel']} stays unlocked until every row is cleared")
    return "\n".join(lines)


def r_events(c):
    r = c["r"]
    E = r.pick(EVLAB)
    lines = [f"{c['show']}: reel {c['reel']} conform sheet, {c['rate_line']}", ""]
    for k, cl in enumerate(c["clips"]):
        segs = [f"{E[0]} {cl['key_number_cut']}",
                f"{E[1]} {cl['tc_in']}, {E[2]} {cl['tc_out']}",
                f"{E[3]} {cl['tc_duration']}"]
        segs = r.shuffle(segs)
        lines.append(f"Event {k + 1:03d}, {cl['clip_name']}: " + ", ".join(segs) + f" ({c['notes'][k]})")
    lines.append("")
    lines.append(f"Lab report from {c['lab']} (roll {c['rollid']}):")
    for nm, key, ft in c["lab_rows"]:
        lines.append(f" * {nm}: {key} / {ft} ft")
    return "\n".join(lines)


RENDER = [r_table, r_prose, r_packet, r_events]


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for idx in range(a.per_task):
        salt = 0
        while True:
            c = build_case(a.seed, idx, salt)
            text = RENDER[(idx + a.seed) % 4](c)
            if norm(text) not in seen:
                seen.add(norm(text))
                break
            salt += 1
        facts = {"frame_rate": str(c["rate"]), "clips": c["clips"]}
        row = {"id": f"d-s{a.seed}-t730-{idx:02d}", "sample_no": 730, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
