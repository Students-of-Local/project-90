import argparse
import hashlib
import json

TYPES = ["demolition", "cleanup", "remediation", "construction"]
CUES = {
    "demolition": ["demolition", "demolish"],
    "cleanup": ["cleanup", "clean-up"],
    "remediation": ["remediation", "remediate"],
    "construction": ["construction", "build"],
}
VERBS = {"demolish", "remediate", "build"}
VERBOBJ = {
    "demolish": "the existing structures",
    "remediate": "the impacted soil and groundwater",
    "build": "the new facility",
}
SCOPE = {
    "demolition": ["Remove two-story brick warehouse and slab", "Cap utilities and abandon sewer lateral",
                   "Haul debris to licensed facility", "Take down boiler house and stack"],
    "cleanup": ["Remove drums and surface debris", "Wash loading dock and yard",
                "Dispose of stockpiled waste tires", "Clear overgrown lots and dumped material"],
    "remediation": ["Excavate petroleum-impacted soil", "Install groundwater monitoring wells",
                    "Operate vapor extraction unit", "Place clean backfill and verification sampling"],
    "construction": ["Pour new foundation and slab", "Erect steel frame warehouse",
                     "Install storm drain and paving", "Set utility connections and fencing"],
}
FIRST = ["Quillon", "Harlow", "Marlow", "Tenby", "Corvin", "Ashgrove", "Brenner", "Kestrel", "Dunmore",
         "Pellam", "Orrin", "Vesper", "Lowell", "Garrick"]
SECOND = ["Yard", "Works", "Mill", "Terminal", "Depot", "Flats", "Cannery", "Foundry", "Wharf", "Plant"]
APPPRE = ["Northgate", "Pinecrest", "Redwater", "Lanthorn", "Bexley", "Sandover", "Calloway", "Fenwick",
          "Harbor", "Tidewell", "Ironvale", "Maple Ridge"]
APPSUF = ["Supply Co", "Holdings LLC", "Partners LP", "Development Inc", "Industrial Group", "Land Trust",
          "Properties LLC", "Realty Corp"]
FEES = ["Plan review", "Inspection", "Application filing", "Air quality monitoring", "Stormwater plan review",
        "Asbestos survey review", "Soil disposal manifest", "Technical review", "Records search", "Public notice",
        "Erosion control review", "Re-inspection", "Expedite surcharge", "Groundwater well permit",
        "Traffic control plan", "Hazmat handling review"]
AGENCIES = ["County Environmental Permitting Office", "City Permit Center", "Regional Land Reuse Authority",
            "State Site Redevelopment Bureau"]
SITE_L = ["Site", "Property", "Project site", "Facility name"]
APP_L = ["Applicant", "Permittee", "Filed by", "Applicant of record"]
AREA_L = ["Affected area", "Disturbed area", "Work area", "Footprint of affected area"]
TYPE_L = ["Permit type", "Permit class", "Application for", "Type of permit"]
FEE_L = ["Fee schedule", "Permit fees", "Fees assessed", "Agency fee invoice"]
UNITS = ["sq ft", "square feet", "SF", "sqft"]
NOTES = ["Phase I environmental report is on file.", "Owner consent letter attached.",
         "Pre-application meeting held with agency staff.", "Utility locate request submitted.",
         "Neighbor notice mailed to adjoining parcels.", "Site plan stamped by licensed engineer."]


def H(seed, n, tag, mod):
    d = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()
    return int.from_bytes(d[:8], "big") % mod


def art(w):
    return "an" if w[0] in "aeiou" else "a"


def clause(c):
    if c in VERBS:
        return f"a permit application to {c} {VERBOBJ[c]}"
    return f"{art(c)} {c} permit application"


def build(seed, n):
    g = lambda tag, mod: H(seed, n, tag, mod)
    t = TYPES[(n + 2 * seed) % 4]
    layout = (n + seed) % 3
    site = FIRST[g("sf", len(FIRST))] + " " + SECOND[g("ss", len(SECOND))]
    app = APPPRE[g("ap", len(APPPRE))] + " " + APPSUF[g("as", len(APPSUF))]
    comma = g("comma", 2) == 1
    dollar = g("dol", 2) == 1
    tier = g("mag", 3)
    if tier == 0:
        area = 800 + g("area", 2200)
    elif tier == 1:
        area = 3000 + g("area", 47000)
    else:
        area = 50000 + g("area", 450000)
    if g("rnd", 2):
        area = area // 10 * 10
    k = 2 + g("k", 5)
    if (seed * 10 + n) % 15 == 7:
        k = 0
    order = sorted(range(len(FEES)), key=lambda i: g(f"fee{i}", 10 ** 6))[:k]
    fees = []
    for i in order:
        base = 40 + g(f"amt{i}", 4400)
        cents = [0, 0, 0, 50, 25, 75][g(f"c{i}", 6)]
        fees.append((FEES[i], float(base) + cents / 100.0))
    anyfrac = any(a != int(a) for _, a in fees)
    dec = anyfrac or g("dec", 2) == 1

    def money(a, bare=False):
        if a == int(a) and not dec:
            s = f"{int(a):,}" if comma else str(int(a))
        else:
            s = f"{a:,.2f}" if comma else f"{a:.2f}"
        if dollar:
            return "$" + s
        return s if bare else s + " USD"

    area_s = f"{area:,}" if comma else str(area)
    unit = UNITS[g("unit", 4)]
    if layout == 0:
        nouns = [x for x in CUES[t] if x not in VERBS]
        c = nouns[g("cue", len(nouns))]
    else:
        c = CUES[t][g("cue", 2)]
    cl = clause(c)
    agency = AGENCIES[g("ag", len(AGENCIES))]
    ref = f"BF-{seed}{n:02d}{g('ref', 900) + 100}"
    date = f"2025-{g('mo', 12) + 1:02d}-{g('dy', 28) + 1:02d}"
    start = f"2025-{g('mo2', 12) + 1:02d}-{g('dy2', 28) + 1:02d}"
    sc_idx = sorted(range(4), key=lambda i: g(f"sc{i}", 10 ** 6))[:2 + g("nsc", 2)]
    scope = [SCOPE[t][i] for i in sc_idx]
    note = NOTES[g("note", len(NOTES))]
    est_val = (20 + g("est", 2480)) * 1000
    est_s = f"{est_val:,}" if comma else str(est_val)
    est_txt = ("$" + est_s) if dollar else est_s + " USD"
    has_est = g("hest", 2) == 0
    sl, al, arl, tl, fl = (SITE_L[g("sl", 4)], APP_L[g("al", 4)], AREA_L[g("arl", 4)],
                           TYPE_L[g("tl", 4)], FEE_L[g("fl", 4)])
    v = g("var", 3)

    if layout == 0:
        if v != 2:
            hdr = [f"{agency} - PERMIT INTAKE RECORD", f"Ref: {ref}    Received: {date}"]
            f1 = [f"{sl}: {site}", f"{al}: {app}"]
            if g("ord", 2):
                f1.reverse()
            f1 += [f"{tl}: {c}", f"{arl}: {area_s} {unit}"]
            body = ["Scope of work:"] + [f"  - {s}" for s in scope]
            fee = [f"{fl}:", "  No | Description | Amount" + ("" if dollar else " (USD)")]
            if fees:
                for i, (d, a) in enumerate(fees):
                    fee.append(f"  {i + 1} | {d} | {money(a, True)}")
            else:
                fee.append("  (no fee lines posted)")
            lines = hdr + f1 + body + fee
            if has_est:
                lines.append(f"Contractor estimate (not a permit fee): {est_txt}")
            lines.append(f"Proposed start: {start}")
            lines.append(f"Notes: {note}")
        else:
            lines = [f"INTAKE REGISTER ({agency}) - ref {ref}, received {date}",
                     "Applicant | Site | Class | Area | Status",
                     f"{app} | {site} | {c} | {area_s} {unit} | pending review",
                     "Scope: " + "; ".join(scope),
                     f"-- {fl} --",
                     "Description | Amount" + ("" if dollar else " (USD)")]
            if fees:
                for d, a in fees:
                    lines.append(f"{d} | {money(a, True)}")
            else:
                lines.append("none posted | -")
            if has_est:
                lines.append(f"Contractor estimate (not a permit fee): {est_txt}")
            lines.append(f"Notes: {note}")
        text = "\n".join(lines)
    elif layout == 1:
        if fees:
            fp = "; ".join(f"{d} at {money(a)}" for d, a in fees)
        else:
            fp = "no fee lines assessed yet"
        scp = "The scope covers: " + "; ".join(s.lower() if False else s for s in scope) + "."
        esp = f" The contractor estimate for the work is {est_txt}, which is not a permit fee." if has_est else ""
        tail = f" Reference {ref}, received {date}. {note}"
        if v == 0:
            text = (f"{app} has filed {cl} at {site}. {scp} The {arl.lower()} measures {area_s} {unit}, "
                    f"and the agency fee schedule shows {fp}.{esp}{tail}")
        elif v == 1:
            text = (f"Following the pre-application meeting on {date}, {app} confirmed it will file {cl} at {site}. "
                    f"{scp} The {arl.lower()} is {area_s} {unit}. On the fee side, the agency shows {fp}.{esp} "
                    f"Reference {ref}. {note}")
        else:
            text = (f"{site} has a {arl.lower()} of {area_s} {unit}. {app} is the applicant, and it is preparing {cl}. "
                    f"{scp} The agency fee schedule shows {fp}.{esp} Reference {ref}, target start {start}. {note}")
    else:
        cover = ("COVER LETTER", [f"To: {agency}", f"From: {app}", f"Re: {cl} at {site}", f"Date: {date}",
                                  "Please find the enclosed documents for review. " + note])
        sd = [f"{sl} name: {site}", f"{arl}: {area_s} {unit}", "Scope: " + "; ".join(scope),
              f"Planned start: {start}"]
        if has_est:
            sd.append(f"Contractor estimate (not a permit fee): {est_txt}")
        site_doc = ("SITE DATA SHEET", sd)
        fl_lines = [f"Invoice ref {ref}, issued {date}"]
        if fees:
            for d, a in fees:
                fl_lines.append(f"{d}: {money(a)}")
        else:
            fl_lines.append("No fee lines posted.")
        fee_doc = (f"{fl.upper()}", fl_lines)
        docs = [cover, site_doc, fee_doc]
        r = g("rot", 3)
        docs = docs[r:] + docs[:r]
        parts = []
        for i, (ttl, bl) in enumerate(docs):
            parts.append(f"[{i + 1}] {ttl}\n" + "\n".join(bl))
        text = "\n\n".join(parts)

    facts = {
        "project": {"site_name": site, "applicant": app},
        "permit_type": t,
        "fee_items": [{"description": d, "amount_usd": a} for d, a in fees],
        "area_sqft": area,
    }
    return {"id": f"d-s{seed}-t76-{n:02d}", "sample_no": 76, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n)))


if __name__ == "__main__":
    main()
