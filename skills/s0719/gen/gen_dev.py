import argparse
import hashlib
import json
import datetime
import sys

SITE_PRE = ["Eastgate", "Harbor", "Lakeview", "Northfield", "Redwood", "Summit", "Westbrook", "Cedar Hill",
            "Riverside", "Stonebridge", "Maple Court", "Ironwood", "Bayfront", "Pinecrest", "Oakmont",
            "Fairview", "Silverlake", "Granite Peak", "Brookside", "Sunset Ridge"]
SITE_SUF = ["Broadcast Center", "Arena", "Civic Theater", "Media Hall", "Convention Hall", "Production Studios",
            "Stadium", "Performing Arts Center", "Television Annex", "Concert Hall", "Sound Stage", "Live Events Venue"]
FIRST = ["Dana", "Luis", "Priya", "Marcus", "Elena", "Tomas", "Nadia", "Owen", "Hana", "Felix", "Rosa", "Kofi",
         "Ingrid", "Samir", "Leah", "Victor", "Mina", "Declan", "Yara", "Bruno", "Tessa", "Arjun", "Cleo", "Hugo"]
LAST = ["Whitlock", "Okafor", "Raman", "Delgado", "Lindqvist", "Brandt", "Haddad", "Fitzgerald", "Moreau", "Castellan",
        "Voss", "Adeyemi", "Kowalski", "Tanaka", "Brennan", "Salazar", "Pruitt", "Nakamura", "Oduya", "Hartwell",
        "Marchetti", "Ellison", "Duarte", "Sorensen"]
ROOMS = ["Studio A", "Studio B", "Studio C", "Control Room 1", "Main Stage", "Camera 3", "Camera 5", "Rack 2",
         "Lobby", "Press Room", "Edit Bay 4", "Truck 2", "Booth 1", "Green Room", "Hall B", "Rack 7"]
DEVICES = ["Mixing Console", "Audio Router", "Video Processor", "Sensor Block", "Display Wall",
           "Wireless Mic Receiver", "Projector", "Replay Server", "Switcher Frame", "Monitor Array",
           "Amplifier Rack", "Intercom Base Station", "LED Panel Controller", "Camera Control Unit",
           "Lighting Console", "Signal Converter"]
MODELS = ["VX-220", "M32", "RX-40", "PL9", "HD-700", "Q5", "S4000", "TX-18"]
ST_CUES = {"working": ["still working", "operational", "in service"],
           "degraded": ["degraded", "intermittent", "limited use"],
           "down": ["down", "out of service", "dead"]}
SV_CUES = {"in_house": ["in-house", "bench repair", "reseat", "cable swap"],
           "vendor_required": ["factory depot", "manufacturer service", "send to vendor"]}
THRESHOLDS = [2500, 3000, 5000, 7500, 10000, 12000, 15000, 20000, 25000]
LIMIT_WORDS = ["maximum", "limit", "ceiling", "cap"]
EVENTS = ["load-in", "Friday's show", "the overnight rack walk", "the storm outage", "a rehearsal"]
NOTES = ["noted at load-in", "after the show", "reported by FOH", "found during check", "overnight rack walk"]


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def fmt_num(x, commas, dollar):
    if isinstance(x, float) and x != int(x):
        s = f"{x:,}" if commas else repr(x)
    else:
        x = int(x)
        s = f"{x:,}" if commas else str(x)
    return ("$" + s) if dollar else s


def build(seed, n, salt):
    def g(tag):
        return H(seed, n, f"{tag}-{salt}")

    def pick(lst, tag):
        return lst[g(tag) % len(lst)]

    site = pick(SITE_PRE, "sp") + " " + pick(SITE_SUF, "ss")
    sup = pick(FIRST, "sf") + " " + pick(LAST, "sl")
    thr = pick(THRESHOLDS, "thr")
    commas = g("commas") % 2 == 0
    dollar = g("dollar") % 2 == 0
    thr_s = fmt_num(thr, commas, dollar)
    lw = pick(LIMIT_WORDS, "lw")
    base = datetime.date(2024, 1, 1) + datetime.timedelta(days=g("date") % 300)
    st_label = pick(["status", "condition", "state"], "stl")
    sv_label = pick(["fix", "repair path", "service route"], "svl")
    cl = pick(["estimate", "quote", "bid", "est"], "cl")
    layout = (n + seed) % 3
    o = g("open") % 3

    cnt = pick([1, 2, 3, 3, 4, 4, 5, 6], "cnt")
    sc = g("sc") % 6
    items = []
    used = set()
    for i in range(cnt):
        j = 0
        while True:
            room = ROOMS[g(f"room{i}-{j}") % len(ROOMS)]
            dev = DEVICES[g(f"dev{i}-{j}") % len(DEVICES)]
            label = room + " " + dev
            if g(f"mod{i}-{j}") % 10 < 3:
                label += " " + MODELS[g(f"mdl{i}-{j}") % len(MODELS)]
            if label not in used:
                used.add(label)
                break
            j += 1
        status = ["working", "degraded", "down"][g(f"st{i}") % 3]
        if g(f"stx{i}") % 100 < 10:
            status = "down"
        r = g(f"cls{i}") % 100
        vendor = g(f"ven{i}") % 100 < 35
        if r < 40:
            cls = "below"
        elif r < 55:
            cls = "at"
        else:
            cls = "above"
        if sc == 0:
            cls, vendor = "below", False
        if sc == 2 and i == 0:
            cls, vendor = "at", False
        if cls == "below":
            ratio = [3, 8, 15, 30, 45, 60, 80, 95, 99][g(f"rat{i}") % 9]
            val = int(thr * ratio / 100) // 5 * 5
            val = max(60, min(val, thr - 5))
            if g(f"half{i}") % 7 == 0:
                val = float(val) + 0.5
        elif cls == "at":
            val = thr
        else:
            ratio = [105, 120, 140, 170, 200, 250][g(f"rat{i}") % 6]
            val = int(thr * ratio / 100) // 10 * 10
            val = max(val, thr + 10)
        service = "vendor_required" if vendor else "in_house"
        d = base + datetime.timedelta(days=g(f"d{i}") % 6)
        items.append({
            "eq": label, "status": status, "service": service, "cost": val,
            "cost_s": fmt_num(val, commas, dollar),
            "st_cue": ST_CUES[status][g(f"stc{i}") % 3],
            "sv_cue": SV_CUES[service][g(f"svc{i}") % len(SV_CUES[service])],
            "tag": "AV-" + str(1000 + g(f"tag{i}") % 9000),
            "date": d.isoformat(),
            "note": NOTES[g(f"note{i}") % len(NOTES)],
        })

    pols = [
        f"Major repair policy: an estimate at or over the {lw} of {thr_s} makes a repair major, as does any job that has to go outside to the manufacturer or vendor. Notify {sup} when that happens.",
        f"Escalation rule: report to supervisor {sup} any repair whose estimate meets or exceeds the {lw} ({thr_s}), and any repair that only the maker can perform.",
        f"Anything quoted at {thr_s} or more (our repair {lw}) is a major repair, and so is anything the vendor has to handle. Supervisor to notify: {sup}.",
        f"{sup} needs to hear about major repairs. Major means an estimate at or over the {lw} of {thr_s}, or work the manufacturer or vendor must do.",
    ]
    policy = pols[3] if o == 1 else pols[g("pol") % 3]

    if layout == 0:
        heading = f"{site} - equipment fault and repair log, week of {base.isoformat()}"
        cols = [
            ("tag", ["Tag", "Asset"], lambda it: it["tag"]),
            ("eq", ["Equipment", "Unit"], lambda it: it["eq"]),
            ("date", ["Logged", "Reported"], lambda it: it["date"]),
            ("st", [st_label.capitalize()], lambda it: it["st_cue"]),
            ("sv", [sv_label.capitalize()], lambda it: it["sv_cue"]),
            ("cost", [cl.capitalize()], lambda it: it["cost_s"]),
            ("note", ["Notes"], lambda it: it["note"]),
        ]
        cols = sorted(cols, key=lambda c: H(seed, n, f"col-{c[0]}-{salt}"))
        hdr = " | ".join(c[1][g("hn" + c[0]) % len(c[1])] for c in cols)
        rows = [" | ".join(c[2](it) for c in cols) for it in items]
        table = hdr + "\n" + "\n".join(rows)
        if o == 0:
            blocks = [heading, policy, table]
        elif o == 1:
            blocks = [policy, heading, table]
        else:
            blocks = [heading, table, policy]
        text = "\n\n".join(blocks)
    elif layout == 1:
        intro = pick([f"{site} shift notes for {base.isoformat()}.",
                      f"End-of-day notes from the {site} AV crew, {base.isoformat()}."], "intro")
        sents = []
        for i, it in enumerate(items):
            t = g(f"tpl{i}") % 3
            if t == 0:
                s = f"{it['eq']} - {st_label} is {it['st_cue']}; {sv_label}: {it['sv_cue']}; {cl} {it['cost_s']} before tax."
            elif t == 1:
                s = f"On {it['eq']}, the tech marked {st_label} as {it['st_cue']}. The {sv_label} is {it['sv_cue']}, and the {cl} came back at {it['cost_s']} with parts."
            else:
                ev = EVENTS[g(f"ev{i}") % len(EVENTS)]
                s = f"Checked {it['eq']} after {ev}; {st_label} {it['st_cue']}. {sv_label.capitalize()} {it['sv_cue']}. {cl.capitalize()} {it['cost_s']} for parts and labor."
            sents.append(s)
        body = " ".join(sents)
        closing = "That is everything on the rack walk list."
        if o == 0:
            text = f"{intro} {policy} {body} {closing}"
        elif o == 1:
            text = f"{policy} {intro} {body} {closing}"
        else:
            text = f"{intro} {body} {policy}"
    else:
        k = len(items)
        slip = f"{site} fault packet - routing slip, {k} tickets attached, week of {base.isoformat()}."
        if o == 1:
            memo = f"{policy} (Escalation memo, facilities.)"
        else:
            memo = f"ESCALATION MEMO - {policy}"
        tickets = []
        for i, it in enumerate(items):
            tickets.append(
                f"TICKET {i + 1} ({it['date']}, tag {it['tag']}): On inspection, {it['eq']} shows {it['st_cue']}. "
                f"Recommended {sv_label}: {it['sv_cue']}. The written {cl} is {it['cost_s']} including parts and labor.")
        if o == 0:
            docs = [slip, memo] + tickets
        elif o == 1:
            docs = [memo, slip] + tickets
        else:
            docs = [slip] + tickets + [memo]
        text = "\n\n".join(docs)

    facts = {
        "site": site,
        "supervisor": sup,
        "major_threshold": thr,
        "items": [{"equipment": it["eq"], "status": it["status"], "service": it["service"],
                   "repair_cost": it["cost"]} for it in items],
    }
    return text, facts


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    out = []
    for n in range(a.per_task):
        salt = 0
        while True:
            text, facts = build(a.seed, n, salt)
            key = norm(text)
            if key not in seen:
                seen.add(key)
                break
            salt += 1
        out.append({"id": f"d-s{a.seed}-t719-{n:02d}", "sample_no": 719, "input": text, "facts": facts})
    for r in out:
        sys.stdout.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
