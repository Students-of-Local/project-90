import argparse
import datetime
import hashlib
import json

MAINT = [
    "quarterly calibration",
    "annual preventive maintenance",
    "PM inspection of power supply",
    "electrical safety inspection",
    "preventive maintenance and filter cleaning",
    "calibration of pressure sensor",
    "inspection of battery pack",
    "semiannual PM visit",
    "calibration check of output dose",
    "preventive service of cooling system",
]
REPAIR = [
    "replaced detector board",
    "replaced power cable",
    "corrective repair of display fault",
    "repair of motor drive",
    "replaced cooling fan",
    "fault traced to loose connector",
    "corrective repair of foot pedal",
    "replaced pump relay",
    "repair of alarm speaker",
    "replaced touch panel after fault",
]
UPDATE = [
    "firmware {v} required update",
    "software update to version {v}",
    "patch {v} applied",
    "firmware {v} installed",
    "required update {v} from vendor",
    "security patch {v}",
]
POOLS = {"maintenance": MAINT, "repair": REPAIR, "update": UPDATE}
KINDS = ["maintenance", "repair", "update"]
TYPECUES = {
    "maintenance": ["PM", "preventive", "calibration", "inspection"],
    "repair": ["repair", "corrective", "fault"],
    "update": ["firmware", "patch", "required update", "software update"],
}
PRE = ["MX", "BME", "ASSET", "CE", "RAD", "INF", "HT"]
NAMES = ["Lumen", "Corvin", "Pelham", "Aster", "Vantor", "Helix", "Norwick", "Sabre", "Tolland", "Quillon"]
SUFF = ["400", "X2", "3000", "VS-12", "Pro 7", "200i", "S5", "610"]
DEPTS = ["Radiology", "ICU", "Cardiology lab", "Dialysis unit", "Surgical suite 3", "Neonatal unit", "Endoscopy"]
TECHS = ["R. Imani", "D. Vasquez", "K. Lindqvist", "S. Ngata", "M. Prakash", "J. Okonkwo"]


def H(seed, i, label):
    return int(hashlib.sha256(f"{seed}-{i}-{label}".encode()).hexdigest(), 16)


def pick(lst, seed, i, label):
    return lst[H(seed, i, label) % len(lst)]


def fmt_cost(c, h, dollar):
    if isinstance(c, int):
        s = f"{c:,}" if (c >= 1000 and h % 2 == 0) else str(c)
    else:
        s = f"{c:,.2f}" if (c >= 1000 and h % 2 == 0) else f"{c:.2f}"
    return ("$" if dollar else "") + s


def make_cost(kind, seed, i, j):
    h = H(seed, i, f"c{j}")
    if kind == "maintenance":
        if h % 10 < 4:
            return 0
        return 60 + (h // 10) % 540
    if kind == "update":
        if h % 10 < 7:
            return 0
        return 100 + (h // 10) % 800
    base = 120 + (h // 10) % 9700
    if h % 3 == 0:
        cents = 1 + (h // 100000) % 99
        if cents % 10 == 0:
            cents += 1
        return round(base + cents / 100.0, 2)
    return base


def gen_events(seed, i):
    n = 3 + H(seed, i, "n") % 5
    if H(seed, i, "short") % 7 == 0:
        n = 1 + H(seed, i, "n2") % 2
    kinds = []
    force = n >= 3 and H(seed, i, "force") % 3 != 0
    if force:
        perm = KINDS[:]
        s = H(seed, i, "perm") % 6
        order = [(0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)][s]
        kinds = [perm[x] for x in order]
    while len(kinds) < n:
        kinds.append(KINDS[H(seed, i, f"k{len(kinds)}") % 3])
    kinds = kinds[:n]
    d = datetime.date(2022, 1, 1) + datetime.timedelta(days=H(seed, i, "d0") % 900)
    events = []
    used = set()
    for j, k in enumerate(kinds):
        if j > 0:
            d = d + datetime.timedelta(days=12 + H(seed, i, f"dd{j}") % 130)
        text = None
        for t in range(8):
            pool = POOLS[k]
            tpl = pool[H(seed, i, f"p{j}-{t}") % len(pool)]
            v = "%d.%d.%d" % (1 + H(seed, i, f"v{j}-{t}") % 5,
                              (H(seed, i, f"w{j}-{t}") // 7) % 10,
                              (H(seed, i, f"x{j}-{t}") // 11) % 10)
            text = tpl.format(v=v)
            if text not in used:
                break
        used.add(text)
        events.append({
            "date": d.isoformat(),
            "kind": k,
            "description": text,
            "cost_usd": make_cost(k, seed, i, j),
        })
    return events


def shuffled(items, seed, i, label):
    return sorted(items, key=lambda x: H(seed, i, label + str(x[0])))


def layout_table(seed, i, tag, model, events):
    dept = pick(DEPTS, seed, i, "dept")
    taglab = pick(["Asset tag", "Tag", "Asset ID", "Equip tag"], seed, i, "tl")
    modlab = pick(["Model", "Device", "Unit model"], seed, i, "ml")
    datelab = pick(["Date", "Svc date", "Completed"], seed, i, "dl")
    worklab = pick(["Work performed", "Description", "Service note", "Details"], seed, i, "wl")
    costlab = pick(["Cost (USD)", "Cost", "Billed", "Amount USD"], seed, i, "cl")
    use_type = H(seed, i, "ut") % 2 == 0
    dollar = H(seed, i, "dol") % 2 == 0
    cols = [("date", datelab), ("work", worklab), ("cost", costlab),
            ("wo", pick(["WO#", "Work order", "Ticket"], seed, i, "wol")),
            ("tech", pick(["Tech", "Engineer", "Serviced by"], seed, i, "tel"))]
    if H(seed, i, "hrs") % 2 == 0:
        cols.append(("hrs", pick(["Hrs", "Labor hours"], seed, i, "hl")))
    if use_type:
        cols.append(("type", "Type"))
    cols = shuffled(cols, seed, i, "col")
    lines = [f"Service history export for {dept}",
             f"{taglab}: {tag}    {modlab}: {model}",
             " | ".join(c[1] for c in cols)]
    for j, e in enumerate(events):
        cell = {
            "date": e["date"],
            "work": e["description"],
            "cost": fmt_cost(e["cost_usd"], H(seed, i, f"f{j}"), dollar),
            "wo": "WO-%d" % (10000 + H(seed, i, f"wo{j}") % 89999),
            "tech": pick(TECHS, seed, i, f"t{j}"),
            "hrs": "%d.%d" % (H(seed, i, f"h{j}") % 6, (H(seed, i, f"hh{j}") // 3) % 10),
            "type": pick(TYPECUES[e["kind"]], seed, i, f"ty{j}"),
        }
        lines.append(" | ".join(cell[c[0]] for c in cols))
    return "\n".join(lines)


def layout_prose(seed, i, tag, model, events):
    dept = pick(DEPTS, seed, i, "dept")
    v = H(seed, i, "intro") % 3
    if v == 0:
        intro = f"{tag} is the asset tag of the {model} in {dept}. Here is what the maintenance file shows."
    elif v == 1:
        intro = f"The {model} in {dept} (asset tag {tag}) has the following service history."
    else:
        intro = f"{model}, asset tag {tag}: biomed file notes for {dept}."
    dollar = H(seed, i, "dol") % 3 != 0
    parts = [intro]
    for j, e in enumerate(events):
        c = fmt_cost(e["cost_usd"], H(seed, i, f"f{j}"), True)
        if not dollar:
            c = c.replace("$", "") + " dollars"
        tech = pick(TECHS, seed, i, f"t{j}")
        wo = "WO-%d" % (10000 + H(seed, i, f"wo{j}") % 89999)
        t = H(seed, i, f"s{j}") % 3
        if t == 0:
            s = f"On {e['date']}, {tech} logged {e['description']}; billed {c}."
        elif t == 1:
            s = f"{e['date']}: {e['description']} (cost {c}, work order {wo})."
        else:
            s = f"The entry dated {e['date']} reads {e['description']}, charge {c}, signed off by {tech}."
        parts.append(s)
    return " ".join(parts)


def layout_packet(seed, i, tag, model, events):
    docs = []
    titles = {"maintenance": "PM checklist PM-%d", "repair": "Repair ticket RT-%d",
              "update": "Software release notice SR-%d"}
    dollar = H(seed, i, "dol") % 2 == 0
    for j, e in enumerate(events):
        title = "=== " + titles[e["kind"]] % (2000 + H(seed, i, f"tn{j}") % 7999) + " ==="
        fields = [
            ("eq", f"Equipment: {model}, tag {tag}"),
            ("date", f"{pick(['Date', 'Performed on', 'Closed'], seed, i, f'dl{j}')}: {e['date']}"),
            ("work", f"{pick(['Work', 'Task', 'Summary'], seed, i, f'wl{j}')}: {e['description']}"),
            ("cost", f"{pick(['Cost', 'Invoice total', 'Amount'], seed, i, f'cl{j}')}: {fmt_cost(e['cost_usd'], H(seed, i, f'f{j}'), dollar)}"),
            ("tech", f"Technician: {pick(TECHS, seed, i, f't{j}')}"),
        ]
        if H(seed, i, f"hx{j}") % 2 == 0:
            fields.append(("hrs", "Labor hours: %d.%d" % (H(seed, i, f"h{j}") % 6, (H(seed, i, f"hh{j}") // 3) % 10)))
        fields = shuffled(fields, seed, i, f"fo{j}")
        docs.append(title + "\n" + "\n".join(f[1] for f in fields))
    return "\n---\n".join(docs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        seed = a.seed
        num = 1000 + H(seed, i, "tagn") % 8999
        if H(seed, i, "tagw") % 3 == 0:
            num = 10000 + H(seed, i, "tagn5") % 89999
        tag = f"{pick(PRE, seed, i, 'pre')}-{num}"
        model = f"{pick(NAMES, seed, i, 'nm')} {pick(SUFF, seed, i, 'sf')}"
        events = gen_events(seed, i)
        lay = (i + seed) % 3
        if lay == 0:
            text = layout_table(seed, i, tag, model, events)
        elif lay == 1:
            text = layout_prose(seed, i, tag, model, events)
        else:
            text = layout_packet(seed, i, tag, model, events)
        key = " ".join(text.lower().split())
        assert key not in seen
        seen.add(key)
        row = {
            "id": f"d-s{seed}-t1312-{i:02d}",
            "sample_no": 1312,
            "input": text,
            "facts": {"equipment": {"asset_tag": tag, "model": model}, "events": events},
        }
        print(json.dumps(row))


main()
