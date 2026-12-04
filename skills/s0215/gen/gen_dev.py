import argparse
import hashlib
import json

FIRST = ["Harbor", "Quillon", "Maple", "Cedar", "Brightwater", "Ironwood", "Salt Creek", "Northgate",
         "Lantern", "Pinecrest", "Riverbend", "Copperfield", "Alder", "Summit", "Willow", "Stonebridge",
         "Redfern", "Oakhurst", "Tidewater", "Fairview", "Granite", "Juniper", "Marlow", "Thornbury"]
SECOND = ["Supply", "Foods", "Goods", "Trading", "Fabrication", "Metalworks", "Provisions", "Textiles",
          "Hardware", "Brewing", "Mercantile", "Distribution", "Packaging", "Mills"]
SUFFIX = ["Co", "LLC", "Inc", "Ltd", "Co", "LLC"]
REGION = ["Regional", "Metro", "Tri-County", "Lakeshore", "Valley", "Harborview", "Northern District", "Municipal"]
KIND = ["Licensing Schedule", "License Fee Schedule", "Business License Fees"]
COUNTY = ["Dunmore", "Eastvale", "Kerrin", "Oldham Bay", "Pellham", "Searcy"]
OFFICE = ["front", "north", "east", "second-floor", "annex"]
CUES_CAT = {
    "retail": ["retail", "storefront"],
    "wholesale": ["wholesale", "distributor"],
    "manufacturing": ["manufacturing", "factory", "plant"],
}
CUES_LATE = {"yes": ["filed late", "late filing"], "no": ["filed on time", "on time"]}
SURCH = {
    "retail": [0, 2, 5, 7.5],
    "wholesale": [5, 8, 10, 12.5],
    "manufacturing": [10, 12, 15, 18],
}
BASES = [75, 95, 120, 150, 185, 200, 225, 250, 300, 1000, 1200, 1250, 187.5, 112.5, 2400]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(lst, seed, n, tag):
    return lst[H(seed, n, tag) % len(lst)]


def num_str(x, comma):
    if isinstance(x, float) and x != int(x):
        s = f"{x:,.2f}" if comma else f"{x:.2f}"
        return s
    x = int(x)
    return f"{x:,}" if comma else str(x)


def pct_str(p, style):
    s = str(int(p)) if p == int(p) else str(p)
    return s + "%" if style == 0 else s + " percent"


def late_clause(late, cue, k):
    if late == "yes":
        if cue == "filed late":
            opts = ["the application was filed late", "it was filed late"]
        else:
            opts = ["the clerk marked it a late filing", "this counts as a late filing"]
    else:
        if cue == "filed on time":
            opts = ["it was filed on time", "the application was filed on time"]
        else:
            opts = ["it arrived on time", "the clerk marked it on time"]
    return opts[k % len(opts)]


def make(seed, n):
    layout = (n + seed) % 3
    k = 2 + H(seed, n, "k") % 5
    name = f"{pick(REGION, seed, n, 'rg')} {pick(KIND, seed, n, 'kd')} {2024 + H(seed, n, 'yr') % 4}"
    base = pick(BASES, seed, n, "base")
    comma = H(seed, n, "comma") % 2 == 0
    bs = num_str(base, comma)
    bstyle = H(seed, n, "bst") % 3
    base_txt = [f"${bs}", f"{bs} dollars", f"USD {bs}"][bstyle]
    sur_map = {c: pick(SURCH[c], seed, n, "sm" + c) for c in SURCH}
    pstyle = H(seed, n, "ps") % 2
    s0 = H(seed, n, "f0")
    s1 = H(seed, n, "f1")
    cats = list(SURCH.keys())
    apps = []
    for i in range(k):
        a = f"{FIRST[(s0 + i * 5) % len(FIRST)]} {SECOND[(s1 + i * 3) % len(SECOND)]} {SUFFIX[H(seed, n, 'sf' + str(i)) % len(SUFFIX)]}"
        cat = cats[H(seed, n, "c" + str(i)) % 3]
        late = "yes" if H(seed, n, "l" + str(i)) % 3 == 0 else "no"
        if k >= 3 and i == 0 and n % 2 == 0:
            late = "yes"
        if k >= 3 and i == 1 and n % 3 != 0:
            late = "no"
        apps.append({
            "applicant": a,
            "category": cat,
            "surcharge_percent": sur_map[cat],
            "late": late,
            "cat_cue": pick(CUES_CAT[cat], seed, n, "cc" + str(i)),
            "late_cue": pick(CUES_LATE[late], seed, n, "lc" + str(i)),
            "ref": f"A-{100 + H(seed, n, 'rf' + str(i)) % 900}",
            "date": f"{1 + H(seed, n, 'dd' + str(i)) % 28} {MONTHS[H(seed, n, 'mm' + str(i)) % 12]}",
        })
    base_label = pick(["base fee", "standard filing fee", "flat fee"], seed, n, "bl")
    sur_label = pick(["surcharge", "category add-on"], seed, n, "sl")
    if layout == 0:
        text = table_layout(seed, n, name, base_label, base_txt, sur_label, apps, pstyle)
    elif layout == 1:
        text = prose_layout(seed, n, name, base_label, base_txt, sur_label, apps, pstyle)
    else:
        text = packet_layout(seed, n, name, base_label, base_txt, sur_label, apps, pstyle)
    facts_apps = []
    for a in apps:
        p = a["surcharge_percent"]
        p = int(p) if p == int(p) else p
        facts_apps.append({"applicant": a["applicant"], "category": a["category"],
                           "surcharge_percent": p, "late": a["late"]})
    facts = {"schedule_name": name, "base_fee": base, "applications": facts_apps}
    return {"id": f"d-s{seed}-t215-{n:02d}", "sample_no": 215, "input": text, "facts": facts}


def table_layout(seed, n, name, base_label, base_txt, sur_label, apps, pstyle):
    head = pick([f"FEE SCHEDULE: {name}", f"{name} (effective 1 Jan, counter copy)",
                 f'Counter sheet for "{name}"'], seed, n, "hd")
    intro = (f"The {base_label} is {base_txt} per application; the category {sur_label} is added on top as a "
             f"percent of that fee, and overdue filings pick up the penalty in the licensing rules.")
    cols = {
        "ref": pick(["App no.", "Ref"], seed, n, "h1"),
        "app": pick(["Applicant", "Business"], seed, n, "h2"),
        "cls": pick(["Category", "Class", "Type"], seed, n, "h3"),
        "sur": sur_label.capitalize() if H(seed, n, "h4") % 2 else "Surch.",
        "st": pick(["Filing", "Status"], seed, n, "h5"),
        "cty": "County",
        "term": "Term",
    }
    keys = sorted(cols.keys(), key=lambda c: H(seed, n, "ord" + c))
    # always keep at least the five fact-bearing columns
    drop = [c for c in ("cty", "term") if H(seed, n, "dr" + c) % 3 == 0]
    keys = [c for c in keys if c not in drop]
    lines = [head, intro, "", "| " + " | ".join(cols[c] for c in keys) + " |"]
    for i, a in enumerate(apps):
        cell = {
            "ref": a["ref"],
            "app": a["applicant"],
            "cls": a["cat_cue"],
            "sur": pct_str(a["surcharge_percent"], pstyle),
            "st": a["late_cue"],
            "cty": pick(COUNTY, seed, n, "ct" + str(i)),
            "term": f"{1 + H(seed, n, 'tm' + str(i)) % 3} yr",
        }
        lines.append("| " + " | ".join(cell[c] for c in keys) + " |")
    lines.append("")
    lines.append("Cashier: please post the amount due for each line and the batch total.")
    return "\n".join(lines)


def prose_layout(seed, n, name, base_label, base_txt, sur_label, apps, pstyle):
    intro = (f"The {name} sets a {base_label} of {base_txt} for every application, with the category {sur_label} "
             f"added as a percent of that fee and an extra penalty for overdue filings.")
    sents = []
    for i, a in enumerate(apps):
        sur = pct_str(a["surcharge_percent"], pstyle)
        lc = late_clause(a["late"], a["late_cue"], H(seed, n, "lk" + str(i)))
        t = H(seed, n, "t" + str(i)) % 3
        if i == 0 and t == 1 and H(seed, n, "first") % 2 == 0:
            t = 0
        A = a["applicant"]
        c = a["cat_cue"]
        if t == 0:
            s = f"{A} applied for a {c} license with a {sur_label} of {sur}; {lc}."
        elif t == 1:
            s = f"The {c} application from {A} carries a {sur} {sur_label}, and {lc}."
        else:
            s = f"For {A}, category {c} with a {sur} {sur_label}, {lc}."
        sents.append(s)
    closing = "Please work out what to collect from each applicant and the total for the day."
    if H(seed, n, "pos") % 2 == 0:
        parts = [intro] + sents + [closing]
    else:
        parts = [sents[0], intro] + sents[1:] + [closing]
    return " ".join(parts)


def packet_layout(seed, n, name, base_label, base_txt, sur_label, apps, pstyle):
    lines = ["=== Document 1: fee schedule ===",
             f"Heading: {name}. Every application pays a {base_label} of {base_txt}; the category {sur_label} "
             f"is a percent of that fee, and overdue filings are charged a penalty under the licensing rules."]
    for i, a in enumerate(apps):
        sur = pct_str(a["surcharge_percent"], pstyle)
        lc = late_clause(a["late"], a["late_cue"], H(seed, n, "lk" + str(i)))
        office = pick(OFFICE, seed, n, "of" + str(i))
        lines.append("")
        lines.append(f"=== Intake slip {i + 1} ===")
        if H(seed, n, "sl" + str(i)) % 2 == 0:
            lines.append(f"Received {a['date']} at the {office} counter as {a['ref']}. {a['applicant']} is requesting a "
                         f"{a['cat_cue']} license; the slip shows a {sur_label} of {sur}. Clerk note: {lc}.")
        else:
            lines.append(f"Slip {a['ref']}, taken {a['date']} ({office} counter). Clerk note: {lc}. Licensee is "
                         f"{a['applicant']}, class {a['cat_cue']}, {sur_label} {sur}.")
    lines.append("")
    lines.append("=== Memo ===")
    lines.append("Cashier: work out the fee due on each slip and the total to collect.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seen = set()
    for n in range(args.per_task):
        row = make(args.seed, n)
        key = " ".join(row["input"].lower().split())
        bump = 0
        while key in seen:
            bump += 1
            row = make(args.seed + 1000 * bump, n)
            row["id"] = f"d-s{args.seed}-t215-{n:02d}"
            key = " ".join(row["input"].lower().split())
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
