import argparse
import hashlib
import json
import string
import sys

LET = string.ascii_uppercase
FORMATS = ["35mm", "16mm"]
RATES = ["24", "25", "30"]
FPF = {"35mm": 16, "16mm": 40}
FMT_CUES = {
    "35mm": ["35mm", "35 mm 4-perf", "4-perf"],
    "16mm": ["16mm", "16 mm"],
}
RATE_CUES = {
    "24": ["24 fps", "24 fps non-drop"],
    "25": ["25 fps", "25 fps PAL"],
    "30": ["30 fps", "30 fps non-drop"],
}
ERR = ["count", "prefix", "badframe_mat", "badframe_log", "inv_out", "inv_in",
       "obi", "oeq", "dur", "count_dur", "prefix_inv"]

PLACES = ["Harbor Rd", "Dock", "Alley", "Roof", "Gate", "Pier", "Porch", "Mill", "Quarry",
          "Orchard", "Tunnel", "Bridge", "Depot", "Chapel", "Market", "Lighthouse", "Canal",
          "Station", "Meadow", "Ferry", "Kitchen", "Stairwell", "Rail Yard", "Cannery"]
SHOTS = ["Wide", "Pan", "Tilt", "Close", "Cu", "Two-shot", "Push", "Dolly", "Insert",
         "Master", "Walk", "Reverse"]
REEL_PRE = ["Reel", "Roll", "Lab Roll", "Quillon Lab Roll", "Transfer Tape", "Harlow Roll",
            "Cassette", "Camera Roll"]
REEL_CODE = ["R07", "12", "4B", "A3", "09", "C21", "7", "B14", "R22", "3A"]
LABS = ["Northgate Film Lab", "Brightwell Post", "Kestrel Telecine", "Lowmoor Labs",
        "Ardent Transfer House", "Pell Street Post"]
OPS = ["M. Okafor", "J. Lindqvist", "R. Tanaka", "S. Petrov", "A. Moreau", "D. Banerjee"]
REMARKS = ["splice at head", "soft focus at tail", "pulled from vault", "hand read",
           "reader re-zeroed", "scan clean", "reprint requested", "no remarks",
           "flatbed check", "dirty gate on head"]
CONDS = ["scan clean", "hand read", "re-zeroed", "soft print", "vault copy"]
LABELS = [
    {"key_log": "Log key", "key_mat": "Neg key", "tc_in": "TC in", "tc_out": "TC out",
     "frames": "Log frames"},
    {"key_log": "Cut list key", "key_mat": "Key read on negative", "tc_in": "Tape in",
     "tc_out": "Tape out", "frames": "Dur (frames)"},
    {"key_log": "EDL key", "key_mat": "Edge code (neg)", "tc_in": "Burn-in in",
     "tc_out": "Burn-in out", "frames": "Frames"},
    {"key_log": "Key per log", "key_mat": "Key on material", "tc_in": "Source in",
     "tc_out": "Source out", "frames": "Logged length"},
]
REQUESTS = [
    "Please verify the key numbers and timecodes against the log for each clip and tell me which clips need fixing and whether the reel can be released.",
    "Check every key number and in/out timecode against the logged frame counts; list the clips that pass, the ones to fix, and give a release or hold call for the reel.",
    "Need a verdict per clip on the key numbers and time codes, and a release or hold for the reel.",
    "Can you go through the key numbers and timecodes on these materials and flag whatever is wrong before we sign off?",
]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def u(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).digest()
        self.k += 1
        return int.from_bytes(d[:8], "big") % m

    def pick(self, seq):
        return seq[self.u(len(seq))]

    def chance(self, pct):
        return self.u(100) < pct

    def shuffle(self, seq):
        a = list(seq)
        for j in range(len(a) - 1, 0, -1):
            k = self.u(j + 1)
            a[j], a[k] = a[k], a[j]
        return a


def tc_to_frames(p, rate):
    h, m, s, f = p
    return ((h * 60 + m) * 60 + s) * rate + f


def frames_to_parts(t, rate):
    f = t % rate
    t //= rate
    s = t % 60
    t //= 60
    m = t % 60
    h = t // 60
    return (h, m, s, f)


def tcs(p):
    return "%02d:%02d:%02d:%02d" % p


def key_str(pre, pos, fpf):
    feet, fr = divmod(pos, fpf)
    return f"{pre} {feet:04d}+{fr:02d}"


def rand_prefix(r):
    return f"{r.pick(LET)}{r.pick(LET)} {r.u(100):02d}"


def mutate_prefix(pre, r):
    mode = r.u(3)
    l1, l2, num = pre[0], pre[1], int(pre[3:5])
    if mode == 0:
        return r.pick([c for c in LET if c != l1]) + l2 + pre[2:]
    if mode == 1:
        return l1 + r.pick([c for c in LET if c != l2]) + pre[2:]
    n2 = num + r.pick([1, -1, 2, -3, 10])
    if n2 < 0 or n2 > 99 or n2 == num:
        n2 = (num + 1) % 100
    return f"{pre[:3]}{n2:02d}"


def invalid_out(parts, rate, r):
    h, m, s, f = parts
    which = r.u(4)
    if which == 0:
        h = 24 + r.u(6)
    elif which == 1:
        m = 60 + r.u(40)
    elif which == 2:
        s = 60 + r.u(40)
    else:
        f = min(99, rate + r.pick([0, 0, 1, 2, 5, 10]))
    return (h, m, s, f)


def make_item(r, scen, st, fpf, rate, name, long_clip, bnd):
    if long_clip:
        dur = 1000 + r.u(1300)
    else:
        dur = 6 + r.u(rate * 12)
    gap = r.u(rate * 20)
    in_t = st["tpos"] + gap
    out_t = in_t + dur
    if bnd and scen == "ok":
        out_t = out_t - out_t % rate + rate - 1
        dur = out_t - in_t
    st["tpos"] = out_t
    if r.chance(12):
        st["pre"] = rand_prefix(r)
    pre = st["pre"]
    kp = st["pos"]
    if bnd and scen == "ok":
        kp = kp - kp % fpf + fpf - 1
    st["pos"] = kp + dur + r.u(150)
    log = key_str(pre, kp, fpf)
    mat = log
    logged = dur
    in_p = frames_to_parts(in_t, rate)
    out_p = frames_to_parts(out_t, rate)

    if scen in ("count", "count_dur"):
        d = r.pick([1, 2, 3, 5, 7, 12, -1, -2, -4, -9, -15, fpf, -fpf, fpf + 3, 25, -30])
        mat = key_str(pre, kp + d, fpf)
    if scen in ("prefix", "prefix_inv"):
        newp = mutate_prefix(pre, r)
        if r.chance(50):
            mat = key_str(newp, kp, fpf)
        else:
            log = key_str(newp, kp, fpf)
    if scen in ("badframe_mat", "badframe_log"):
        feet = kp // fpf
        if fpf == 16:
            bad = fpf + r.pick([0, 0, 1, 3, 10, 15])
        else:
            bad = fpf + r.pick([0, 0, 1, 5, 19])
        bs = f"{pre} {feet:04d}+{bad:02d}"
        if scen == "badframe_mat":
            mat = bs
            if r.chance(25):
                log = bs
        else:
            log = bs
            if r.chance(25):
                mat = bs
    if scen in ("dur", "count_dur"):
        delta = r.pick([1, -1, 2, -2, 3, 5, -6, 12, 24, -24, 48])
        if dur + delta < 1:
            delta = abs(delta)
        logged = dur + delta
    if scen in ("inv_out", "prefix_inv"):
        out_p = invalid_out(out_p, rate, r)
    if scen == "inv_in":
        new_in = (in_p[0], in_p[1], in_p[2], min(99, rate + r.pick([0, 0, 1, 2, 5, 10])))
        if new_in < out_p:
            in_p = new_in
        else:
            out_p = invalid_out(out_p, rate, r)
    if scen == "obi":
        k = r.pick([1, 3, 12, rate, rate * 2, 90])
        if in_t - k < 0:
            k = in_t
        out_p = frames_to_parts(in_t - k, rate)
    if scen == "oeq":
        out_p = frames_to_parts(in_t, rate)
    return {
        "clip": name,
        "key_log": log,
        "key_mat": mat,
        "tc_in": tcs(in_p),
        "tc_out": tcs(out_p),
        "logged_frames": logged,
    }


def clip_name(r, used):
    while True:
        nm = f"{r.pick(PLACES)} {r.pick(SHOTS)} {1 + r.u(40)}{r.pick(['', '', '', 'A', 'B'])}"
        if nm not in used:
            used.add(nm)
            return nm


def render_table(r, ctx, items, metas, L, fn):
    reel = ctx["reel"]
    hv = r.u(3)
    lines = []
    if hv == 0:
        lines.append(f"{reel} - CONFORM CHECK SHEET")
        lines.append(f"Lab: {ctx['lab']}   Checked by: {ctx['op']}   Date: {ctx['date']}")
    elif hv == 1:
        lines.append(f"CONFORM CHECK SHEET - {ctx['lab']}")
        lines.append(f"Reel / roll: {reel}   Date: {ctx['date']}   Checked by: {ctx['op']}")
    else:
        lines.append(f"Check sheet prepared by {ctx['op']} at {ctx['lab']} on {ctx['date']} for {reel}.")
    mv = r.u(2)
    if mv == 0:
        lines.append(f"Material: {ctx['fmt_cue']} camera negative, telecine transfer at {ctx['rate_cue']}.")
    else:
        lines.append(f"Negative: {ctx['fmt_cue']}   Transfer tape: {ctx['rate_cue']}")
    lines.append("")
    cols = {
        "scene": ("Sc/Tk", lambda k, m: f"{m['sc']}/{m['tk']}"),
        "cam": ("Cam roll", lambda k, m: m["cam"]),
        "clip": ("Clip", lambda k, m: k["clip"]),
        "log": (L["key_log"], lambda k, m: k["key_log"]),
        "neg": (L["key_mat"], lambda k, m: k["key_mat"]),
        "in": (L["tc_in"], lambda k, m: k["tc_in"]),
        "out": (L["tc_out"], lambda k, m: k["tc_out"]),
        "fr": (L["frames"], lambda k, m: fn(k["logged_frames"])),
        "rem": ("Remarks", lambda k, m: m["rem"]),
    }
    orders = [
        ["scene", "clip", "log", "neg", "in", "out", "fr", "rem"],
        ["clip", "fr", "log", "neg", "in", "out", "rem"],
        ["cam", "clip", "in", "out", "fr", "log", "neg", "rem"],
        ["clip", "scene", "log", "neg", "fr", "in", "out"],
    ]
    order = r.pick(orders)
    lines.append(" | ".join(cols[c][0] for c in order))
    if r.chance(50):
        lines.append("-" * 40)
    for k, m in zip(items, metas):
        lines.append(" | ".join(cols[c][1](k, m) for c in order))
    lines.append("")
    lines.append(r.pick(REQUESTS))
    return "\n".join(lines)


def render_prose(r, ctx, items, metas, L, fn):
    reel = ctx["reel"]
    iv = r.u(3)
    if iv == 0:
        intro = (f"{reel} came back from {ctx['lab']} this morning, and I read the edge code off the "
                 f"{ctx['fmt_cue']} negative at the bench. The transfer tape runs at {ctx['rate_cue']}.")
    elif iv == 1:
        intro = (f"Notes from {ctx['op']} on the conform check, {ctx['date']}. Material is {ctx['fmt_cue']} "
                 f"negative, transferred at {ctx['rate_cue']}, and the roll is labelled {reel}.")
    else:
        intro = f"Conform notes for {reel}: {ctx['fmt_cue']} negative, tape at {ctx['rate_cue']}."
    sents = []
    for k, m in zip(items, metas):
        t = r.u(4)
        c, kl, km = k["clip"], k["key_log"], k["key_mat"]
        ti, to, fr = k["tc_in"], k["tc_out"], fn(k["logged_frames"])
        if t == 0:
            s = (f"{c}: the cut list gives {kl} and the negative reads {km}; the tape shows "
                 f"{ti} to {to}, and the log lists {fr} frames.")
        elif t == 1:
            s = (f"For {c} (scene {m['sc']}), I read {km} off the negative against {kl} in the log. "
                 f"Burn-in runs from {ti} to {to}; the duration column says {fr}.")
        elif t == 2:
            s = (f"On {c} the edge code on the negative came up {km} (log: {kl}), "
                 f"timecode in {ti}, out {to}, logged at {fr} frames.")
        else:
            s = (f"{c} - {m['rem']}. Log key {kl}, negative {km}, tape in {ti} and out {to}, "
                 f"{fr} frames in the log.")
        sents.append(s)
    sep = " " if r.chance(50) else "\n"
    return intro + "\n\n" + sep.join(sents) + "\n\n" + r.pick(REQUESTS)


def render_packet(r, ctx, items, metas, L, fn):
    reel = ctx["reel"]
    lines = []
    sv = r.u(2)
    if sv == 0:
        lines.append(f"{reel} conform check packet")
        lines.append(f"From: {ctx['op']} ({ctx['lab']}), {ctx['date']}")
    else:
        lines.append(f"From: {ctx['op']} ({ctx['lab']}), {ctx['date']}")
        lines.append(f"Subject: conform check - {reel}")
    lines.append(f"Material is {ctx['fmt_cue']} negative; the transfer tape is {ctx['rate_cue']}. "
                 "Three attachments below, please check them against each other.")
    docs = []
    d1 = ["cut list / log"]
    for n, (k, m) in enumerate(zip(items, metas), 1):
        d1.append(f"{n}. {k['clip']} | sc {m['sc']} | {L['key_log']}: {k['key_log']} | "
                  f"{L['frames']}: {fn(k['logged_frames'])}")
    docs.append(d1)
    d2 = ["negative edge code read"]
    pairs = list(zip(items, metas))
    if r.chance(35):
        pairs = r.shuffle(pairs)
    for k, m in pairs:
        d2.append(f"{k['clip']}: {L['key_mat']} {k['key_mat']} ({m['cond']})")
    docs.append(d2)
    d3 = ["tape burn-in log"]
    for k, m in zip(items, metas):
        d3.append(f"{k['clip']}: {L['tc_in']} {k['tc_in']}, {L['tc_out']} {k['tc_out']} ({m['rem']})")
    docs.append(d3)
    if r.chance(30):
        docs = r.shuffle(docs)
    for n, d in enumerate(docs, 1):
        lines.append("")
        lines.append(f"--- Attachment {n}: {d[0]} ---")
        lines.extend(d[1:])
    lines.append("")
    lines.append(r.pick(REQUESTS))
    return "\n".join(lines)


def build_row(seed, i):
    r = R(seed, i)
    s = i + seed
    fmt = FORMATS[(i // 2 + seed) % 2]
    rate = RATES[(i + i // 3 + seed) % 3]
    rt = int(rate)
    fpf = FPF[fmt]
    clean = (s % 5 == 3)
    n = 3 + r.u(6)
    scens = ["ok"] * n
    if not clean:
        f1 = ERR[(i * 3 + seed * 5) % len(ERR)]
        f2 = ERR[(i * 3 + seed * 5 + 4) % len(ERR)]
        idx = r.shuffle(list(range(n)))
        scens[idx[0]] = f1
        scens[idx[1]] = f2
        for k in idx[2:]:
            if r.u(100) < 35:
                scens[k] = r.pick(ERR)
    long_idx = r.u(n) if s % 4 == 0 else -1
    commas = ((s // 4) % 2 == 0)

    def fn(v):
        return f"{v:,}" if (commas and v >= 1000) else str(v)

    h = r.pick([0, 1, 1, 2, 3, 4, 9, 10, 11, 23])
    m = r.u(20) if h == 23 else r.u(60)
    tpos = tc_to_frames((h, m, r.u(60), r.u(rt)), rt)
    feet0 = 150 + r.u(7000)
    st = {"tpos": tpos, "pos": feet0 * fpf + r.u(fpf), "pre": rand_prefix(r)}
    used = set()
    items = []
    metas = []
    for k in range(n):
        nm = clip_name(r, used)
        bnd = r.u(100) < (35 if clean else 20)
        it = make_item(r, scens[k], st, fpf, rt, nm, k == long_idx, bnd)
        items.append(it)
        metas.append({
            "sc": f"{1 + r.u(60)}{r.pick(['', '', 'A', 'B'])}",
            "tk": 1 + r.u(7),
            "cam": f"{r.pick('ABCD')}{1 + r.u(30):03d}",
            "rem": r.pick(REMARKS),
            "cond": r.pick(CONDS),
        })
    reel = f"{r.pick(REEL_PRE)} {r.pick(REEL_CODE)}"
    ctx = {
        "reel": reel,
        "fmt_cue": r.pick(FMT_CUES[fmt]),
        "rate_cue": r.pick(RATE_CUES[rate]),
        "lab": r.pick(LABS),
        "op": r.pick(OPS),
        "date": f"2024-{1 + r.u(12):02d}-{1 + r.u(28):02d}",
    }
    L = LABELS[r.u(4)]
    layout = s % 3
    if layout == 0:
        text = render_table(r, ctx, items, metas, L, fn)
    elif layout == 1:
        text = render_prose(r, ctx, items, metas, L, fn)
    else:
        text = render_packet(r, ctx, items, metas, L, fn)
    facts = {
        "reel": reel,
        "film_format": fmt,
        "frame_rate": rate,
        "items": items,
    }
    return {"id": f"d-s{seed}-t730-{i:02d}", "sample_no": 730, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        sys.stdout.write(json.dumps(build_row(a.seed, i)) + "\n")


if __name__ == "__main__":
    main()
