import argparse
import hashlib
import json

CLASSES = ["residential", "commercial", "industrial"]
CUES = {
    "residential": ["residential", "single-family", "home"],
    "commercial": ["commercial", "retail", "office"],
    "industrial": ["industrial", "manufacturing", "plant"],
}
FIRST = ["Marta", "Devon", "Priya", "Tomas", "Alicia", "Grant", "Noor", "Lena", "Owen", "Rosa", "Caleb", "Imani", "Ewan", "Sabine"]
LAST = ["Kowalczyk", "Brandt", "Nakamura", "Oyelaran", "Fitzgerald", "Lindqvist", "Moreau", "Castellano", "Whitcombe", "Abara", "Delacroix", "Hartnett"]
COM_A = ["Harbor", "Maple Street", "Cedar Point", "Summit", "Northgate", "Quill", "Brightwater", "Lantern", "Orchard", "Fairview", "Bellamy", "Corner"]
COM_B = ["Supply Co", "Hardware Inc", "Dental Group LLC", "Bistro", "Pharmacy Ltd", "Market", "Realty LLC", "Bakery Co", "Cleaners Inc", "Books", "Law Partners LLP"]
IND_A = ["Delmar", "Ironbridge", "Kessler", "Tri-County", "Redstone", "Alder Creek", "Granite Ridge", "Penhall", "Vantage", "Oakmont"]
IND_B = ["Plating LLC", "Foods Inc", "Metalworks Co", "Paper Mill", "Chemical Corp", "Castings Inc", "Dairy Processing", "Fabrication Ltd", "Tanning Co", "Brewing Corp"]
CITIES = ["Marlow", "Eastport", "Dunmore", "Calder Falls", "Pinehurst", "Wexford", "Lakemont", "Harlan"]
STREETS = ["Alder Ln", "Birch Ave", "Canal St", "Dover Rd", "Elm Ct", "Foundry Way", "Granite Blvd", "Mill St"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
PRE = ["SW", "SWR", "SEW", "UB", "ACC", "CA"]
GAL = ["Billed gallons", "Metered gal", "Usage (gal)", "Gallons billed", "Metered gallons", "Billed gal"]
RATE = ["Sewer rate per 1,000 gal", "Base rate/1000 gal", "Rate per 1000 gallons", "Sewer rate $/kgal", "Base sewer rate (per 1,000 gal)"]
UNIT = ["Capacity units", "Cap units", "EDUs", "Equivalent units", "Capacity qty"]
FEE = ["Capacity fee per unit", "Fee/unit", "Capacity fee ($/unit)", "Cap fee per EDU", "Capacity fee per equivalent unit"]
BAL = ["Prior balance", "Previous balance", "PB (unpaid)", "Balance forward", "Unpaid prior balance"]
CLSH = ["Class", "Cust class", "Service class", "Svc type"]
ACCH = ["Account", "Acct #", "Acct No", "Account ID"]
NAMEH = ["Customer", "Name", "Account name", "Customer name"]
LEADS = ["Billing clerk note ({p}): ", "From the billing desk, {p} cycle: ", "Re {p} sewer run: ", "Work order follow-up: "]
FOOT = [
    "Amounts in USD. Charges not yet calculated; extract prepared for the billing run.",
    "Rates are taken from the current sewer ordinance; the capacity fee is charged per equivalent unit.",
    "Extract only, no charges computed. Questions go to the utility billing office.",
]


def H(seed, n, tag):
    d = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def money(c, commas, dollar, force_dec):
    d, ce = divmod(c, 100)
    s = f"{d:,}" if commas else str(d)
    if ce != 0 or force_dec:
        s += f".{ce:02d}"
    return ("$" if dollar else "") + s


def build(seed, n):
    def g(tag, mod):
        return H(seed, n, tag) % mod

    def ri(tag, lo, hi):
        return lo + g(tag, hi - lo + 1)

    def pk(tag, seq):
        return seq[g(tag, len(seq))]

    layout = (n + seed) % 3
    cls = CLASSES[(n * 2 + n // 3 + seed) % 3]
    cue = pk("cue", CUES[cls])
    if cls == "residential":
        mid = (" " + pk("mi", "ABCDEJKLMRST") + ".") if g("mi", 3) == 0 else ""
        name = pk("f", FIRST) + mid + " " + pk("l", LAST)
        gal = ri("gal", 300, 999) if g("small", 8) == 0 else ri("gal", 1500, 14000)
        rc = ri("rc", 380, 720)
        fee_c = ri("fc", 60000, 180000) // 50 * 50
        units = ri("u", 1, 3)
    elif cls == "commercial":
        name = pk("a", COM_A) + " " + pk("b", COM_B)
        gal = ri("gal", 12000, 450000)
        rc = ri("rc", 520, 980)
        fee_c = ri("fc", 90000, 300000) // 50 * 50
        units = ri("u", 1, 14)
    else:
        name = pk("a", IND_A) + " " + pk("b", IND_B)
        gal = ri("gal", 250000, 5800000)
        rc = ri("rc", 640, 1250)
        fee_c = ri("fc", 150000, 600000) // 50 * 50
        units = ri("u", 6, 60)
    if g("up", 6) == 0:
        name = name.upper()
    if gal >= 10000 and g("rnd", 2) == 0:
        gal = gal // 1000 * 1000
    bal_c = 0 if g("b0", 5) < 2 else ri("bal", 1500, 260000)

    if g("idst", 3) == 0:
        acct = f"{pk('pre', PRE)}-{ri('i1', 100, 999)}-{ri('i2', 1000, 9999)}"
    else:
        acct = f"{pk('pre', PRE)}-{ri('i1', 1000, 99999)}"

    cm = g("cm", 2) == 0
    cm2 = g("cm2", 2) == 0
    dl = g("dl", 2) == 0
    fd = g("fd", 2) == 0
    gal_s = f"{gal:,}" if cm else str(gal)
    rate_s = f"{rc // 100}.{rc % 100:02d}"
    rate_d = ("$" if dl else "") + rate_s
    fee_s = money(fee_c, cm2, dl, fd)
    bal_s = money(bal_c, cm2, dl, g("bd", 2) == 0)
    units_s = str(units)

    city = pk("city", CITIES)
    addr = f"{ri('an', 100, 999)} {pk('st', STREETS)}, {city}"
    mi = g("mon", 12)
    year = ri("yr", 2024, 2026)
    period = f"{MONTHS[mi]} {year}"
    pm = MONTHS[(mi - 1) % 12]
    d1 = f"{pm} {ri('d1', 1, 28)}"
    d2 = f"{MONTHS[mi]} {ri('d2', 1, 28)}"
    d3 = f"{pm} {ri('d3', 1, 28)}"
    days = str(ri("days", 28, 33))
    meter = f"MTR-{ri('mt', 100000, 999999)}"
    route = f"R-{ri('rt', 10, 49)}"
    prev = ri("prev", 50000, 2000000)
    cur = prev + gal
    prev_s = f"{prev:,}" if cm else str(prev)
    cur_s = f"{cur:,}" if cm else str(cur)

    galh = pk("galh", GAL)
    rateh = pk("rateh", RATE)
    unith = pk("unith", UNIT)
    feeh = pk("feeh", FEE)
    balh = pk("balh", BAL)
    nf = g("nf", 3) == 0
    lead = "" if nf else pk("lead", LEADS).format(p=period)
    sub = g("sub", 2)

    if layout == 0:
        cols = [
            (pk("ah", ACCH), acct), (pk("nh", NAMEH), name), (pk("ch", CLSH), cue),
            (galh, gal_s), (rateh, rate_d), (unith, units_s), (feeh, fee_s), (balh, bal_s),
        ]
        noise = [("Route", route), ("Meter", meter), ("Prev read", prev_s), ("Curr read", cur_s),
                 ("Days", days), ("Status", "ACTIVE"), ("Address", addr)]
        for k, nz in enumerate(noise):
            if g(f"nz{k}", 3) != 0:
                cols.append(nz)
        order = sorted(range(len(cols)), key=lambda i: g(f"col{i}", 100000))
        cols = [cols[i] for i in order]
        if nf:
            title = f"{name} - sewer billing extract, {city}, {period}"
        else:
            title = f"{city} Water and Sewer Utility - sewer billing extract, {period}"
        text = title + "\n" + " | ".join(c[0] for c in cols) + "\n" + " | ".join(c[1] for c in cols) + "\n" + pk("foot", FOOT)
    elif layout == 1:
        t = g("tpl", 3)
        if t == 0:
            text = (f"{lead}{name} (account {acct}) is on file as a {cue} customer at {addr}. "
                    f"For the {period} cycle the meter was read at {prev_s} gal on {d1} and {cur_s} gal on {d2}, "
                    f"which gives {gal_s} gallons billed. Under the ordinance the sewer rate is {rate_d} per 1,000 gallons. "
                    f"The account is assigned {units_s} capacity units with a capacity fee of {fee_s} per unit. "
                    + (f"Their prior balance stands at {bal_s}, nothing older is open. " if bal_c == 0 else f"An unpaid prior balance of {bal_s} carries over from earlier cycles. ")
                    + "Please get this ready for the sewer service charge and capacity fee calculation.")
        elif t == 1:
            text = (f"{lead}{name} - acct {acct}, {cue} service ({addr}). "
                    f"Reads for {period}: previous {prev_s}, current {cur_s}; billed usage {gal_s} gal. "
                    f"Sewer rate {rate_d} / 1,000 gal. Capacity: {units_s} EDUs @ {fee_s} each. "
                    f"Previous balance still unpaid: {bal_s}. "
                    "Need this set up for the sewer charge and capacity fee run.")
        else:
            text = (f"{lead}{name} holds {cue} account {acct}. "
                    f"Metered consumption this period was {gal_s} gallons ({days} days between reads on meter {meter}). "
                    f"The ordinance sewer rate is {rate_d} per thousand gallons, and the capacity fee is {fee_s} per unit "
                    f"for the {units_s} capacity units assigned. Unpaid prior balance: {bal_s}. "
                    "Do not compute anything yet; just prepare the data for the sewer service charge and capacity fee.")
    else:
        if nf:
            master = f"{name} - customer master record\nAccount {acct}, service class {cue}, {addr}, meter {meter}."
        else:
            master = f"[CUSTOMER MASTER]\nCustomer: {name} | Acct: {acct} | Class: {cue} | {addr} | Meter {meter}"
        read = (f"[METER READ SLIP - {period}]\nMeter {meter}: previous read {prev_s} gal ({d1}), "
                f"current read {cur_s} gal ({d2}), {days} days.\n{galh}: {gal_s}")
        if sub == 0:
            rows = {}
            for c in CLASSES:
                if c == cls:
                    rows[c] = (rate_s, fee_c)
                else:
                    lo, hi = {"residential": (380, 720), "commercial": (520, 980), "industrial": (640, 1250)}[c]
                    r2 = lo + H(seed, n, "or" + c) % (hi - lo + 1)
                    if r2 == rc:
                        r2 += 7
                    flo, fhi = {"residential": (60000, 180000), "commercial": (90000, 300000), "industrial": (150000, 600000)}[c]
                    f2 = (flo + H(seed, n, "of" + c) % (fhi - flo + 1)) // 50 * 50
                    rows[c] = (f"{r2 // 100}.{r2 % 100:02d}", f2)
            lines = [f"[SEWER RATE AND FEE SCHEDULE FY{year}]", f"Class | {rateh} | {feeh}"]
            for c in CLASSES:
                lines.append(f"{c} | {rows[c][0]} | {money(rows[c][1], cm2, False, True)}")
            rate_doc = "\n".join(lines)
            if not fd or True:
                pass
        else:
            rate_doc = f"[ACCOUNT RATE CARD]\n{rateh}: {rate_d}\n{feeh}: {fee_s}"
        cap = f"[CAPACITY REGISTER]\n{acct}: {units_s} {unith.lower() if unith != 'EDUs' else 'EDUs'} assigned; fee is charged per unit."
        ar = f"[AR AGING NOTE]\n{balh}: {bal_s}. Last payment received {d3}."
        others = [read, rate_doc, cap, ar]
        order = sorted(range(4), key=lambda i: g(f"dc{i}", 100000))
        others = [others[i] for i in order]
        text = master + "\n\n" + "\n\n".join(others) + "\n\nRequest: prepare the data for the sewer service charge and capacity fee."

    facts = {"account": {
        "account_id": acct,
        "customer_name": name,
        "class": cls,
        "metered_gallons": gal,
        "base_rate_per_1000": rc / 100.0,
        "capacity_units": units,
        "capacity_fee_per_unit": fee_c / 100.0,
        "prior_balance": bal_c / 100.0,
    }}
    return {"id": f"d-s{seed}-t204-{n:02d}", "sample_no": 204, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n), ensure_ascii=True))


if __name__ == "__main__":
    main()
