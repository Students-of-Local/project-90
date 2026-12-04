import argparse
import hashlib
import json
import sys

STRATA_POOL = [
    "Harbor District", "Upland", "Mill Creek", "East Ridge", "Lakeside",
    "North Ward", "Cedar Flats", "Pine Hollow", "Maple Grove", "River Bend",
    "Stonebridge", "Fairview", "Oak Terrace", "Westhaven", "Crestline",
    "Brookfield", "Silver Lake", "Green Hollow", "Birch Run", "Elm Heights",
]

ORG_POOL = [
    "Office of Community Statistics", "Regional Data Unit",
    "Municipal Survey Bureau", "Center for Population Studies",
    "District Analytics Office", "State Data Cooperative",
]

SURVEY_POOL = [
    "Household Income Module", "Local Wage Survey",
    "Regional Earnings Study", "Community Compensation Survey",
    "Area Income Panel", "Household Budget Survey",
]

MISSING_POOL = [-9, 99999, -99, 9999, -1, 88888, -7, 77777]


def digest(seed, n, salt):
    return hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()


def choose(seed, n, salt, seq):
    d = digest(seed, n, salt)
    return seq[int.from_bytes(d[:8], "big") % len(seq)]


def randint(seed, n, salt, lo, hi):
    if hi < lo:
        lo, hi = hi, lo
    d = digest(seed, n, salt)
    return lo + int.from_bytes(d[:8], "big") % (hi - lo + 1)


def pick_distinct(seed, n, salt, pool, k):
    scored = sorted(
        pool,
        key=lambda x: hashlib.sha256(f"{seed}-{n}-{salt}-{x}".encode()).hexdigest(),
    )
    return scored[:k]


def money(seed, n, salt, x):
    d = digest(seed, n, salt)
    if d[0] & 1:
        return f"${x:,}"
    return str(x)


def build_records(seed, n, names, valid_min, valid_max, missing_code):
    idprefix = choose(seed, n, "idpre",
                      ["R", "A", "B", "S", "D", "P", "K", "W", "TXN", "REC"])
    idstyle = choose(seed, n, "idsty", ["dash", "plain"])
    base = randint(seed, n, "idbase", 100, 900)
    counter = [0]

    def nid():
        counter[0] += 1
        num = base + counter[0]
        if idstyle == "dash":
            return f"{idprefix}-{num}"
        return f"{idprefix}{num}"

    lo = max(1, -(-valid_min // 1000))
    hi = max(lo, valid_max // 1000)

    records = []
    records.append({"record_id": nid(),
                    "stratum": choose(seed, n, "st1", names),
                    "raw_value": randint(seed, n, "rv1", valid_min, valid_max),
                    "unit": "dollars"})
    records.append({"record_id": nid(),
                    "stratum": choose(seed, n, "st2", names),
                    "raw_value": randint(seed, n, "rv2", lo, hi),
                    "unit": "thousands"})
    records.append({"record_id": nid(),
                    "stratum": choose(seed, n, "st3", names),
                    "raw_value": missing_code,
                    "unit": "dollars"})
    low = valid_min - randint(seed, n, "rv4", 1, 40)
    if low == missing_code:
        low -= 1
    records.append({"record_id": nid(),
                    "stratum": choose(seed, n, "st4", names),
                    "raw_value": low,
                    "unit": "dollars"})
    records.append({"record_id": nid(),
                    "stratum": choose(seed, n, "st5", names),
                    "raw_value": valid_max // 1000 + randint(seed, n, "rv5", 1, 3),
                    "unit": "thousands"})

    nextra = randint(seed, n, "nextra", 1, 3)
    for e in range(nextra):
        if choose(seed, n, f"exu{e}", ["dollars", "thousands"]) == "dollars":
            records.append({"record_id": nid(),
                            "stratum": choose(seed, n, f"exs{e}", names),
                            "raw_value": randint(seed, n, f"exv{e}", valid_min, valid_max),
                            "unit": "dollars"})
        else:
            records.append({"record_id": nid(),
                            "stratum": choose(seed, n, f"exs{e}", names),
                            "raw_value": randint(seed, n, f"exk{e}", lo, hi),
                            "unit": "thousands"})

    if digest(seed, n, "dup")[0] & 1:
        records[-1]["record_id"] = records[0]["record_id"]

    for i, r in enumerate(records):
        if r["unit"] == "dollars":
            r["_cue"] = choose(seed, n, f"cue{i}", ["dollars", "whole dollars"])
        else:
            r["_cue"] = choose(seed, n, f"cue{i}", ["thousands", "in thousands"])

    records.sort(key=lambda r: hashlib.sha256(
        f"{seed}-{n}-ord-{r['record_id']}-{r['raw_value']}-{r['unit']}".encode()
    ).hexdigest())
    return records


def make_facts(seed, n):
    valid_min = randint(seed, n, "vmin", 100, 999)
    valid_max = randint(seed, n, "vmax", 8000, 30000)
    missing_code = choose(seed, n, "miss", MISSING_POOL)
    n_strata = randint(seed, n, "nstr", 2, 3)
    names = pick_distinct(seed, n, "names", STRATA_POOL, n_strata)
    strata = []
    for i, nm in enumerate(names):
        strata.append({"name": nm,
                       "population": randint(seed, n, f"pop{i}", 40, 2500)})
    recs = build_records(seed, n, names, valid_min, valid_max, missing_code)
    facts = {
        "valid_min": valid_min,
        "valid_max": valid_max,
        "missing_code": missing_code,
        "strata": strata,
        "records": [
            {"record_id": r["record_id"], "stratum": r["stratum"],
             "raw_value": r["raw_value"], "unit": r["unit"]}
            for r in recs
        ],
    }
    return facts, recs


def render(seed, n, tidx, facts, recs):
    org = choose(seed, n, "org", ORG_POOL)
    survey = choose(seed, n, "surv", SURVEY_POOL)
    vmin = money(seed, n, "mmin", facts["valid_min"])
    vmax = money(seed, n, "mmax", facts["valid_max"])
    miss = facts["missing_code"]
    strata = facts["strata"]

    if tidx == 0:
        lines = [f"{org} {survey} \u2014 raw data extract",
                 "Codebook",
                 f"  lowest valid value (valid_min): {vmin} whole dollars",
                 f"  highest valid value (valid_max): {vmax} whole dollars",
                 f"  no-answer code (missing_code): {miss}",
                 "Population frame by stratum"]
        for s in strata:
            lines.append(f"  {s['name']}: {s['population']} units")
        lines.append("Raw file (columns: record_id, stratum, raw_value, unit)")
        for r in recs:
            lines.append(f"  {r['record_id']},{r['stratum']},{r['raw_value']} {r['_cue']}")
        return "\n".join(lines)

    if tidx == 1:
        lines = [f"{survey} data dictionary and extract, prepared by {org}",
                 f"Field valid_min is the lowest acceptable response, {vmin} in whole dollars; "
                 f"valid_max is the highest, {vmax} in whole dollars. A response of {miss} "
                 f"is the missing-data code.",
                 "Sampling strata and their populations:"]
        for s in strata:
            lines.append(f"  {s['name']} | {s['population']}")
        lines.append("Records as delivered (record id | stratum | reported value):")
        for r in recs:
            lines.append(f"  {r['record_id']} | {r['stratum']} | {r['raw_value']} {r['_cue']}")
        return "\n".join(lines)

    if tidx == 2:
        lines = [f"{org} {survey} export",
                 f"# valid range {vmin} to {vmax} (whole dollars); missing = {miss}",
                 "# stratum populations"]
        for s in strata:
            lines.append(f"# {s['name']} {s['population']}")
        lines.append("record_id\tstratum\tvalue\tunit")
        for r in recs:
            lines.append(f"{r['record_id']}\t{r['stratum']}\t{r['raw_value']}\t{r['_cue']}")
        return "\n".join(lines)

    if tidx == 3:
        lines = [f"{org} \u2014 {survey}",
                 f"Legend: valid_min {vmin} whole dollars, valid_max {vmax} whole dollars, "
                 f"missing_code {miss}.",
                 "Stratum frame"]
        for s in strata:
            lines.append(f"  {s['name']} ........ {s['population']}")
        lines.append("Listing")
        for r in recs:
            lines.append(f"  {r['record_id']}  {r['stratum']}  {r['raw_value']} {r['_cue']}")
        return "\n".join(lines)

    if tidx == 4:
        lines = [f"{survey} register, {org}",
                 f"1. valid_min = {vmin} (whole dollars)",
                 f"2. valid_max = {vmax} (whole dollars)",
                 f"3. missing_code = {miss}",
                 "Stratum populations"]
        for s in strata:
            lines.append(f"  {s['name']} - {s['population']}")
        lines.append("Entries")
        for r in recs:
            lines.append(f"  {r['record_id']} / {r['stratum']} / {r['raw_value']} {r['_cue']}")
        return "\n".join(lines)

    lines = [f"MEMO to data team from {org}",
             f"Re: {survey} intake. Codebook: valid_min {vmin} whole dollars, "
             f"valid_max {vmax} whole dollars, missing_code {miss}.",
             "Population counts:"]
    for s in strata:
        lines.append(f"  {s['name']} = {s['population']}")
    lines.append("Raw rows:")
    for r in recs:
        lines.append(f"  {r['record_id']} :: {r['stratum']} :: {r['raw_value']} {r['_cue']}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    n_rows = args.per_task
    sample_no = 274
    offset = int.from_bytes(digest(seed, 0, "toff")[:4], "big") % 6
    out = []
    for n in range(n_rows):
        facts, recs = make_facts(seed, n)
        tidx = (offset + n) % 6
        text = render(seed, n, tidx, facts, recs)
        row = {
            "id": f"v-t274-{n:02d}",
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        }
        out.append(json.dumps(row))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
