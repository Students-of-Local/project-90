import argparse
import hashlib
import json

STDS = ["ntsc_525", "pal_625", "hd_1080"]
CUES = {
    "ntsc_525": ["525-line NTSC", "NTSC 525", "NTSC"],
    "pal_625": ["625-line PAL", "PAL 625", "PAL"],
    "hd_1080": ["1080i HD-SDI", "1080 HD-SDI", "HD-SDI"],
}
PLACES = ["Harbor", "Quillon", "Northgate", "Eastmere", "Brackwater", "Lantern Hill", "Corvane",
          "Silverfen", "Tamsin Bay", "Redcliff", "Oakhurst", "Marrow Point", "Westvale", "Dunmore",
          "Pinecrest", "Aldergate", "Kestrel Ridge", "Fairhollow", "Stonebridge", "Velmora"]
KINDS = ["Sports Remote", "Depot Cam 3", "Evening News", "Studio B", "Weather Link", "Traffic Cam 12",
         "Morning Show", "Uplink 2", "Court Feed", "Stadium Cam 7", "Master Control"]
OPS = ["R. Okafor", "M. Lindqvist", "T. Baranova", "J. Whitcombe", "S. Adeyemi", "P. Novak", "L. Haddad", "K. Ostrow"]
SRCS = ["color bars", "program", "slate", "test pattern", "live shot"]
REMARKS = ["Operator wants the picture corrected before the next segment.",
           "Feed goes to air at the top of the hour.",
           "Producer reported the picture looked muddy on the confidence monitor.",
           "Monitor wall in the control room was calibrated last week.",
           "Please note any change on the shift log after adjusting.",
           "Downstream encoder was not touched during this check."]
TOLS = [0.5, 1.0, 1.5, 2.0]
CTOLS = [2, 3, 4, 5]
BSS = [0.5, 1.0, 0.25]
CSS = [1.0, 2.0, 0.5]
CHSS = [1, 2, 3]


def hv(seed, n, tag, mod):
    d = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()
    return int.from_bytes(d[:8], "big") % mod


def nf(x):
    return repr(x) if isinstance(x, float) else str(x)


def fmt_t(sec):
    return f"{(sec // 3600) % 24:02d}:{(sec // 60) % 60:02d}:{sec % 60:02d}"


def dev_ire(state, step, tol, r, tag):
    sgn = 1 if r(tag + "s", 2) == 0 else -1
    if state == "in":
        K = int(tol * 10 * 0.9)
        return round((r(tag + "m", 2 * K + 1) - K) / 10.0, 2)
    if state == "edge":
        return round(sgn * tol, 2)
    sg = 1 if state == "high" else -1
    m = int(tol / step) + 1 + r(tag + "k", 5)
    d = sg * m * step
    if r(tag + "o", 3) == 0:
        d += sg * 0.1
    return round(d, 2)


def dev_chroma(state, step, tol, r, tag):
    sgn = 1 if r(tag + "s", 2) == 0 else -1
    if state == "in":
        K = int(tol * 0.9)
        return r(tag + "m", 2 * K + 1) - K
    if state == "edge":
        return sgn * tol
    sg = 1 if state == "high" else -1
    m = int(tol / step) + 1 + r(tag + "k", 4)
    return sg * m * step


def pick_states(i, r):
    j = i % 10
    if j == 0:
        return ["in"] * 3
    if j == 1:
        return ["edge"] * 3
    if j == 2:
        return ["low"] * 3
    if j == 3:
        return ["high"] * 3
    if j == 6:
        return [["in", "edge"][r("q%d" % k, 2)] for k in range(3)]
    pool = ["in", "edge", "high", "low", "high", "low"]
    s = [pool[r("st%d" % k, 6)] for k in range(3)]
    if all(x in ("in", "edge") for x in s):
        s[r("fx", 3)] = "high" if r("fy", 2) else "low"
    return s


def make_facts(seed, i, nidx):
    n = seed * 1000 + i

    def r(tag, mod):
        return hv(seed, n, tag, mod)

    std = STDS[(i + seed) % 3]
    target = 7.5 if std == "ntsc_525" else 0.0
    place = PLACES[(nidx * 3) % 20]
    kind = KINDS[(nidx * 5) % 11]
    channel = f"{place} {kind}"
    if r("up", 5) == 0:
        channel = channel.upper()
    tol = TOLS[r("tol", 4)]
    ctol = CTOLS[r("ctol", 4)]
    bs = BSS[r("bs", 3)]
    cs = CSS[r("cs", 3)]
    chs = CHSS[r("chs", 3)]
    st = pick_states(i, r)
    db = dev_ire(st[0], bs, tol, r, "db")
    dw = dev_ire(st[1], cs, tol, r, "dw")
    dc = dev_chroma(st[2], chs, ctol, r, "dc")
    lat = (round(target + db, 2), round(100.0 + dw, 2), 100 + dc)
    nr = 2 + r("nr", 4)
    base = (6 + r("hr", 17)) * 3600 + r("mn", 60) * 60 + r("sc", 60)
    times = [base]
    for k in range(nr - 1):
        times.append(times[-1] + 60 + r("dt%d" % k, 840))
    rows = []
    for k in range(nr - 1):
        b = round(lat[0] + (r("eb%d" % k, 41) - 20) / 10.0, 2)
        w = round(lat[1] + (r("ew%d" % k, 41) - 20) / 10.0, 2)
        c = lat[2] + r("ec%d" % k, 13) - 6
        rows.append({"time": fmt_t(times[k]), "black_ire": b, "white_ire": w, "chroma_pct": c})
    rows.append({"time": fmt_t(times[-1]), "black_ire": lat[0], "white_ire": lat[1], "chroma_pct": lat[2]})
    mode = r("ord", 3)
    if mode == 1:
        rows = rows[::-1]
    elif mode == 2:
        sh = 1 + r("rot", nr - 1)
        rows = rows[sh:] + rows[:sh]
    facts = {
        "channel": channel,
        "standard": std,
        "tolerance_ire": tol,
        "chroma_tolerance_pct": ctol,
        "brightness_step_ire": bs,
        "contrast_step_ire": cs,
        "chroma_step_pct": chs,
        "brightness_setting": r("sb", 31) - 10,
        "contrast_setting": r("sc2", 66) - 5,
        "chroma_setting": r("sch", 15) - 6,
        "readings": rows,
    }
    return facts, r


def ctx_extra(r):
    return {
        "op": OPS[r("op", len(OPS))],
        "bay": 1 + r("bay", 12),
        "date": f"2024-{1 + r('mo', 12):02d}-{1 + r('dy', 28):02d}",
    }


def lay_table(f, r, P, cue, x):
    ch = f["channel"]
    out = []
    if r("h", 2) == 0:
        out.append(f"{ch} - TRANSMISSION QC SHEET")
    else:
        out.append("TRANSMISSION QC SHEET")
        out.append(f"Feed: {ch}")
    lab = ["Video standard", "Format", "Line standard"][r("sl", 3)]
    out.append(f"{lab}: {cue} | Operator: {x['op']} | Bay {x['bay']} | Date {x['date']}")
    tv = r("tv", 3)
    tol, ctol = nf(f["tolerance_ire"]), f["chroma_tolerance_pct"]
    if tv == 0:
        tl = f"Tolerance: plus or minus {tol} IRE on black and white, plus or minus {P(ctol)} on chroma"
    elif tv == 1:
        tl = f"Black/white tol {tol} IRE; chroma tol {ctol}%"
    else:
        tl = f"Spec window: {tol} IRE either way for black and white peak; chroma may be off by at most {P(ctol)}"
    bs, cs, chs = nf(f["brightness_step_ire"]), nf(f["contrast_step_ire"]), f["chroma_step_pct"]
    sv = r("sv", 3)
    if sv == 0:
        sl = f"Console step per click: BRIGHTNESS {bs} IRE, CONTRAST {cs} IRE, CHROMA {P(chs)}"
    elif sv == 1:
        sl = f"Step size (one click): BRT {bs} IRE / CON {cs} IRE / CHR {chs}%"
    else:
        sl = (f"One click of the brightness control moves black {bs} IRE; one click of contrast moves "
              f"white peak {cs} IRE; one click of chroma moves amplitude {P(chs)}.")
    b, c, h = f["brightness_setting"], f["contrast_setting"], f["chroma_setting"]
    pv = r("pv", 3)
    if pv == 0:
        pl = f"Panel as found: BRIGHTNESS {b}, CONTRAST {c}, CHROMA {h}"
    elif pv == 1:
        pl = f"Console panel now -> BRT {b} | CON {c} | CHR {h} (BRT = brightness, CON = contrast, CHR = chroma)"
    else:
        pl = f"Current clicks on the panel: brightness {b}, contrast {c}, chroma {h}"
    names = [["Time", "Black IRE", "White IRE", "Chroma %"],
             ["Timecode", "Setup (IRE)", "Peak white (IRE)", "Chroma amp"]][r("cn", 2)]
    orders = [[0, 1, 2, 3], [0, 3, 2, 1], [0, 2, 1, 3]]
    order = orders[r("co", 3)]
    hdr = [names[k] for k in order] + ["Source"]
    tb = [" | ".join(hdr)]
    for k, row in enumerate(f["readings"]):
        cells = [row["time"], nf(row["black_ire"]), nf(row["white_ire"]), f"{row['chroma_pct']}%"]
        cells = [cells[j] for j in order] + [SRCS[r("src%d" % k, len(SRCS))]]
        tb.append(" | ".join(cells))
    table = "\n".join(tb)
    seq = r("seq", 3)
    if seq == 0:
        body = [tl, sl, table, pl]
    elif seq == 1:
        body = [table, tl, sl, pl]
    else:
        body = [pl, tl, sl, table]
    out.extend(body)
    out.append("Remarks: " + REMARKS[r("rm", len(REMARKS))])
    return "\n".join(out)


def lay_prose(f, r, P, cue, x):
    ch = f["channel"]
    s = []
    if r("ps", 2) == 0:
        s.append(f"{ch} was put through a transmission check by {x['op']} in bay {x['bay']} on {x['date']}; the path is {cue}.")
    else:
        s.append(f"On {x['date']}, {x['op']} checked the transmission of {ch} in bay {x['bay']}. The sheet header calls the format {cue}.")
    tol, ctol = nf(f["tolerance_ire"]), f["chroma_tolerance_pct"]
    tv = r("tv", 3)
    if tv == 0:
        tl = f"The sheet allows an error of {tol} IRE on the black level and on the white level, and {P(ctol)} on chroma amplitude."
    elif tv == 1:
        tl = f"Black and white must stay within {tol} IRE of target; chroma tolerance is {P(ctol)}."
    else:
        tl = f"Spec is plus or minus {tol} IRE for black and white peak and plus or minus {P(ctol)} for chroma."
    bs, cs, chs = nf(f["brightness_step_ire"]), nf(f["contrast_step_ire"]), f["chroma_step_pct"]
    sv = r("sv", 2)
    if sv == 0:
        sl = (f"On this console one click of brightness moves black {bs} IRE, one click of contrast moves the white peak "
              f"{cs} IRE, and one click of chroma moves amplitude {P(chs)}.")
    else:
        sl = (f"Step sizes per click are {bs} IRE for the brightness control, {cs} IRE for the contrast control "
              f"and {P(chs)} for the chroma control.")
    b, c, h = f["brightness_setting"], f["contrast_setting"], f["chroma_setting"]
    pv = r("pv", 2)
    if pv == 0:
        pl = f"The video console panel currently reads brightness {b}, contrast {c}, chroma {h}."
    else:
        pl = f"Before touching anything the operator noted the controls at {b} clicks on brightness, {c} on contrast and {h} on chroma."
    bl = ["black level", "black", "setup"][r("bl", 3)]
    wl = ["white peak", "peak white", "white level"][r("wl", 3)]
    cl = ["chroma", "chroma amplitude"][r("cl", 2)]
    parts = []
    for row in f["readings"]:
        parts.append(f"at {row['time']} {bl} {nf(row['black_ire'])} IRE, {wl} {nf(row['white_ire'])} IRE, {cl} {P(row['chroma_pct'])}")
    rl = f"The waveform monitor log has {len(parts)} lines, in the order printed: " + "; ".join(parts) + "."
    seq = r("seq", 3)
    if seq == 0:
        body = [tl, sl, pl, rl]
    elif seq == 1:
        body = [rl, tl, sl, pl]
    else:
        body = [pl, sl, rl, tl]
    s.extend(body)
    s.append(REMARKS[r("rm", len(REMARKS))])
    return " ".join(s)


def lay_packet(f, r, P, cue, x):
    ch = f["channel"]
    tol, ctol = nf(f["tolerance_ire"]), f["chroma_tolerance_pct"]
    flab = ["Feed name", "Channel", "Program feed"][r("fl", 3)]
    d1 = (f"SHEET HEADER\n{flab}: {ch}\nStandard: {cue}\nChecked by {x['op']}, bay {x['bay']}, {x['date']}\n"
          f"Tolerances: black and white {tol} IRE, chroma {P(ctol)}")
    bs, cs, chs = nf(f["brightness_step_ire"]), nf(f["contrast_step_ire"]), f["chroma_step_pct"]
    b, c, h = f["brightness_setting"], f["contrast_setting"], f["chroma_setting"]
    if r("cv", 2) == 0:
        d2 = ("CONSOLE CARD\n"
              f"BRIGHTNESS - panel {b}, {bs} IRE of black per click\n"
              f"CONTRAST - panel {c}, {cs} IRE of white peak per click\n"
              f"CHROMA - panel {h}, {P(chs)} of amplitude per click")
    else:
        d2 = ("CONSOLE NOTES\n"
              f"The brightness control sits at {b} clicks and moves black {bs} IRE per click. "
              f"The contrast control sits at {c} clicks and moves white peak {cs} IRE per click. "
              f"The chroma control sits at {h} clicks and moves amplitude {P(chs)} per click.")
    lines = ["WFM LOG (scope export)"]
    lv = r("lv", 2)
    for k, row in enumerate(f["readings"]):
        src = SRCS[r("src%d" % k, len(SRCS))]
        if lv == 0:
            lines.append(f"{row['time']}  black {nf(row['black_ire'])}  white {nf(row['white_ire'])}  chroma {row['chroma_pct']}%  src {src}")
        else:
            lines.append(f"{row['time']} chroma {P(row['chroma_pct'])}, white {nf(row['white_ire'])} IRE, black {nf(row['black_ire'])} IRE ({src})")
    d3 = "\n".join(lines)
    d4 = "SHIFT HANDOVER\n" + REMARKS[r("rm", len(REMARKS))] + " " + REMARKS[(r("rm", len(REMARKS)) + 2) % len(REMARKS)]
    perms = [[0, 1, 2, 3], [2, 0, 1, 3], [3, 0, 2, 1], [1, 2, 0, 3], [0, 2, 1, 3]]
    docs = [d1, d2, d3, d4]
    p = perms[r("pm", len(perms))]
    return "\n\n---\n\n".join(docs[k] for k in p)


def build(seed, i, per):
    facts, r = make_facts(seed, i, seed * per + i)
    x = ctx_extra(r)
    cue = CUES[facts["standard"]][r("cue", 3)]
    style = r("pst", 2)

    def P(v):
        return f"{nf(v)}%" if style == 0 else f"{nf(v)} percent"

    layout = (i + seed) % 3
    if layout == 0:
        text = lay_table(facts, r, P, cue, x)
    elif layout == 1:
        text = lay_prose(facts, r, P, cue, x)
    else:
        text = lay_packet(facts, r, P, cue, x)
    return {"id": f"d-s{seed}-t723-{i:02d}", "sample_no": 723, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        row = build(a.seed, i, a.per_task)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            row["input"] += "\nSheet ref " + str(i)
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
