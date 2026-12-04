import argparse
import hashlib
import json
from itertools import product

FIRST = ["Dana", "Lee", "Maria", "Omar", "Priya", "Tomas", "Ines", "Kofi", "Hana", "Jonas", "Carla", "Wen"]
LAST = ["Ortiz", "Park", "Vance", "Nakamura", "Okafor", "Lindqvist", "Brandt", "Haddad", "Moreau", "Sato", "Ibarra", "Quill"]
PLACES = ["Main Stage", "Hall B", "Studio C", "Rehearsal Room", "Lobby", "Atrium", "Press Box", "East Wing",
          "Chapel", "Gym", "Control Room", "Balcony", "Annex", "Courtyard"]
DEVICES = ["Mixer", "Projector", "Camera Rig", "Console", "Amp Rack", "Wireless Receiver", "LED Wall Processor",
           "Stage Monitor", "Media Server", "Switcher", "Lighting Desk", "Capture Deck"]
LIMITS = [500, 750, 1000, 1200, 1500, 2000, 2500, 3000, 5000]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Sep", "Oct", "Nov"]

CUES = {
    "adjustment": ["adjustment", "re-seat and clean", "recalibrate"],
    "part_swap": ["swap part", "replace cable", "replace fuse", "replace lamp"],
    "component_repair": ["bench repair", "component repair", "rewind motor"],
    "replacement": ["unit replacement", "beyond repair", "replace the whole unit"],
}
STATUS_CUES = {
    "in_service": ["still in service", "usable"],
    "out_of_service": ["out of service", "pulled from use"],
}
DETAILS = ["Vendor quote attached.", "Parts are not on hand.", "Noticed during Friday load-in.",
           "Show calendar is clear until next week.", "Fault repeats under load.", "Photos saved to the shared drive."]
LIMIT_WORDS = ["limit", "ceiling", "cap", "maximum"]


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(lst, seed, n, tag):
    return lst[H(seed, n, tag) % len(lst)]


def shuffled(lst, seed, n, tag):
    return sorted(lst, key=lambda x: H(seed, n, tag + str(x)))


def fmt_cost(c, commas, dollar):
    s = f"{c:,}" if commas else str(c)
    return ("$" + s) if dollar else s


def build_facts(seed, n):
    limit = pick(LIMITS, seed, n, "limit")
    k = 2 + H(seed, n, "k") % 5
    names = [f + " " + l for f, l in product(FIRST, LAST)]
    pool = shuffled(names, seed, n, "sup")[: 2 + H(seed, n, "pool") % 2]
    combos = [p + " " + d for p, d in product(PLACES, DEVICES)]
    equips = shuffled(combos, seed, n, "eq")[:k]
    items = []
    for i in range(k):
        b = H(seed, n, f"b{i}") % 100
        if b < 40:
            bucket = "below"
        elif b < 55:
            bucket = "at"
        elif b < 92:
            bucket = "above"
        else:
            bucket = "minus"
        if n % 4 == 0 and i == 0:
            bucket = "at"
        if n % 5 == 1 and i == k - 1:
            bucket = "minus"
        if bucket == "below":
            c = max(25, (limit * (10 + H(seed, n, f"c{i}") % 71) // 100) // 5 * 5)
            c = min(c, limit - 5)
        elif bucket == "at":
            c = limit
        elif bucket == "minus":
            c = limit - 1
        else:
            c = limit + max(5, (limit * (5 + H(seed, n, f"c{i}") % 196) // 100) // 5 * 5)
        r = H(seed, n, f"r{i}") % 100
        if bucket in ("above", "at") and r < 30:
            rt = "replacement"
        elif r < 25:
            rt = "adjustment"
        elif r < 50:
            rt = "part_swap"
        elif r < 75:
            rt = "component_repair"
        else:
            rt = "replacement"
        st = "out_of_service" if H(seed, n, f"s{i}") % 100 < 45 else "in_service"
        items.append({
            "equipment": equips[i],
            "supervisor": pool[H(seed, n, f"p{i}") % len(pool)],
            "repair_type": rt,
            "estimated_cost": c,
            "service_status": st,
        })
    return {"major_cost_limit": limit, "items": items}


def build_input(seed, n, facts, layout):
    limit = facts["major_cost_limit"]
    items = facts["items"]
    commas = H(seed, n, "commas") % 2 == 0
    dollar = H(seed, n, "dollar") % 3 != 0
    lim_s = fmt_cost(limit, commas, dollar)
    lw = pick(LIMIT_WORDS, seed, n, "lw")
    policy = pick([
        f"Repair policy: a repair estimated at or above the {lw} of {lim_s} is a major repair and must be reported to the area supervisor; anything smaller stays with the shift tech.",
        f"Under the equipment repair policy, the {lw} for a major repair is {lim_s}. Estimates at or above that figure are major. Urgent notices are for gear that is down; the rest go in the weekly note.",
        f"Policy note: major repair means an estimate of {lim_s} or more (the {lw} set by the facilities office). Lower estimates are handled in house.",
    ], seed, n, "policy")
    rows = []
    for i, it in enumerate(items):
        rep = pick(CUES[it["repair_type"]], seed, n, f"rc{i}")
        st = pick(STATUS_CUES[it["service_status"]], seed, n, f"sc{i}")
        cost = fmt_cost(it["estimated_cost"], commas, dollar)
        asset = "AV-" + str(1000 + H(seed, n, f"as{i}") % 9000)
        tkt = 2000 + H(seed, n, f"t{i}") % 7000
        date = f"{1 + H(seed, n, f'd{i}') % 28} {pick(MONTHS, seed, n, f'm{i}')}"
        rows.append((it, rep, st, cost, asset, tkt, date))

    if layout == 0:
        labels = {
            "eq": pick(["Equipment", "Item", "Gear"], seed, n, "l1"),
            "sup": pick(["Supervisor", "Sup.", "Report to"], seed, n, "l2"),
            "rep": pick(["Tech note", "Work needed"], seed, n, "l3"),
            "cost": pick(["Est. cost", "Estimate", "Quote"], seed, n, "l4"),
            "st": pick(["Status", "Service"], seed, n, "l5"),
            "tkt": "Tkt", "asset": "Asset", "date": "Logged",
        }
        order = shuffled(["eq", "sup", "rep", "cost", "st", "tkt", "asset", "date"], seed, n, "ord")
        lines = ["AV equipment fault log - weekly review", policy, ""]
        lines.append(" | ".join(labels[c] for c in order))
        for it, rep, st, cost, asset, tkt, date in rows:
            cell = {"eq": it["equipment"], "sup": it["supervisor"], "rep": rep, "cost": cost,
                    "st": st, "tkt": str(tkt), "asset": asset, "date": date}
            lines.append(" | ".join(cell[c] for c in order))
        lines.append("")
        lines.append("Reviewed by the AV desk before the Monday production meeting.")
        return "\n".join(lines)

    if layout == 1:
        paras = []
        start_with_sup = n % 3 == 0
        if not start_with_sup:
            paras.append("Here is this week's AV fault log from the shop. " + policy)
        for i, (it, rep, st, cost, asset, tkt, date) in enumerate(rows):
            t = H(seed, n, f"tp{i}") % 2
            if t == 0:
                s = (f"{it['equipment']} (asset {asset}) is assigned to {it['supervisor']}. "
                     f"Tech note: {rep}. The estimate is {cost} and the unit is {st}.")
            else:
                s = (f"{it['supervisor']} is responsible for the {it['equipment']}, logged {date}. "
                     f"Tech note: {rep}; estimate {cost}. Current state: {st}.")
            if i == 0 and start_with_sup:
                s = (f"{it['supervisor']} forwarded this week's fault log, starting with the {it['equipment']} (asset {asset}). "
                     f"Tech note: {rep}; estimate {cost}. Current state: {st}.")
            paras.append(s)
        if start_with_sup:
            paras.append(policy)
        paras.append("Please sort out who needs to hear about what before Friday.")
        return "\n\n".join(paras)

    blocks = ["=== AV FAULT PACKET ===", "POLICY MEMO\n" + policy]
    for i, (it, rep, st, cost, asset, tkt, date) in enumerate(rows):
        detail = pick(DETAILS, seed, n, f"dt{i}")
        parts = {
            "eq": f"Equipment: {it['equipment']} (asset {asset})",
            "sup": f"Supervisor on record: {it['supervisor']}",
            "rep": f"Technician says: {rep}. {detail}",
            "cost": f"Vendor estimate came to {cost}; unit status: {st}.",
        }
        order = shuffled(["eq", "sup", "rep", "cost"], seed, n, f"po{i}")
        head = f"[Ticket T-{tkt}, opened {date}]"
        blocks.append(head + "\n" + "\n".join(parts[c] for c in order))
    blocks.append("End of packet. Forwarded by the AV desk.")
    return "\n---\n".join(blocks)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        layout = (n + a.seed) % 3
        facts = build_facts(a.seed, n)
        text = build_input(a.seed, n, facts, layout)
        key = " ".join(text.lower().split())
        if key in seen:
            text += f"\nRef {a.seed}-{n}."
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t719-{n:02d}", "sample_no": 719, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
