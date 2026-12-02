import argparse
import hashlib
import json
import math

FIRST = ["Marcus", "Priya", "Elena", "Tomas", "Naomi", "Dmitri", "Aisha", "Kenji", "Lucia", "Owen", "Fatima", "Gareth", "Ingrid", "Rafael", "Sunita", "Callum"]
LAST = ["Teller", "Okafor", "Brandt", "Villanueva", "Hsu", "Kowalski", "Abara", "Lindqvist", "Moreau", "Castellano", "Whitlock", "Draper", "Nakamura", "Ferreira", "Osei", "Rinaldi"]
VENUES = ["Harborview Theater", "Eastgate Convention Hall", "Riverside Studios", "Northfield Arena", "Cedar Hill Broadcast Center", "Lakeside Church Media Room", "Summit Conference Center"]
LOCS = ["Harbor", "Main Stage", "Lobby", "Studio B", "Rehearsal Hall", "Atrium", "Press Room", "North Gallery", "Control Room", "Balcony", "Green Room", "Annex"]
DEVS = ["Mixer Console", "Projector", "LED Wall", "Wireless Mic Receiver", "Rack Power Strip", "Camera Dolly", "Amplifier", "Video Switcher", "Confidence Monitor", "Speaker Array", "Lighting Dimmer", "Media Server", "Teleprompter", "Cable Snake", "Signal Processor"]
PREFIX = ["AV", "V", "A", "PRJ", "MX", "STG"]
PARTS = ["input jacks", "mounting bracket", "power connector", "front panel", "cable strain relief", "fan housing", "power board", "output stage"]
MONTHS = ["January", "February", "March", "April", "May", "June", "September", "October", "November"]
THRS = [250, 300, 400, 500, 750, 1000, 1200, 1500, 2000, 2500, 5000, 1000.5, 899.99, 1250.75]
CUES = {
    "none": ["no fault found", "passed check"],
    "minor": ["worn", "loose", "scuffed"],
    "comp": ["failed", "not working", "dead"],
    "haz": ["exposed wiring", "burning smell", "overheating", "sparking"],
}
FAULT = {"none": "no_fault", "minor": "minor_wear", "comp": "component_failure", "haz": "safety_hazard"}
ALLCATS = ["none", "minor_low", "minor_high", "comp_low", "comp_eq", "comp_high", "haz_low", "haz_high"]
SCEN = [
    ["none", "minor_low", "comp_high", "haz_low"],
    ["none", "minor_low", "comp_low", "none", "minor_low"],
    ["comp_eq", "comp_low", "haz_high", "minor_low"],
    ["haz_low", "none", "haz_low"],
    ["comp_high", "minor_high", "comp_eq", "none", "minor_low", "comp_low"],
    ["comp_eq", "none"],
    ["none", "none", "none"],
    ["haz_high", "comp_high", "minor_high", "comp_eq", "haz_low", "none", "minor_low"],
    ["comp_low", "minor_low", "haz_low", "comp_eq", "none"],
    None,
]


def h(seed, n, key):
    return int(hashlib.sha256(f"{seed}-{n}-{key}".encode()).hexdigest()[:15], 16)


def norm(v):
    v = round(v, 2)
    if abs(v - round(v)) < 1e-9:
        return int(round(v))
    return v


def fmt_num(v, comma):
    if isinstance(v, int):
        return f"{v:,}" if comma else str(v)
    ip, fp = repr(v).split(".")
    if comma:
        ip = f"{int(ip):,}"
    return ip + "." + fp


def build(seed, n, salt):
    k = f"{n}.{salt}"

    def H(key, mod):
        return h(seed, k, key) % mod

    thr = norm(THRS[H("thr", len(THRS))])
    comma = H("comma", 2) == 1
    mstyle = [0, 0, 1, 2][H("mstyle", 4)]

    def money(v):
        s = fmt_num(v, comma)
        if mstyle == 0:
            return "$" + s
        if mstyle == 1:
            return "USD " + s
        return s + " dollars"

    sc = SCEN[(n + seed) % 10]
    if sc is None:
        cnt = 4 + H("cnt", 5)
        sc = [ALLCATS[H(f"cat{i}", len(ALLCATS))] for i in range(cnt)]
    order = sorted(range(len(sc)), key=lambda i: h(seed, k, f"shuf{i}"))
    sc = [sc[i] for i in order]

    # equipment and tags (unique)
    combos = [(a, b) for a in LOCS for b in DEVS]
    used = set()
    tags = set()
    items = []
    for i, cat in enumerate(sc):
        j = H(f"eq{i}", len(combos))
        while j in used:
            j = (j + 1) % len(combos)
        used.add(j)
        equip = combos[j][0] + " " + combos[j][1]
        pref = PREFIX[H("pref", len(PREFIX))] if H("mixpref", 3) else PREFIX[H(f"pref{i}", len(PREFIX))]
        num = 100 + H(f"tagn{i}", 3900)
        tag = f"{pref}-{num}"
        while tag in tags:
            num += 7
            tag = f"{pref}-{num}"
        tags.add(tag)
        base = cat.split("_")[0]
        if base == "none":
            group = "none"
        elif base == "minor":
            group = "minor"
        elif base == "comp":
            group = "comp"
        else:
            group = "haz"
        lvl = cat.split("_")[1] if "_" in cat else ""
        cents = H(f"cents{i}", 4) == 0
        if cat == "none":
            cost = 0
        elif lvl == "eq":
            cost = thr
        elif lvl == "low":
            lo, hi = (5, 60) if group in ("minor", "haz") else (30, 95)
            frac = (lo + H(f"fr{i}", hi - lo + 1)) / 100.0
            v = float(int(thr * frac))
            if cents and v + 0.99 < thr:
                v += 0.99
            cost = norm(max(v, 1.0))
        else:
            f = 1.05 + H(f"fh{i}", 116) / 100.0
            v = float(int(thr * f) + 1)
            if cents:
                v += 0.99
            cost = norm(v)
        cues = CUES[group]
        cue = cues[H(f"cue{i}", len(cues))]
        part = PARTS[H(f"part{i}", len(PARTS))]
        items.append({"equipment": equip, "asset_tag": tag, "fault": FAULT[group],
                      "estimated_cost": cost, "_cue": cue, "_part": part})

    sup = FIRST[H("sf", len(FIRST))] + " " + LAST[H("sl", len(LAST))]
    venue = VENUES[H("venue", len(VENUES))]
    date = f"{MONTHS[H('mon', len(MONTHS))]} {1 + H('day', 28)}"
    label = ["Est.", "Estimate", "Repair estimate", "Quote"][H("label", 4)]
    nstyle = H("nstyle", 2)

    def note(it):
        if it["fault"] == "no_fault":
            return it["_cue"]
        if nstyle == 0:
            return f"{it['_part']}: {it['_cue']}"
        return f"tech note - {it['_cue']} ({it['_part']})"

    t = money(thr)
    pol = [
        f"Major repair threshold: {t}. A repair estimate at or above this amount is a major repair.",
        f"Repair policy: any estimate of {t} or more counts as a major repair.",
        f"Policy ceiling for routine repairs is {t}; an estimate that reaches that limit or goes over it is major.",
        f"Anything quoted at {t} or higher is a major repair under the equipment policy.",
    ][H("pol", 4)]
    hz = [
        "Safety hazards are always major, whatever the estimate.",
        "Any item that is a hazard to people is escalated no matter the cost.",
        "",
    ][H("hz", 3)]
    policy = (pol + " " + hz).strip()

    hv = H("head", 4)
    if hv == 0:
        head = f"{sup} is the supervisor on duty. Inspection log for {venue}, {date}."
    elif hv == 1:
        head = f"AV EQUIPMENT INSPECTION LOG\nVenue: {venue}\nDate: {date}\nSupervisor on duty: {sup}"
    elif hv == 2:
        head = f"Hi, below is today's walkthrough of {venue} ({date}). Please let {sup} know about anything that needs a big repair."
    else:
        head = f"Log header - Supervisor: {sup} | Site: {venue} | Date: {date}"

    fmt = H("fmt", 4)
    lines = []
    if fmt == 0:
        lines.append(f"Tag | Equipment | Technician note | {label}")
        for it in items:
            lines.append(f"{it['asset_tag']} | {it['equipment']} | {note(it)} | {money(it['estimated_cost'])}")
        body = "\n".join(lines)
    elif fmt == 1:
        for it in items:
            lines.append(f"- {it['equipment']} (tag {it['asset_tag']}) - {note(it)}. {label}: {money(it['estimated_cost'])}.")
        body = "\n".join(lines)
    elif fmt == 2:
        for i, it in enumerate(items):
            lines.append(f"{i + 1}. Checked the {it['equipment']}, asset tag {it['asset_tag']}. Note: {note(it)}. {label} {money(it['estimated_cost'])}.")
        body = "\n".join(lines)
    else:
        blocks = []
        for it in items:
            blocks.append(f"Equipment: {it['equipment']}\nTag: {it['asset_tag']}\nFinding: {note(it)}\n{label}: {money(it['estimated_cost'])}")
        body = "\n\n".join(blocks)

    foot = ["End of log.", "Please prepare the supervisor notification from this log.", "Flag anything major for the supervisor."][H("foot", 3)]
    if H("polpos", 2) == 0:
        text = head + "\n\n" + policy + "\n\n" + body + "\n\n" + foot
    else:
        text = head + "\n\n" + body + "\n\n" + policy + "\n\n" + foot

    facts_items = [{"equipment": it["equipment"], "asset_tag": it["asset_tag"], "fault": it["fault"],
                    "estimated_cost": it["estimated_cost"]} for it in items]
    facts = {"supervisor_name": sup, "major_repair_threshold": thr, "items": facts_items}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        salt = 0
        while True:
            text, facts = build(a.seed, n, salt)
            key = " ".join(text.lower().split())
            if key not in seen:
                seen.add(key)
                break
            salt += 1
        row = {"id": f"d-s{a.seed}-t719-{n:02d}", "sample_no": 719, "input": text, "facts": facts}
        print(json.dumps(row))


main()
