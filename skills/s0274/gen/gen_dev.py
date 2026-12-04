import argparse
import hashlib
import json

SCEN = [
    dict(study="Labor Force Pilot", var="hours worked last week", col="HRS_WK", short="Hours",
         prefs=["HS", "WK", "HW"], rng=[(0, 60), (0, 80), (1, 70)], miss=[-9, 99, 999, -1],
         inmiss=[0], fill=[40, 35, 38]),
    dict(study="Community Health Check", var="respondent age in years", col="AGE_YR", short="Age",
         prefs=["RA", "Q7", "AG"], rng=[(18, 99), (0, 110), (16, 100)], miss=[-1, 999, -9, -7],
         inmiss=[99, 0], fill=[40, 35, 45]),
    dict(study="Household Panel", var="household size", col="HH_SIZE", short="Size",
         prefs=["HH", "FM", "H3"], rng=[(1, 12), (1, 15), (1, 10)], miss=[99, -8, -9, 0],
         inmiss=[], fill=[3, 2, 4]),
    dict(study="Housing Cost Panel", var="monthly rent in dollars", col="RENT_USD", short="Rent",
         prefs=["RN", "HC", "T9"], rng=[(200, 4500), (300, 6000), (0, 9000)],
         miss=[-9, 9999, -1, 99999], inmiss=[0], fill=[1200, 1500, 1000]),
    dict(study="Customer Satisfaction Wave", var="satisfaction score", col="SAT_Q4", short="Score",
         prefs=["CS", "SQ", "Z4"], rng=[(1, 10), (1, 7), (0, 10)], miss=[99, -9, -1, 0],
         inmiss=[0], fill=[5, 4, 3]),
    dict(study="Clinic Screening", var="systolic blood pressure (mmHg)", col="SBP", short="Systolic",
         prefs=["BP", "CL", "SB"], rng=[(70, 220), (80, 200), (60, 250)], miss=[999, -9, 0, -1],
         inmiss=[], fill=[120, 125, 118]),
]

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MODES = ["phone", "web", "mail", "visit"]
INITS = ["JM", "TR", "AK", "LS", "PD", "NB", "CW", "HG"]
REGIONS = ["east", "north", "south", "west"]


class Rng:
    def __init__(self, seed, n, salt):
        self.seed = seed
        self.n = n
        self.salt = salt
        self.k = 0

    def u(self):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.salt}-{self.k}".encode()).digest()
        self.k += 1
        return int.from_bytes(d[:8], "big")

    def r(self, a, b):
        return a + self.u() % (b - a + 1)

    def pick(self, lst):
        return lst[self.u() % len(lst)]

    def chance(self, p):
        return self.u() % 100 < p

    def shuf(self, lst):
        lst = list(lst)
        for j in range(len(lst) - 1, 0, -1):
            k = self.u() % (j + 1)
            lst[j], lst[k] = lst[k], lst[j]
        return lst


def fmt(x, c):
    if c and abs(x) >= 1000:
        return f"{x:,}"
    return str(x)


def rn(reg, st):
    if st == "cap":
        return reg.capitalize()
    if st == "upper":
        return reg.upper()
    return reg


def popblock(sid, pops, st, c, lead, head0):
    if sid == 0:
        return head0 + "\n" + "\n".join(
            f"{rn(p['region'], st)} | {fmt(p['population'], c)}" for p in pops)
    if sid == 1:
        return f"{lead}: " + "; ".join(
            f"{rn(p['region'], st)} {fmt(p['population'], c)}" for p in pops) + " per the sampling frame."
    if sid == 2:
        return "\n".join(
            f"{rn(p['region'], st)}: {fmt(p['population'], c)} residents in the frame" for p in pops)
    return " ".join(
        f"The {rn(p['region'], st)} region holds {fmt(p['population'], c)} people in the frame."
        for p in pops)


def table(rows, cols, heads, st, c, delim, pad, header):
    cells = []
    for k, r in enumerate(rows, 1):
        line = []
        for col in cols:
            if col == "id":
                line.append(r["id"])
            elif col == "region":
                line.append(rn(r["region"], st))
            elif col == "value":
                line.append(fmt(r["value"], c))
            elif col == "mode":
                line.append(r["mode"])
            elif col == "int":
                line.append(r["init"])
            elif col == "date":
                line.append(r["date"])
            else:
                line.append(str(k))
        cells.append(line)
    if header:
        cells.insert(0, [heads[col] for col in cols])
    if pad:
        w = [max(len(x[j]) for x in cells) for j in range(len(cols))]
        return "\n".join(delim.join(x[j].ljust(w[j]) for j in range(len(cols))).rstrip() for x in cells)
    return "\n".join(delim.join(x) for x in cells)


def make(seed, i, salt):
    g = Rng(seed, i, salt)
    sc = g.pick(SCEN)
    lo, hi = g.pick(sc["rng"])
    mc = g.pick(sc["miss"])
    cand = [v for v in sc["inmiss"] if lo <= v <= hi]
    if cand and g.chance(30):
        mc = g.pick(cand)
    fv = g.pick(sc["fill"])
    if not lo <= fv <= hi:
        fv = (lo + hi) // 2
    if fv == mc:
        fv = fv + 1 if fv < hi else fv - 1
    c = g.chance(50)
    st = g.pick(["cap", "cap", "lower", "lower", "upper"])
    span = max(3, (hi - lo) // 8)

    def val(kind):
        if kind == "ok":
            v = lo
            for _ in range(20):
                v = g.r(lo, hi)
                if v != mc:
                    return v
            return v
        if kind == "lo":
            return lo
        if kind == "hi":
            return hi
        if kind == "miss":
            return mc
        if kind == "below":
            v = lo - g.r(1, span)
            while v == mc:
                v -= 1
            return v
        v = hi + g.r(1, span)
        while v == mc:
            v += 1
        return v

    n_total = g.r(8, 14)
    ndup = 0 if g.chance(8) else g.r(1, 2 if n_total < 11 else 3)
    nu = n_total - ndup
    kinds = []
    for f in ["miss", "below", "above", "lo", "hi"]:
        if g.chance(88):
            kinds.append(f)
    while len(kinds) < nu:
        kinds.append(g.pick(["ok", "ok", "ok", "ok", "lo", "hi", "miss", "below", "above"]))
    kinds = g.shuf(kinds[:nu])
    nreg = g.r(2, 4)
    regs = g.shuf(REGIONS)[:nreg]
    assign = list(regs) + [g.pick(regs) for _ in range(nu - nreg)]
    assign = g.shuf(assign)
    pref = g.pick(sc["prefs"])
    start = g.r(1, 880)
    w = 2 if (start + 2 * nu < 100 and g.chance(50)) else 3
    num = start
    uniq = []
    for k in range(nu):
        uniq.append(dict(id=f"{pref}-{num:0{w}d}", region=assign[k], value=val(kinds[k]),
                         mode=g.pick(MODES), init=g.pick(INITS),
                         date=f"{g.r(1, 28)} {g.pick(MONTHS)}"))
        num += g.r(1, 2)
    final = list(uniq)
    for _ in range(ndup):
        src = g.pick(uniq)
        pos0 = final.index(src)
        v = src["value"] if g.chance(50) else val("ok")
        d = dict(id=src["id"], region=src["region"], value=v, mode=g.pick(MODES),
                 init=g.pick(INITS), date=f"{g.r(1, 28)} {g.pick(MONTHS)}")
        pos = g.r(pos0 + 1, len(final))
        final.insert(pos, d)
    rows = final
    present = g.shuf(sorted(set(r["region"] for r in rows)))
    pops = []
    for reg in present:
        pops.append(dict(region=reg, population=g.r(40, 9900) * 10))

    facts = dict(valid_min=lo, valid_max=hi, missing_code=mc, fill_value=fv,
                 populations=pops,
                 records=[dict(record_id=r["id"], region=r["region"], value=r["value"]) for r in rows])

    lo_s, hi_s, mc_s, fv_s = fmt(lo, c), fmt(hi, c), fmt(mc, c), fmt(fv, c)
    col, var, short, study = sc["col"], sc["var"], sc["short"], sc["study"]
    wave = g.r(1, 6)
    RANGE = [
        f"Valid range: {lo_s} to {hi_s} inclusive",
        f"Acceptable values run from {lo_s} through {hi_s}",
        f"Allowed minimum {lo_s}, allowed maximum {hi_s}",
        f"Range check: anything below {lo_s} or above {hi_s} fails",
        f"Lowest valid answer {lo_s}; highest valid answer {hi_s}",
    ]
    MISS = [
        f"{mc_s} = no answer (missing)",
        f"Missing-data code: {mc_s}",
        f"A value of {mc_s} means the respondent gave no answer",
        f"No-response code is {mc_s}",
    ]
    FILL = [
        f"Replace a missing entry with {fv_s}",
        f"Impute {fv_s} for every missing-code entry",
        f"Fill value for missing: {fv_s}",
        f"Where the entry is the missing code, substitute {fv_s}",
    ]
    bl = g.shuf([g.pick(RANGE), g.pick(MISS), g.pick(FILL)])
    bmark = g.pick(["* ", "> "])
    bullets = "\n".join(bmark + x for x in bl)

    heads = dict(id=g.pick(["ID", "Record ID", "Resp ID", "Case ID"]),
                 region=g.pick(["Region", "REGION", "Area", "Reg"]),
                 value=g.pick([col, short]), mode="Mode", int=g.pick(["Intvwr", "Interviewer"]),
                 date=g.pick(["Date", "Int. date"]), seq="Row")
    extras = g.shuf(["mode", "int", "date", "seq"])[:g.r(1, 2)]
    cols = g.shuf(["id", "region", "value"] + extras)

    lead = g.pick(["Population totals", "Frame counts by region", "Universe sizes"])
    head0 = g.pick(["Region | Population total", "Stratum | Universe count", "Area | Pop."])

    layout = (seed + i) % 3
    if layout == 0:
        headless = g.chance(35)
        if headless:
            cols = ["id"] + [x for x in cols if x != "id"]
        raw = table(rows, cols, heads, st, c, " | ", True, not headless)
        pop = popblock(g.pick([0, 1, 2, 3]), pops, st, c, lead, head0)
        code = f"CODEBOOK for {col} ({var})\n{bullets}"
        if headless:
            note = "Notes on the file above. Columns left to right: " + ", ".join(heads[x] for x in cols) + "."
            parts = [raw, note, code, pop]
        else:
            title = g.pick([f"{study}: raw export, wave {wave}", f"RAW FILE - {study} (wave {wave})",
                            f"{study} / field copy / wave {wave} / for cleaning"])
            mid = g.shuf([code, pop])
            parts = [title] + mid + [f"RAW DATA, {len(rows)} rows in file order\n{raw}"]
        text = "\n\n".join(parts)
    elif layout == 1:
        intro = g.pick([
            f"The {col} variable ({var}) is valid from {lo_s} through {hi_s}. A code of {mc_s} means no answer, "
            f"and the codebook says to put {fv_s} in its place when adjusting.",
            f"Per the codebook, {var} must fall between {lo_s} and {hi_s}; {mc_s} is the no-response code "
            f"and gets replaced by {fv_s}.",
            f"Codebook note: allowed {var} values are {lo_s} up to {hi_s}. Entries coded {mc_s} are missing "
            f"and are filled with {fv_s}.",
        ])
        pop = popblock(g.pick([1, 2, 3]), pops, st, c, lead, head0)
        sents = []
        for k, r in enumerate(rows, 1):
            V = fmt(r["value"], c)
            R = rn(r["region"], st)
            t = g.pick([0, 1, 2])
            if t == 0:
                s = (f"{r['id']} was collected in the {R} region by {r['mode']} (interviewer {r['init']}, "
                     f"{r['date']}) and recorded {V} on the {col} item.")
            elif t == 1:
                s = f"Row {k}: {r['id']} from {R} on {r['date']} shows {V} in the {col} field, keyed by {r['init']}."
            else:
                s = f"{r['init']} keyed {r['id']} for {R} via {r['mode']}, with {V} in the answer box."
            sents.append(s)
        sep = g.pick([" ", "\n"])
        rowp = sep.join(sents)
        if g.chance(40):
            text = rowp + "\n\nCodebook notes for the file above. " + intro + "\n\n" + pop
        else:
            text = (f"{study}, wave {wave}: the raw file has {len(rows)} rows. " + intro + "\n\n" + pop
                    + "\n\nRows in file order: " + rowp)
    else:
        raw = table(rows, cols, heads, st, c, "; ", False, True)
        docs = {
            "code": f"Codebook extract - {col} ({var})\n{bullets}",
            "frame": "Sampling frame totals\n" + popblock(g.pick([0, 1, 2, 3]), pops, st, c, lead, head0),
            "raw": f"Raw export ({len(rows)} rows)\n{raw}",
        }
        order = g.shuf(["code", "frame", "raw"])
        parts = [docs[x] for x in order]
        if g.chance(60):
            memo = (f"Transmittal from the field office: wave {wave} export attached, some forms may have "
                    f"been keyed twice at the office. Please clean before weighting.")
            parts.insert(g.r(0, len(parts)), memo)
        sepline = g.pick(["\n\n---\n\n", "\n\n", "\n\n===\n\n"])
        text = sepline.join(parts)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        salt = 0
        while True:
            text, facts = make(a.seed, i, salt)
            key = " ".join(text.lower().split())
            if key not in seen:
                seen.add(key)
                break
            salt += 1
        row = {"id": f"d-s{a.seed}-t274-{i:02d}", "sample_no": 274, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
