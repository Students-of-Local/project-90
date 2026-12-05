import argparse
import hashlib
import json
import sys

THRS = [500, 750, 1000, 1200, 1500, 2000, 2500, 3000, 4000, 5000, 7500, 10000]
FIRST = ["Renata", "Colm", "Priya", "Tomas", "Imani", "Greta", "Owen", "Lucia", "Kenji", "Noor", "Hollis", "Felix"]
LAST = ["Abernathy", "Brandt", "Okafor", "Lindqvist", "Vasquez", "Ashby", "Moreau", "Tanaka", "Pruitt", "Halvorsen", "Ferreira", "Kowalczyk"]
DEVS = [
    ("Mixing Console", "SSL"), ("Power Amp", "PA"), ("Wireless Mic Receiver", "WR"),
    ("LED Wall Processor", "LW"), ("Projector", "HP"), ("PTZ Camera", "PTZ"),
    ("Video Switcher", "VS"), ("Confidence Monitor", "CM"), ("Intercom Base Station", "IC"),
    ("Wedge Monitor", "WM"), ("Lavalier Mic Kit", "LM"), ("Tripod Head", "TH"),
    ("Audio Snake", "AS"), ("Signal Router", "SR"), ("Rack Server", "RS"),
    ("Stage Light Dimmer", "DM"), ("Teleprompter", "TP"), ("Field Recorder", "FR"),
    ("Subwoofer", "SW"), ("Media Server", "MS"),
]
LOCS = ["Studio B", "Studio A", "Harbor Stage", "Cam 3", "Rack 2", "Control Room", "Lobby Wall",
        "Theater 1", "Press Room", "Mobile Unit", "Edit Bay 4", "Rehearsal Hall"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
DEPTS = ["events", "broadcast", "campus media", "production", "facilities", "news"]
CONDS = ["cosmetic", "degraded", "failed", "safety_hazard"]
CUES = {
    "cosmetic": ["cosmetic", "scuffed", "scratched casing"],
    "degraded": ["intermittent", "degraded", "noisy", "crackling"],
    "failed": ["failed", "dead", "no output", "won't power on"],
    "safety_hazard": ["smoking", "burning smell", "sparking", "exposed wiring", "safety hazard"],
}
SC = {
    0: ("failed", "over"), 1: ("degraded", "over"), 2: ("safety_hazard", "over"),
    3: ("safety_hazard", "under"), 4: ("failed", "under"), 5: ("degraded", "under"),
    6: ("cosmetic", "under"), 7: ("failed", "at"), 8: ("safety_hazard", "at"),
    9: ("cosmetic", "over"), 10: (None, "below1"),
}
POL = [
    "Major-repair policy: any repair estimate of {T} or more, or any item that is unsafe to operate, is a major repair and must be reported to {ref}.",
    "Policy: when an estimate reaches {T} or higher, or the unit puts crew at risk, notify {ref} right away.",
    "Repairs estimated at a minimum of {T}, and any equipment that endangers people, count as major and go to {ref}.",
    "Anything quoted under {T} stays with the shop unless it endangers people; quotes of {T} or more are major and get reported to {ref}.",
    "Major repair means an estimate at or above the {T} limit, or a unit that is dangerous to use. Tell {ref} about each one.",
    "Escalation rule: a quote that meets or exceeds {T}, or any dangerous-to-use gear, is escalated to {ref}.",
]


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()[:12], 16)


def money(v, comma, dollar):
    s = f"{v:,}" if comma else str(v)
    return ("$" + s) if dollar else s


def estimate(kind, thr, g, j):
    if kind == "over":
        opts = [5, 50, 100, 250, 400, 1200, thr // 2, thr]
        est = thr + opts[g("r%d" % j) % 8]
        if g("odd%d" % j) % 3 == 0:
            est += 35
        return est
    if kind == "under":
        frac = [5, 10, 20, 35, 50, 65, 80, 90, 95][g("f%d" % j) % 9]
        return max(20, thr * frac // 100 // 5 * 5)
    if kind == "at":
        return thr
    return thr - [1, 5, 10, 25][g("b%d" % j) % 4]


def build(seed, n):
    g = lambda tag: H(seed, n, tag)
    thr = THRS[g("thr") % len(THRS)]
    sup = FIRST[g("fn") % len(FIRST)] + " " + LAST[g("ln") % len(LAST)]
    k = 2 + g("k") % 6
    mode = g("mode") % 8
    if mode == 0:
        pool = [4, 5, 6, 10]
    elif mode == 1:
        pool = [0, 1, 2, 3, 7, 8, 9]
    else:
        pool = list(range(11))
    base = g("base")
    step = [1, 3][g("step") % 2]
    scs = [pool[(base + j * step) % len(pool)] for j in range(k)]
    if not any(s in (7, 8, 10) for s in scs):
        scs[-1] = 10 if mode == 0 else 7
    devs = sorted(range(len(DEVS)), key=lambda i: g("dev%d" % i))[:k]
    items = []
    extra = []
    for j in range(k):
        cond, kind = SC[scs[j]]
        if cond is None:
            cond = CONDS[g("c10%d" % j) % 4]
        est = estimate(kind, thr, g, j)
        loc = LOCS[g("loc%d" % j) % len(LOCS)]
        d = DEVS[devs[j]]
        name = "%s %s %s-%d" % (loc, d[0], d[1], 10 + g("num%d" % j) % 90)
        cue = CUES[cond][g("cue%d" % j) % len(CUES[cond])]
        items.append({"equipment": name, "condition": cond, "estimate": est})
        extra.append({
            "cue": cue,
            "tick": "RL-%d" % (1000 + g("tk%d" % j) % 9000),
            "tech": chr(65 + g("t1%d" % j) % 26) + chr(65 + g("t2%d" % j) % 26),
            "date": "%s %d" % (MONTHS[g("m%d" % j) % 12], 1 + g("d%d" % j) % 28),
            "po": ("PO-%d" % (4000 + g("po%d" % j) % 5000)) if g("pov%d" % j) % 3 else "n/a",
            "dept": DEPTS[g("dp%d" % j) % len(DEPTS)],
        })
    order = sorted(range(k), key=lambda j: g("ord%d" % j))
    items = [items[j] for j in order]
    extra = [extra[j] for j in order]

    comma = g("comma") % 2 == 0
    dol = g("dol") % 2 == 0
    layout = (n + seed) % 5
    supfirst = layout in (1, 3) or g("sf") % 2 == 0
    ref = "the supervisor" if supfirst else sup
    T = money(thr, comma, dol or g("tdol") % 2 == 0)
    policy = POL[g("pol") % len(POL)].format(T=T, ref=ref)
    week = "%s %d" % (MONTHS[g("wm") % 12], 1 + g("wd") % 28)

    def E(it):
        return money(it["estimate"], comma, dol)

    if layout == 0:
        keys = ["ticket", "equip", "cond", "est", "tech", "opened"]
        if g("po") % 2:
            keys.append("po")
        keys = sorted(keys, key=lambda c: g("col" + c))
        labs = {
            "ticket": ["Ticket", "Ref", "WO #"], "equip": ["Equipment", "Item", "Asset"],
            "cond": ["Condition", "Fault reported", "Status"],
            "est": ["Estimate", "Est. (USD)", "Quote", "Repair est."],
            "tech": ["Tech", "Bench tech"], "opened": ["Opened", "Logged"],
            "po": ["PO", "Purchase order"],
        }
        header = " | ".join(labs[c][g("lab" + c) % len(labs[c])] for c in keys)
        cv = g("cv") % 3
        lines = []
        if supfirst:
            lines.append(sup + " | AV shop lead")
        lines.append("AV SHOP REPAIR LOG, week of " + week)
        lines.append(policy)
        lines.append("")
        lines.append(header)
        for it, ex in zip(items, extra):
            cue = [ex["cue"], ex["cue"] + " on arrival", ex["cue"] + " per operator"][cv]
            cells = {"ticket": ex["tick"], "equip": it["equipment"], "cond": cue,
                     "est": E(it), "tech": ex["tech"], "opened": ex["date"], "po": ex["po"]}
            lines.append(" | ".join(cells[c] for c in keys))
        return thr, sup, items, "\n".join(lines)

    if layout == 1:
        tpls = [
            'The {eq} was logged with the note "{cue}" and an estimate of {E}.',
            "Tech note for {eq}: {cue}. Estimate to repair: {E}.",
            "{eq} ({cue}) - the bench quotes {E} for the work.",
            "We have a quote of {E} on the {eq}; the fault is noted as {cue}.",
        ]
        parts = ["%s is the supervisor on call for the AV shop this week and wants to hear about major repairs only." % sup,
                 policy, "Here is what the bench has logged since %s:" % week]
        sents = []
        for j, (it, ex) in enumerate(zip(items, extra)):
            t = tpls[g("tp%d" % j) % 4]
            sents.append(t.format(eq=it["equipment"], cue=ex["cue"], E=E(it)))
        parts.append(" ".join(sents))
        parts.append("Everything else on the bench is cleared.")
        return thr, sup, items, " ".join(parts)

    if layout == 2:
        blocks = []
        if supfirst:
            blocks.append(sup + " - supervisor copy of the shop packet for " + week)
        blocks.append("MEMO from the shop office\n" + policy)
        if not supfirst:
            pass
        for it, ex in zip(items, extra):
            blocks.append(
                "SERVICE TICKET %s (opened %s, tech %s)\nBench receipt: %s, received from the %s crew.\nTech note: %s. Shop quote: %s (qty 1)."
                % (ex["tick"], ex["date"], ex["tech"], it["equipment"], ex["dept"], ex["cue"], E(it)))
        return thr, sup, items, "\n---\n".join(blocks)

    if layout == 3:
        orders = [("item", "fault", "est"), ("fault", "item", "est"), ("item", "est", "fault"), ("est", "item", "fault")]
        od = orders[g("od") % 4]
        estlab = ["est", "quote", "estimate"][g("el") % 3]
        lines = ["%s (AV shop lead) - intake sheet, %s." % (sup, week), policy,
                 "Fields: ref; " + "; ".join(od) + "; opened"]
        for i, (it, ex) in enumerate(zip(items, extra)):
            cells = {"item": it["equipment"], "fault": ex["cue"], "est": "%s %s" % (estlab, E(it))}
            lines.append("%d) %s; %s; opened %s" % (i + 1, ex["tick"], "; ".join(cells[c] for c in od), ex["date"]))
        return thr, sup, items, "\n".join(lines)

    lines = ["Subject: Repair queue for " + week, ""]
    if supfirst:
        lines.append("%s, here is the repair queue for %s." % (sup, week))
    else:
        lines.append("Hi all, here is the repair queue for %s." % week)
    lines.append("")
    lines.append(policy)
    lines.append("")
    lines.append("This week's queue:")
    va = g("va") % 2 == 0
    for it, ex in zip(items, extra):
        if va:
            lines.append("- %s: %s; est. %s, PO %s" % (it["equipment"], ex["cue"], E(it), ex["po"]))
        else:
            lines.append("- %s -- %s -- repair estimate %s, qty 1" % (it["equipment"], ex["cue"], E(it)))
    lines.append("")
    lines.append("Thanks, bench team")
    return thr, sup, items, "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        thr, sup, items, text = build(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            text += "\nBench ref %d" % (n + 1)
        seen.add(key)
        row = {
            "id": "d-s%d-t719-%02d" % (a.seed, n),
            "sample_no": 719,
            "input": text,
            "facts": {"supervisor": sup, "threshold": thr, "items": items},
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
