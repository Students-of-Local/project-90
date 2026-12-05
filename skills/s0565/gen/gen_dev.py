import argparse
import hashlib
import json
import datetime
from decimal import Decimal


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(lst, seed, n, tag):
    return lst[h(seed, n, tag) % len(lst)]


PAIRS = [
    ("Glucose", "mmol/L", 1, [56, 61, 70]),
    ("Potassium", "mmol/L", 1, [50, 52, 55]),
    ("Sodium", "mmol/L", 0, [145, 146, 150]),
    ("Total protein", "mg/L", 0, [80, 85, 90]),
    ("Albumin", "mg/L", 0, [50, 55, 60]),
    ("Creatinine", "mg/L", 1, [12, 13, 15]),
    ("Bilirubin", "mg/L", 1, [12, 15, 20]),
    ("Alkaline phosphatase", "U/L", 0, [120, 130, 147]),
    ("Alanine aminotransferase", "U/L", 0, [40, 45, 56]),
    ("Lactate dehydrogenase", "U/L", 0, [220, 250, 280]),
    ("Ferritin", "ng/mL", 0, [200, 250, 300]),
    ("Interleukin-6", "ng/mL", 1, [70, 100]),
    ("Penicillin G", "ug/mL", 0, [16, 32, 64]),
    ("Gentamicin", "ug/mL", 1, [100, 120]),
    ("Hematocrit", "%", 1, [450, 480, 520]),
    ("Hemoglobin A1c", "%", 1, [57, 60]),
    ("Reticulocytes", "%", 1, [20, 25]),
    ("Neutrophil count", "cells/uL", 0, [7500, 8000, 7000]),
    ("Lymphocyte count", "cells/uL", 0, [4000, 4800]),
    ("Platelet count", "cells/uL", 0, [350000, 450000]),
]

CUES = {
    "mg/L": ["mg/L", "mg per L"],
    "ug/mL": ["ug/mL", "\u00b5g/mL"],
    "ng/mL": ["ng/mL"],
    "%": ["%", "percent"],
    "cells/uL": ["cells/uL", "cells/\u00b5L"],
    "U/L": ["U/L"],
    "mmol/L": ["mmol/L"],
}

TECHS = ["R. Okafor", "L. Brandt", "M. Tanaka", "J. Alvarez", "P. Novak", "S. Haldane", "D. Mirza"]
INSTS = ["Analyzer A2", "Plate reader PR3", "Chem station CS7", "Analyzer B1", "Bench unit BU4"]
PREFIXES = ["SMP", "SMP", "SMP", "BIO", "SPL", "LQ"]


def fmt(i, d, comma):
    dec = Decimal(i).scaleb(-d).normalize()
    s = format(dec, 'f')
    if comma:
        ip, _, fp = s.partition('.')
        if len(ip) >= 4:
            ip = f"{int(ip):,}"
        s = ip + ('.' + fp if fp else '')
    return s


def num_fact(i, d):
    plain = fmt(i, d, False)
    return float(plain) if '.' in plain else int(plain)


def numtext(s, cue, bit):
    if cue == "%":
        return s + ("%" if bit else " %")
    return s + " " + cue


def build(seed, n, salt=0):
    t = f"{n}x{salt}"
    an, unit, d, refs = PAIRS[h(seed, t, 'pair') % len(PAIRS)]
    ref_i = refs[h(seed, t, 'ref') % len(refs)]
    kind = (n + seed) % 3
    frac = 6 + h(seed, t, 'frac') % 30
    delta = max(1, ref_i * frac // 100)
    if kind == 0:
        v = ref_i - delta
        if v <= 0:
            v = max(1, ref_i // 2)
    elif kind == 1:
        v = ref_i
    else:
        v = ref_i + delta
    cv = h(seed, t, 'cv') % 2 == 0
    cr = h(seed, t, 'cr') % 2 == 0
    vs = fmt(v, d, cv)
    rs = fmt(ref_i, d, cr)
    cue = pick(CUES[unit], seed, t, 'cue')
    bit = h(seed, t, 'bit') % 2 == 0
    valu = numtext(vs, cue, bit)
    refu = numtext(rs, cue, bit)

    sid = "%s-%d" % (pick(PREFIXES, seed, t, 'pre'), 10000 + h(seed, t, 'sid') % 89999)
    date = datetime.date(2025, 1, 6) + datetime.timedelta(days=h(seed, t, 'date') % 540)
    rec = date + datetime.timedelta(days=1 + h(seed, t, 'rec') % 2)
    tech = pick(TECHS, seed, t, 'tech')
    inst = pick(INSTS, seed, t, 'inst')
    letters = "ABCDEFGH"
    run = "RN%04d" % (h(seed, t, 'run') % 10000)
    well = "%s%02d" % (letters[h(seed, t, 'wl') % 8], 1 + h(seed, t, 'wn') % 12)
    lot = "L%03d%s" % (h(seed, t, 'lot') % 1000, letters[h(seed, t, 'lotl') % 8])
    rack = "%s%d" % (letters[h(seed, t, 'rk') % 8], 1 + h(seed, t, 'rkn') % 9)
    tube = "T%05d" % (h(seed, t, 'tube') % 100000)
    site = "Site %s" % letters[h(seed, t, 'site') % 8]
    rp = pick(["upper reference limit", "reference maximum", "maximum", "limit", "ceiling", "cap"], seed, t, 'rp')
    c = dict(sid=sid, date=date.isoformat(), rec=rec.isoformat(), analyte=an, valu=valu,
             refu=refu, tech=tech, inst=inst, run=run, well=well, lot=lot, rack=rack,
             tube=tube, site=site, rp=rp)

    layout = (n + (n + seed) // 3) % 3
    var = h(seed, t, 'var')
    if layout == 0:
        text = table_layout(seed, t, c, vs, rs, cue, unit)
    elif layout == 1:
        text = prose_layout(c, var)
    else:
        text = packet_layout(seed, t, c, var)

    facts = {
        "sample_id": sid,
        "collection_date": date.isoformat(),
        "analyte": an,
        "value": num_fact(v, d),
        "unit": unit,
        "reference_max": num_fact(ref_i, d),
    }
    return text, facts


def table_layout(seed, t, c, vs, rs, cue, unit):
    lab_sid = pick(["Sample ID", "Smpl ID"], seed, t, 'l1')
    lab_date = pick(["Collected", "Collection date", "Coll. date", "Date collected"], seed, t, 'l2')
    lab_an = pick(["Analyte", "Analyte name", "Analyte"], seed, t, 'l3')
    lab_val = pick(["Result", "Value", "Reading", "Conc."], seed, t, 'l4')
    lab_unit = pick(["Unit", "Units"], seed, t, 'l5')
    lab_ref = pick(["Ref max", "Upper ref limit", "ULN", "Reference maximum"], seed, t, 'l6')
    cols = [
        ("sid", lab_sid, c['sid']),
        ("date", lab_date, c['date']),
        ("an", lab_an, c['analyte']),
        ("val", lab_val, vs),
        ("unit", lab_unit, cue),
        ("ref", lab_ref, rs),
    ]
    extras = [
        ("x1", "Well", c['well']),
        ("x2", "Tech", c['tech']),
        ("x3", "Run", c['run']),
        ("x4", "Lot", c['lot']),
        ("x5", "Rec'd", c['rec']),
        ("x6", "Rack", c['rack']),
    ]
    extras.sort(key=lambda e: h(seed, t, e[0]))
    k = 2 + h(seed, t, 'nx') % 3
    cols = cols + extras[:k]
    cols.sort(key=lambda e: h(seed, t, 'o' + e[0]))
    title = pick(["Core Lab LIMS export", "Sample log extract", "Assay results register"], seed, t, 'title')
    sub = pick(["Exported by %s from %s" % (c['tech'], c['inst']),
                "Bench sheet, instrument %s, keyed by %s" % (c['inst'], c['tech']),
                "Batch printout for database entry"], seed, t, 'sub')
    note = pick(["Note: no hemolysis observed; sample held at rack %s." % c['rack'],
                 "Entered by hand from the bench sheet; verify before release.",
                 "Remarks: tube capped and sealed, chain of custody complete.",
                 "Pending entry into the lab database."], seed, t, 'note')
    head = "| " + " | ".join(x[1] for x in cols) + " |"
    row = "| " + " | ".join(x[2] for x in cols) + " |"
    return "%s\n%s\n\n%s\n%s\n\n%s" % (title, sub, head, row, note)


def prose_layout(c, var):
    k = var % 4
    if k == 0:
        return ("%(sid)s (sample ID) was collected on %(date)s and logged by %(tech)s on %(inst)s. "
                "The %(analyte)s result came back at %(valu)s, against the %(rp)s of %(refu)s on the assay sheet. "
                "Please key it into the database.") % c
    if k == 1:
        return ("Bench note from %(tech)s: the %(analyte)s run (%(run)s) on sample ID %(sid)s read %(valu)s. "
                "Specimen was collected %(date)s, received %(rec)s, stored in rack %(rack)s. "
                "The %(rp)s for this analyte is %(refu)s per the sheet.") % c
    if k == 2:
        return ("Please enter the following into the lab database. Sample ID %(sid)s, drawn %(date)s "
                "(received %(rec)s); analyte %(analyte)s; measured %(valu)s, with the %(rp)s on the reference "
                "card at %(refu)s. Run %(run)s on %(inst)s, tech %(tech)s.") % c
    return ("%(sid)s is the Sample ID on tube %(tube)s, collected %(date)s. %(tech)s ran it on %(inst)s: "
            "%(analyte)s = %(valu)s; the %(rp)s on the reference range sheet is %(refu)s, lot %(lot)s.") % c


def packet_layout(seed, t, c, var):
    if var % 2 == 0:
        d1 = ("COLLECTION SLIP - Sample ID %(sid)s, collected %(date)s by %(tech)s at %(site)s; "
              "received %(rec)s.") % c
    else:
        d1 = ("%(sid)s (sample ID) collected %(date)s by %(tech)s, %(site)s, tube %(tube)s, "
              "received %(rec)s.") % c
    if (var // 2) % 2 == 0:
        d2 = ("INSTRUMENT PRINTOUT - run %(run)s on %(inst)s: Analyte %(analyte)s, result %(valu)s, "
              "well %(well)s.") % c
    else:
        d2 = ("%(analyte)s assay, run %(run)s on %(inst)s (%(tech)s): result %(valu)s, "
              "well %(well)s.") % c
    if (var // 4) % 2 == 0:
        d3 = ("REFERENCE SHEET - %(analyte)s %(rp)s %(refu)s (lot %(lot)s), review before release.") % c
    else:
        d3 = ("Reference card, lot %(lot)s: for %(analyte)s the %(rp)s is %(refu)s; flag anything beyond it.") % c
    docs = [("a", d1), ("b", d2), ("c", d3)]
    docs.sort(key=lambda e: h(seed, t, 'p' + e[0]))
    return "\n\n---\n\n".join(x[1] for x in docs)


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
        row = {"id": "d-s%d-t565-%02d" % (a.seed, n), "sample_no": 565,
               "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
