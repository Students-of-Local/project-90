import argparse
import hashlib
import json


def make_draw(seed):
    box = {"i": 0}

    def draw():
        h = hashlib.sha256(f"{seed}-{box['i']}".encode()).digest()
        box["i"] += 1
        return int.from_bytes(h, "big")

    return draw


def pick(draw, seq):
    return seq[draw() % len(seq)]


def randint(draw, a, b):
    return a + draw() % (b - a + 1)


SUPERVISORS = [
    "Dana Whitfield", "Marcus Oyelaran", "Priya Venkataraman",
    "Sofia Delacroix", "Henry Ashby", "Nadia Kowalczyk",
    "Tomas Rivera", "Ingrid Solberg", "Rafael Montoya",
    "Yuki Tanaka", "Grace Abernathy", "Omar Haddad",
]

VENUES = [
    "Northgate Concord Arena", "Harborlight Playhouse",
    "Meridian Civic Auditorium", "Fairmont Row Studios",
    "Cedar Point Amphitheater", "Lakeshore Broadcast Annex",
    "Old Mill Community Theater", "Beacon Hill Media Center",
]

EQUIPMENT = [
    "wireless microphone receiver", "LED video wall processor",
    "audio mixer console", "stage monitor speaker",
    "camera crane", "lighting dimmer rack",
    "video switcher", "playback server",
    "intercom base station", "follow spotlight",
    "confidence monitor", "teleprompter unit",
    "digital audio snake", "panel projector",
]

FAULT_CUES = {
    "no_fault": ["no fault found", "passed check"],
    "minor_wear": ["worn", "loose", "scuffed"],
    "component_failure": ["failed", "not working", "dead"],
    "safety_hazard": ["exposed wiring", "burning smell", "overheating", "sparking"],
}

FAULT_CYCLE = ["component_failure", "safety_hazard", "minor_wear", "no_fault"]

THRESHOLDS = [500, 750, 1000, 1250, 2000]


def build_items(draw, i, threshold):
    n = randint(draw, 3, 5)
    items = []
    for j in range(n):
        fault = FAULT_CYCLE[(i + j) % len(FAULT_CYCLE)]
        cue = pick(draw, FAULT_CUES[fault])
        equip = pick(draw, EQUIPMENT)
        tag = "AV-" + str(randint(draw, 1000, 9999))
        if fault == "no_fault":
            cost = 0
        else:
            cost = randint(draw, 40, 3200)
        items.append({
            "equipment": equip,
            "asset_tag": tag,
            "fault": fault,
            "cue": cue,
            "estimated_cost": cost,
        })
    return items


def layout_log(venue, sup, thr, items, ref):
    lines = [f"{venue} - AV MAINTENANCE / REPAIR LOG (ref {ref})",
             f"Duty supervisor: {sup}",
             f"Escalation policy: any repair estimate at or above ${thr:,} counts as a major repair and is reported to the supervisor.",
             ""]
    for k, it in enumerate(items, 1):
        lines.append(f"{k}. {it['equipment']} [{it['asset_tag']}] - {it['cue']} - estimate ${it['estimated_cost']:,}")
    return "\n".join(lines)


def layout_workorder(venue, sup, thr, items, ref):
    lines = [f"WORK ORDER PACKET - {venue} (packet {ref})",
             f"Prepared for supervisor {sup}. Policy flags any quoted repair of {thr:,} dollars or more as major.",
             ""]
    for k, it in enumerate(items, 1):
        lines.append(f"WO-{ref}-{k}: {it['equipment']}, asset {it['asset_tag']}. Technician note: {it['cue']}. Quoted repair: {it['estimated_cost']:,} dollars.")
    return "\n".join(lines)


def layout_inspection(venue, sup, thr, items, ref):
    lines = [f"{venue} PRE-EVENT INSPECTION SHEET (sheet {ref})",
             f"Supervisor to notify: {sup}",
             f"Major-repair cutoff (USD): {thr:,}",
             ""]
    for it in items:
        lines.append(f"- {it['asset_tag']} {it['equipment']}: {it['cue']}; ballpark fix USD {it['estimated_cost']:,}")
    return "\n".join(lines)


def layout_table(venue, sup, thr, items, ref):
    lines = [f"{venue} (log {ref})",
             f"supervisor on shift: {sup} ; major if estimate >= {thr:,}",
             "asset | equipment | condition | estimate"]
    for it in items:
        lines.append(f"{it['asset_tag']} | {it['equipment']} | {it['cue']} | {it['estimated_cost']:,}")
    return "\n".join(lines)


def layout_narrative(venue, sup, thr, items, ref):
    lines = [f"Maintenance log, {venue} (entry {ref}). Escalate to {sup} anything estimated at {thr:,} dollars or above."]
    for it in items:
        lines.append(f"{it['asset_tag']} ({it['equipment']}) came in {it['cue']}; shop estimate {it['estimated_cost']:,} dollars.")
    return "\n".join(lines)


LAYOUTS = [layout_log, layout_workorder, layout_inspection, layout_table, layout_narrative]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    n_rows = args.per_task
    sample_no = 719
    draw = make_draw(seed)
    for i in range(n_rows):
        sup = pick(draw, SUPERVISORS)
        venue = pick(draw, VENUES)
        thr = pick(draw, THRESHOLDS)
        items = build_items(draw, i, thr)
        ref = hashlib.sha256(f"{seed}-row-{i}".encode()).hexdigest()[:5].upper() + f"-{i:02d}"
        layout = LAYOUTS[i % len(LAYOUTS)]
        input_str = layout(venue, sup, thr, items, ref)
        facts = {
            "supervisor_name": sup,
            "major_repair_threshold": thr,
            "items": [
                {
                    "equipment": it["equipment"],
                    "asset_tag": it["asset_tag"],
                    "fault": it["fault"],
                    "estimated_cost": it["estimated_cost"],
                }
                for it in items
            ],
        }
        row = {
            "id": f"v-t{sample_no}-{i:02d}",
            "sample_no": sample_no,
            "input": input_str,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
