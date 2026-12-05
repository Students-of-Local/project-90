import argparse
import hashlib
import json
import sys

DOMS = ["soiling", "temperature", "wiring", "mismatch", "none"]
CUES = {
    "soiling": ["soiling loss", "soiling"],
    "temperature": ["temperature loss", "thermal loss"],
    "wiring": ["wiring loss", "DC wiring"],
    "mismatch": ["module mismatch", "mismatch loss"],
    "none": ["no dominant loss"],
}
LAB = {
    "dc": ["DC capacity", "installed DC capacity", "array nameplate (DC)", "DC array size"],
    "ac": ["inverter AC rating", "AC rating of the inverters", "inverter rated AC output", "total inverter AC capacity"],
    "gti": ["annual plane-of-array irradiation", "annual POA irradiation", "annual GTI", "yearly in-plane insolation"],
    "eff": ["inverter efficiency", "weighted inverter efficiency", "inverter conversion efficiency", "inverter eff."],
    "s": ["dirt and dust deposition", "glass dirt accumulation", "dust deposition"],
    "t": ["cell temperature derate", "high-temperature power derate", "temp. coefficient derate"],
    "w": ["DC cable ohmic drop", "string cabling drop", "ohmic cable drop"],
    "m": ["string mismatch", "electrical mismatch", "current mismatch across strings"],
}
FIRST = ["Cedar", "Willow", "Granite", "Harbor", "Juniper", "Amber", "Falcon", "Meadow", "Summit", "Copper", "Birch", "Lantern", "Osprey", "Prairie", "Saffron", "Tamarack"]
SECOND = ["Ridge", "Point", "Hollow", "Flats", "Crossing", "Bluff", "Terrace", "Run", "Field", "Bend", "Gate", "Mill"]
SUFFIX = ["Array", "Plant", "Solar Farm", "Rooftop System", "PV Array", "Power Plant"]
CITIES = ["Marlow Basin", "Tessa Flats", "Orrin Valley", "Calder Mesa", "Bexley Heights", "Norwick Plain", "Sable Creek", "Drumlin Ridge", "Halvar Springs", "Quill Harbor"]
MOUNTS = ["ground-mounted", "rooftop", "carport", "fixed-tilt"]
SOURCES = ["datasheet", "site survey", "design basis", "EPC schedule"]
CLOSERS = [
    "Please run the hourly simulation and report annual AC energy, performance ratio and specific yield.",
    "Request: model the plant and give the annual AC energy, PR and specific yield.",
    "",
    "Simulate one typical year and report the energy yield figures.",
]


def hv(seed, n, tag, mod):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(h[:12], 16) % mod


def fnum(x, comma):
    x = round(x, 3)
    if x == int(x):
        v = int(x)
        return f"{v:,}" if comma else str(v)
    s = repr(x)
    if comma and x >= 1000:
        a, b = s.split(".")
        return f"{int(a):,}.{b}"
    return s


def build(seed, n):
    g = lambda tag, mod: hv(seed, n, tag, mod)
    idx = seed * 10 + n
    dom = DOMS[idx % 5]
    layout = idx % 3
    comma = g("comma", 2) == 1
    cls = g("cls", 10)
    if cls < 3:
        nm = 12 + g("nm", 30)
        step = 0.5
    elif cls < 8:
        nm = 150 + g("nm", 1400)
        step = 5
    else:
        nm = 4000 + g("nm", 22000)
        step = 50
    wp = 400 + 5 * g("wp", 41)
    dc = round(nm * wp / 1000.0, 3)
    ratio = 1.0 + g("r", 46) / 100.0
    ac = max(step, round((dc / ratio) / step) * step)
    ac = round(ac, 1)
    gti = round((11000 + g("gti", 12001)) / 10.0, 1)
    keys = ["s", "t", "w", "m"]
    domkey = {"soiling": "s", "temperature": "t", "wiring": "w", "mismatch": "m"}.get(dom)
    loss = {}
    if dom == "none":
        base = (15 + g("nb", 16)) / 10.0
        for k in keys:
            loss[k] = round(base + g("nl" + k, 5) / 10.0, 1)
    else:
        D = (45 + g("D", 51)) / 10.0
        hi = max(0.5, D * 0.45)
        for k in keys:
            if k == domkey:
                loss[k] = round(D, 1)
            else:
                loss[k] = round(0.4 + (hi - 0.4) * g("l" + k, 101) / 100.0, 1)
    eff = round((955 + g("eff", 36)) / 10.0, 1)
    cue = CUES[dom][g("cue", len(CUES[dom]))]
    name = FIRST[g("n1", len(FIRST))] + " " + SECOND[g("n2", len(SECOND))] + " " + SUFFIX[g("n3", len(SUFFIX))]
    city = CITIES[g("city", len(CITIES))]
    ref = "PVS-" + str(1000 + g("ref", 9000))
    tilt = 8 + g("tilt", 28)
    az = [180, 180, 170, 190, 90, 270][g("az", 6)]
    lat = round(22 + g("lat", 280) / 10.0, 1)
    mount = MOUNTS[g("mount", len(MOUNTS))]
    L = {k: LAB[k][g("lab" + k, len(LAB[k]))] for k in LAB}

    def P(key, val):
        t = fnum(val, False)
        return t + ("%" if g("pm" + key, 2) == 0 else " percent")

    dcs = fnum(dc, comma)
    acs = fnum(ac, comma)
    gtis = fnum(gti, comma)
    effs = P("eff", eff)
    ls = {k: P(k, loss[k]) for k in keys}
    nms = fnum(nm, comma)
    name_first = g("nf", 2) == 0
    closer = CLOSERS[g("closer", len(CLOSERS))]
    src = lambda tag: SOURCES[g("src" + tag, len(SOURCES))]

    def order(items, tag):
        return [it for _, it in sorted(((g(tag + str(i), 100000), it) for i, it in enumerate(items)), key=lambda p: p[0])]

    if layout == 0:
        if name_first:
            title = f"{name} - PV energy yield model input sheet (ref {ref})"
        else:
            title = f"PV ENERGY YIELD MODEL - INPUT SHEET, ref {ref}"
        merged = g("merge", 2) == 1

        def row(item, val, unit, note):
            if merged:
                v = (val + " " + unit).strip()
                return f"| {item} | {v} | {note} |"
            return f"| {item} | {val} | {unit} | {note} |"

        rows = [
            row("Plant / system name", name, "", "as per EPC contract"),
            row("Site", city, "", f"lat {lat} N"),
            row(L["dc"], dcs, "kWp", f"{nms} modules x {wp} Wp"),
            row(L["ac"], acs, "kW", "string inverters, 3-phase"),
            row(L["gti"], gtis, "kWh/m2", f"tilt {tilt} deg, azimuth {az} deg"),
            row(L["eff"], effs, "", "weighted, from datasheet"),
            row(L["s"], ls["s"], "", "annual energy basis"),
            row(L["t"], ls["t"], "", "hourly cell model"),
            row(L["w"], ls["w"], "", "at STC current"),
            row(L["m"], ls["m"], "", "design allowance"),
            row("Loss review finding", cue, "", "design review"),
            row("Albedo", "0.2", "", "default ground"),
            row("Mounting", mount, "", f"project {ref}"),
            row("Weather file", f"TMY-{city.split()[0]}-v{1 + g('wv', 4)}", "", "hourly series"),
        ]
        rows = order(rows, "ord")
        hdr = "| Item | Value | Note |" if merged else "| Item | Value | Unit | Note |"
        text = title + "\n" + hdr + "\n" + "\n".join(rows)
        if closer:
            text += "\n" + closer
    elif layout == 1:
        T = {
            "dc": [
                f"The {L['dc']} comes to {dcs} kWp, made up of {nms} modules at {wp} Wp each.",
                f"Per the sizing sheet, {L['dc']} is {dcs} kWp ({nms} x {wp} Wp).",
                f"Modules total {nms} at {wp} Wp, so the {L['dc']} is {dcs} kWp.",
            ],
            "ac": [
                f"The plant's {L['ac']} stands at {acs} kW.",
                f"On the AC side, the {L['ac']} is {acs} kW.",
                f"Inverter schedule: {L['ac']} of {acs} kW, three-phase.",
            ],
            "gti": [
                f"The weather study reports the {L['gti']} at {gtis} kWh/m2 for a tilt of {tilt} degrees.",
                f"For the {tilt} degree tilt, the {L['gti']} is {gtis} kWh/m2.",
                f"Resource data: the {L['gti']} equals {gtis} kWh/m2.",
            ],
            "eff": [
                f"The {L['eff']} is taken as {effs}.",
                f"The inverter datasheet lists the {L['eff']} at {effs}.",
                f"Use {effs} for the {L['eff']}.",
            ],
        }
        LT = lambda k, v: [
            f"The loss budget carries {L[k]} at {v}.",
            f"Assumed {L[k]}: {v} of annual energy.",
            f"Allow {v} for {L[k]}.",
        ]
        sents = [T["dc"][g("t_dc", 3)], T["ac"][g("t_ac", 3)], T["gti"][g("t_gti", 3)], T["eff"][g("t_eff", 3)]]
        for k in keys:
            sents.append(LT(k, ls[k])[g("t_" + k, 3)])
        if dom == "none":
            cs = [
                f"Review conclusion: {cue}; the individual derates sit close together.",
                f"The design review found {cue} among the derate categories.",
            ]
        else:
            cs = [
                f"The design review singled out {cue} as the main driver of derate.",
                f"Review conclusion: the biggest contributor is {cue}.",
            ]
        sents.append(cs[g("t_cs", 2)])
        sents = order(sents, "sord")
        if name_first:
            opening = f"{name} is a {mount} PV plant near {city}, with {nms} modules facing azimuth {az} degrees (ref {ref})."
        else:
            opening = f"This note supports the yield study for the {name} near {city} (ref {ref}), a {mount} installation facing azimuth {az} degrees."
        mid = len(sents) // 2
        text = opening + " " + " ".join(sents[:mid]) + "\n\n" + " ".join(sents[mid:])
        if closer:
            text += " " + closer
    else:
        if name_first:
            first = f"{name} - site data sheet"
        else:
            first = f"SITE DATA SHEET, ref {ref}"
        d1 = [
            f"Site: {city}",
            f"System: {name}",
            f"{L['gti']}: {gtis} kWh/m2 (from {src('g')})",
            f"Mounting: {mount}, tilt {tilt} deg, azimuth {az} deg",
            f"Latitude: {lat} N",
        ]
        d2 = [
            f"Module: {nms} x {wp} Wp monocrystalline",
            f"{L['dc']}: {dcs} kWp ({src('d')})",
            f"{L['ac']}: {acs} kW ({src('a')})",
            f"{L['eff']}: {effs} ({src('e')})",
            "Inverter topology: string, transformerless",
        ]
        d3 = [
            f"- {L['s']}: {ls['s']} of annual energy (assumed from {src('s')})",
            f"- {L['t']}: {ls['t']} (hourly cell model)",
            f"- {L['w']}: {ls['w']} (at rated current)",
            f"- {L['m']}: {ls['m']} (design allowance)",
        ]
        fin = f"Review finding: {cue}."
        d3 = order(d3, "d3") + [fin]
        parts = [
            first + "\nDocument 1 of 4\n" + "\n".join(order(d1, "d1")),
            "EQUIPMENT SCHEDULE - Document 2 of 4\n" + "\n".join(order(d2, "d2")),
            "LOSS BUDGET, review minutes - Document 3 of 4\n" + "\n".join(d3),
            "Request - Document 4 of 4\n" + (closer or "Run the yield simulation for one typical year."),
        ]
        text = "\n\n".join(parts)

    facts = {
        "system": {"name": name, "dc_kwp": float(dc), "inverter_ac_kw": float(ac)},
        "irradiance": {"annual_gti_kwh_per_m2": float(gti)},
        "losses": {
            "soiling_pct": float(loss["s"]),
            "temperature_pct": float(loss["t"]),
            "wiring_pct": float(loss["w"]),
            "mismatch_pct": float(loss["m"]),
        },
        "inverter_efficiency_pct": float(eff),
        "dominant_loss": dom,
    }
    return {"id": f"d-s{seed}-t430-{n:02d}", "sample_no": 430, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        row = build(a.seed, n)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            row["input"] += f"\nReference batch {a.seed}-{n}."
        seen.add(key)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
