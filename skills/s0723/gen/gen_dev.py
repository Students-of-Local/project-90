import argparse
import hashlib
import json
import sys

PARAMS = ["fidelity", "brightness", "contrast"]

TARGETS = {
    "fidelity": [40, 40, 40, 43, 35, 20],
    "brightness": [7.5, 7.5, 7.5, 0, 5],
    "contrast": [100, 100, 100, 95, 90, 110],
}
TOLS = {
    "fidelity": [0, 1, 1.5, 2, 3, 4, 5],
    "brightness": [0, 0.5, 1, 1.5, 2],
    "contrast": [0, 1, 2, 2.5, 3, 5],
}
LAB = {
    "fidelity": ["chroma (fidelity)", "chroma level", "color burst amplitude", "fidelity (chroma)"],
    "brightness": ["black level (brightness)", "black level", "setup (black level)", "brightness (black level)"],
    "contrast": ["peak white (contrast)", "peak white level", "white level", "contrast (peak white)"],
}
CTL = {
    "fidelity": ["chroma gain", "chroma control", "chroma gain pot"],
    "brightness": ["pedestal", "black level control", "setup control"],
    "contrast": ["video gain", "contrast control", "gain control"],
}
SCOPE = {"fidelity": "vectorscope", "brightness": "waveform monitor", "contrast": "waveform monitor"}

BASES = [
    lambda k, L: "Studio %s Feed %d" % (L, k),
    lambda k, L: "Remote Truck %d" % k,
    lambda k, L: "Newsroom Cam %d" % k,
    lambda k, L: "Uplink Return %d" % k,
    lambda k, L: "Master Control Bus %d" % k,
    lambda k, L: "Sports Desk %s" % L,
    lambda k, L: "Weather Wall %d" % k,
    lambda k, L: "Affiliate Feed %d" % k,
    lambda k, L: "Courtroom Pool %d" % k,
    lambda k, L: "Stage %s Program %d" % (L, k),
    lambda k, L: "Backup Chain %d" % k,
    lambda k, L: "Playout Channel %d" % k,
]
LETTERS = "ABCDEFGHJKLMNPRSTUVW"

SHIFTS = ["overnight", "morning", "afternoon", "evening", "early"]
FORMATS = ["1080i59.94", "720p59.94", "1080p29.97", "525i", "1080p50"]
PATTERNS = ["SMPTE color bars", "a split-field test pattern", "a ramp pattern", "the live program feed", "a multiburst test signal"]
OPS = ["KD", "MR", "T. Osei", "L. Brandt", "PV", "J. Nakamura", "S. Idowu", "AQ"]
REMARKS = [
    "No dropouts or sync loss were logged during the check.",
    "House reference lock was steady throughout.",
    "Trace looked stable on the graticule.",
    "Monitor wall was calibrated before the pass.",
    "Patch bay routing unchanged since the last pass.",
    "Operator signed off the log at the end of the shift.",
]


def hv(seed, n, tag, mod):
    d = hashlib.sha256(("%s-%s-%s" % (seed, n, tag)).encode()).hexdigest()
    return int(d[:12], 16) % mod


def num(x):
    if float(x) == int(x):
        return int(x)
    return round(float(x), 1)


def fmt(x):
    return str(num(x))


def cap(s):
    return s[0].upper() + s[1:]


def make_reading(seed, n, p, target, tol, cat):
    r = hv(seed, n, "off" + p, 1000)
    m = int(round(tol * 2))
    if cat == "in":
        off = 0 if m == 0 else (r % (2 * m + 1) - m) * 0.5
    elif cat == "edge_low":
        off = -tol
    elif cat == "edge_high":
        off = tol
    else:
        mag = tol + 0.5 * (1 + r % 14)
        off = -mag if cat == "low" else mag
    if target + off < 0:
        off = abs(off)
    return num(target + off)


def make_facts(seed, n, idx):
    sc = n % 10
    facts = {}
    k = 1 + (idx * 7) % 31
    L = LETTERS[(idx * 3 + seed) % len(LETTERS)]
    ch = BASES[(idx + hv(seed, n, "base", 3)) % len(BASES)](k, L)
    facts["channel"] = ch
    rnd = ["low", "high", "in", "edge_low", "edge_high", "in", "low", "high"]
    for p in PARAMS:
        t = TARGETS[p][hv(seed, n, "t" + p, len(TARGETS[p]))]
        tol = TOLS[p][hv(seed, n, "tol" + p, len(TOLS[p]))]
        if sc == 1:
            cat = ["in", "edge_low", "edge_high", "in"][hv(seed, n, "c" + p, 4)]
        elif sc == 4:
            cat = ["low", "high"][hv(seed, n, "c" + p, 2)]
        elif sc == 7:
            cat = ["edge_low", "edge_high"][hv(seed, n, "c" + p, 2)]
        elif sc == 9:
            cat = "low" if p == "fidelity" else "in"
            if hv(seed, n, "flip", 2):
                cat = "high" if p == "fidelity" else "edge_high"
        else:
            cat = rnd[hv(seed, n, "c" + p, len(rnd))]
        facts[p + "_reading"] = make_reading(seed, n, p, t, tol, cat)
        facts[p + "_target"] = num(t)
        facts[p + "_tolerance"] = num(tol)
        s = 6 + hv(seed, n, "s" + p, 89)
        if hv(seed, n, "sh" + p, 4) == 0:
            s += 0.5
        facts[p + "_setting"] = num(s)
    return facts


def context(seed, n):
    return {
        "date": "%d-%02d-%02d" % (2023 + hv(seed, n, "y", 3), 1 + hv(seed, n, "mo", 12), 1 + hv(seed, n, "d", 28)),
        "time": "%02d:%02d" % (hv(seed, n, "h", 24), hv(seed, n, "mi", 60)),
        "shift": SHIFTS[hv(seed, n, "sh", len(SHIFTS))],
        "fmt": FORMATS[hv(seed, n, "fm", len(FORMATS))],
        "pat": PATTERNS[hv(seed, n, "pt", len(PATTERNS))],
        "op": OPS[hv(seed, n, "op", len(OPS))],
        "remark": REMARKS[hv(seed, n, "rm", len(REMARKS))],
        "remark2": REMARKS[(hv(seed, n, "rm", len(REMARKS)) + 2) % len(REMARKS)],
    }


def pvars(seed, n, p, f):
    L = LAB[p][hv(seed, n, "lab" + p, 4)]
    c = CTL[p][hv(seed, n, "ctl" + p, 3)]
    return {
        "L": L, "Lc": cap(L), "c": c, "Cc": cap(c), "scope": SCOPE[p], "Sc": cap(SCOPE[p]),
        "r": fmt(f[p + "_reading"]), "t": fmt(f[p + "_target"]),
        "tol": fmt(f[p + "_tolerance"]), "s": fmt(f[p + "_setting"]),
    }


def order(seed, n, tag, items):
    return sorted(items, key=lambda x: hv(seed, n, tag + str(x), 1000))


def render_table(seed, n, f, cx):
    ch = f["channel"]
    first = hv(seed, n, "first", 2) == 0
    lines = []
    if first:
        lines.append("%s - master control QC log, %s, %s shift, op %s" % (ch, cx["date"], cx["shift"], cx["op"]))
    else:
        lines.append(["MASTER CONTROL QC LOG", "QC LOG - video console check", "Master control quality check sheet"][hv(seed, n, "ti", 3)])
        lab = ["Feed", "Channel", "Source"][hv(seed, n, "chl", 3)]
        lines.append("%s: %s    Date: %s    Shift: %s    Op: %s" % (lab, ch, cx["date"], cx["shift"], cx["op"]))
    lines.append("Signal: %s, test material: %s, logged %s" % (cx["fmt"], cx["pat"], cx["time"]))
    hs = hv(seed, n, "hs", 3)
    H = [
        {"target": "Spec", "tol": "Tol", "read": "Measured", "pos": "Panel pos", "ctl": "Control", "src": "Scope"},
        {"target": "Target IRE", "tol": "Allowed dev IRE", "read": "Reading IRE", "pos": "Control step", "ctl": "Console knob", "src": "Instrument"},
        {"target": "Nominal (IRE)", "tol": "Tolerance (IRE)", "read": "Scope reading (IRE)", "pos": "Console steps", "ctl": "Panel control", "src": "Source"},
    ][hs]
    cols = order(seed, n, "col", ["ctl", "target", "tol", "read", "pos", "src"])
    delim = [" | ", " ; ", "\t"][hv(seed, n, "dl", 3)]
    head = delim.join([["Parameter", "Item", "Check"][hs]] + [H[c] for c in cols])
    lines.append(head)
    notes = ["trace stable", "graticule checked", "no clipping seen", "averaged over a minute", "probe on line 21"]
    for p in order(seed, n, "row", PARAMS):
        v = pvars(seed, n, p, f)
        cell = {"ctl": v["c"], "target": v["t"], "tol": v["tol"], "read": v["r"], "pos": v["s"],
                "src": v["scope"] + ", " + notes[hv(seed, n, "nt" + p, len(notes))]}
        lines.append(delim.join([v["Lc"]] + [cell[c] for c in cols]))
    if hv(seed, n, "ft", 3) != 0:
        lines.append("Remarks: " + cx["remark"])
    return "\n".join(lines)


PROSE = [
    "On the {scope} the {L} reads {r} IRE against a spec of {t} IRE, tolerance {tol} IRE, and the {c} is parked at step {s}.",
    "{Lc} measured {r} IRE; the spec sheet calls for {t} IRE with plus or minus {tol} IRE allowed, and the console {c} is at {s} steps.",
    "Spec for {L} is {t} IRE (tol {tol}); we read {r} on the {scope}, and the {c} position is {s}.",
    "The {c} sits at {s} steps. {Lc} came in at {r} IRE where the target is {t} IRE, allowed deviation {tol} IRE.",
    "{Lc} came off the {scope} at {r} IRE, target {t} IRE, tolerance {tol} IRE, with the {c} on step {s}.",
]


def render_prose(seed, n, f, cx):
    ch = f["channel"]
    first = hv(seed, n, "first", 2) == 0
    if first:
        intro = [
            "%s was put through its %s QC pass on %s with %s on the feed (%s signal, operator %s).",
            "%s ran %s checks on %s using %s at %s while %s took the readings.",
        ][hv(seed, n, "in", 2)] % (ch, cx["shift"], cx["date"], cx["pat"], cx["fmt"], cx["op"])
    else:
        intro = [
            "For the %s QC pass on %s, operator %s checked %s using %s at %s." % (cx["shift"], cx["date"], cx["op"], ch, cx["pat"], cx["fmt"]),
            "QC note, %s: %s carried %s in %s while %s took the readings." % (cx["date"], ch, cx["pat"], cx["fmt"], cx["op"]),
            "Shift handover, %s at %s. Master control looked at %s with %s running in %s." % (cx["date"], cx["time"], ch, cx["pat"], cx["fmt"]),
        ][hv(seed, n, "in2", 3)]
    parts = [intro]
    for p in order(seed, n, "pr", PARAMS):
        t = PROSE[hv(seed, n, "tp" + p, len(PROSE))]
        parts.append(t.format(**pvars(seed, n, p, f)))
    if hv(seed, n, "out", 3) != 0:
        parts.append(cx["remark"])
    sep = " " if hv(seed, n, "sp", 2) else "\n\n"
    return sep.join(parts)


SPEC_T = [
    "{Lc} target: {t} IRE, tolerance: {tol} IRE",
    "{Lc} spec {t} IRE, plus or minus {tol}",
    "{Lc} - nominal {t} IRE / allowed deviation {tol} IRE",
]
READ_T = [
    "{Lc}: {r} IRE",
    "{Lc} reads {r} IRE on {scope}",
    "{Sc} {L}: {r} IRE",
]
CONS_T = [
    "{Cc}: step {s}",
    "{Cc} position {s} steps",
    "{Cc} ctrl pos = {s}",
]


def render_packet(seed, n, f, cx):
    ch = f["channel"]
    first = hv(seed, n, "first", 2) == 0
    sep = ["---", "===", "#####"][hv(seed, n, "sepr", 3)]
    spec_i = hv(seed, n, "spt", 3)
    read_i = hv(seed, n, "rdt", 3)
    cons_i = hv(seed, n, "cnt", 3)
    plist = order(seed, n, "pk", PARAMS)
    docs = {}
    sl = ["SPEC SHEET rev C", "Spec sheet"][hv(seed, n, "sn", 2)]
    docs["spec"] = [sl, "House standard for program video, issued by engineering."]
    docs["spec"] += [SPEC_T[spec_i].format(**pvars(seed, n, p, f)) for p in plist]
    docs["read"] = ["SCOPE READOUT, captured %s" % cx["time"], "Signal %s, %s" % (cx["fmt"], cx["pat"])]
    docs["read"] += [READ_T[read_i].format(**pvars(seed, n, p, f)) for p in order(seed, n, "pk2", PARAMS)]
    docs["cons"] = ["CONSOLE PANEL SNAPSHOT", "Panel lock: off. Operator %s." % cx["op"]]
    docs["cons"] += [CONS_T[cons_i].format(**pvars(seed, n, p, f)) for p in order(seed, n, "pk3", PARAMS)]
    host = ["spec", "read", "cons"][hv(seed, n, "host", 3)]
    if first:
        out = ["%s QC packet, %s, three documents follow." % (ch, cx["date"])]
    else:
        out = ["QC packet %s, %s shift" % (cx["date"], cx["shift"])]
        docs[host].insert(1, ["Feed: %s", "Channel name: %s", "Logged for %s"][hv(seed, n, "hl", 3)] % ch)
    for key in order(seed, n, "doc", ["spec", "read", "cons"]):
        out.append(sep + " " + docs[key][0] + " " + sep)
        out.extend(docs[key][1:])
    if hv(seed, n, "ft", 2):
        out.append(sep)
        out.append(cx["remark2"])
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seed, N = a.seed, a.per_task
    seen = set()
    for n in range(N):
        idx = seed * N + n
        f = make_facts(seed, n, idx)
        cx = context(seed, n)
        layout = idx % 3
        if layout == 0:
            text = render_table(seed, n, f, cx)
        elif layout == 1:
            text = render_prose(seed, n, f, cx)
        else:
            text = render_packet(seed, n, f, cx)
        key = " ".join(text.lower().split())
        if key in seen:
            text = text + "\nLog ref %d" % (idx + 1)
        seen.add(key)
        row = {"id": "d-s%d-t723-%02d" % (seed, n), "sample_no": 723, "input": text, "facts": f}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
