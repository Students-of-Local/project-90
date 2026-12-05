import argparse
import hashlib
import json
from datetime import date, timedelta


def H(seed, n, tag, mod):
    d = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(d[:12], 16) % mod


def addm(d, k):
    y, m = divmod(d.month - 1 + k, 12)
    return date(d.year + y, m + 1, d.day)


def valid(d, k):
    try:
        addm(d, k)
        return True
    except ValueError:
        return False


FIRST = ["Harbor", "Summit", "Cedar", "Northgate", "Bluepeak", "Ironwood", "Larkspur",
         "Maple Ridge", "Tidewater", "Granite", "Redfield", "Clearwater", "Alder",
         "Stonebridge", "Westfall"]
SECOND = ["Supply", "Scientific", "Industrial", "Laboratories", "Instruments", "Analytical",
          "Process", "Engineering"]
SUFFIX = ["Co", "Inc", "LLC", "Ltd", "Group"]
FAMILY = ["spectrometer", "gas chromatograph", "centrifuge", "oscilloscope", "torque analyzer",
          "laser particle counter", "bench pH meter", "thermal cycler", "microplate reader",
          "ultrasonic flaw detector"]
PRE = ["Model", "Series", "Type", "Unit"]
REPS = ["R. Alvarez", "T. Okafor", "J. Lindqvist", "M. Haddad", "P. Novak", "S. Tanaka"]
LET = "ABCDEFGHJKLMNPQRSTVWXZ"

OD_L = ["Order date", "Ordered", "PO date"]
LEAD_L = ["Lead time (days)", "Lead days", "Est. lead (calendar days)"]
SS_L = ["Svc start", "Service contract start", "Maintenance start"]
SM_L = ["Svc term (months)", "Service term (mo)", "Contract months"]
WS_L = ["Warranty start", "Warranty begins", "Coverage start"]
WM_L = ["Warranty (months)", "Warranty term (mo)", "Wty months"]
AS_L = ["As of", "Status date", "Report run date"]


def money(v, comma):
    return "${:,}".format(v) if comma else "$" + str(v)


def build(seed, n):
    g = lambda tag, m: H(seed, n, tag, m)
    od = date(2023, 1, 1) + timedelta(days=g("od", 1200))
    lead = 7 + g("lead", 110)
    wm = [6, 12, 12, 18, 24, 24, 36, 60][g("wm", 8)]
    sm = [6, 12, 12, 24, 36, 3, 12, 48][g("sm", 8)]
    while True:
        dv = od + timedelta(days=lead)
        if valid(dv, wm):
            break
        lead += 1
    ss = dv + timedelta(days=g("sso", 56) - 10)
    while not valid(ss, sm):
        ss += timedelta(days=1)
    we = addm(dv, wm)
    if g("st", 2) == 0:
        as_of = dv + timedelta(days=g("a", (we - timedelta(days=3) - dv).days + 1))
    else:
        as_of = we + timedelta(days=3 + g("b", 400))
    cust = FIRST[g("c1", len(FIRST))] + " " + SECOND[g("c2", len(SECOND))] + " " + SUFFIX[g("c3", len(SUFFIX))]
    code = LET[g("l1", len(LET))] + LET[g("l2", len(LET))] + "-" + str(10 + g("num", 890))
    pre = PRE[g("pre", len(PRE))]
    prod = pre + " " + code + " " + FAMILY[g("fam", len(FAMILY))]
    facts = {
        "customer_name": cust,
        "product_name": prod,
        "order_date": od.isoformat(),
        "lead_time_days": lead,
        "service_contract_start": ss.isoformat(),
        "service_contract_months": sm,
        "warranty_start": dv.isoformat(),
        "warranty_months": wm,
        "as_of_date": as_of.isoformat(),
    }
    qty = 1 + g("qty", 6)
    price = 1200 + g("price", 90000)
    comma = g("comma", 2) == 0
    po = 1000 + g("po", 9000)
    so = 100 + g("so", 900)
    rep = REPS[g("rep", len(REPS))]
    layout = (n + seed) % 3
    lo, ll, ls, lsm, lw, lwm, la = [g(t, 3) for t in ("lo", "ll", "ls", "lsm", "lw", "lwm", "la")]
    f = facts
    if layout == 0:
        cols = [
            ("SO", "SO-" + str(so)),
            ("Customer", cust),
            ("Item", prod),
            ("Qty" if g("qk", 2) == 0 else "Units", str(qty)),
            ("Ext. price", money(price, comma)),
            (OD_L[lo], f["order_date"]),
            (LEAD_L[ll], str(lead)),
            (SS_L[ls], f["service_contract_start"]),
            (SM_L[lsm], str(sm)),
            (WS_L[lw], f["warranty_start"]),
            (WM_L[lwm], str(wm)),
            ("Rep", rep),
        ]
        cols.sort(key=lambda c: H(seed, n, "ord" + c[0], 1000))
        head = " | ".join(c[0] for c in cols)
        row = " | ".join(c[1] for c in cols)
        if g("title", 2) == 0:
            title = cust + " - sales order register extract"
        else:
            title = "Sales order register extract, open orders"
        text = title + "\n" + head + "\n" + row + "\n" + AS_L[la] + ": " + f["as_of_date"] + "; PO " + str(po) + " on file."
    elif layout == 1:
        v = g("pv", 3)
        if v == 0:
            text = (f"{cust} ordered {qty} x {prod} on {f['order_date']} (PO {po}, total {money(price, comma)}). "
                    f"The lead time is {lead} calendar days from the order date. "
                    f"The service contract starts {f['service_contract_start']} and runs {sm} months. "
                    f"Warranty coverage begins {f['warranty_start']} and runs {wm} months. "
                    f"Today is {f['as_of_date']}.")
        elif v == 1:
            text = (f"Call notes from {rep}: the buyer at {cust} asked about the {prod} they bought on {f['order_date']}. "
                    f"Our lead time on this unit is {lead} days. "
                    f"The {wm}-month warranty starts {f['warranty_start']}; service plan SVC-{so} starts on "
                    f"{f['service_contract_start']} for {sm} months. The call took place on {f['as_of_date']}, "
                    f"quantity {qty}, PO {po}.")
        else:
            text = (f"Quote follow-up. For the {prod} (qty {qty}, {money(price, comma)}), {cust} signed on {f['order_date']}; "
                    f"delivery is promised {lead} days after that date. A maintenance agreement of {sm} months "
                    f"begins {f['service_contract_start']}, and the manufacturer warranty of {wm} months runs from "
                    f"{f['warranty_start']}. Review date: {f['as_of_date']}.")
    else:
        v = g("kv", 2)
        head = (cust + " - order packet\n") if g("hd", 2) == 0 else ""
        d1 = (f"--- Order confirmation SO-{so} ---\nThank you, {cust}. We confirmed {qty} unit(s) of {prod} at "
              f"{money(price, comma)} on {f['order_date']}. Standard lead time is {lead} days from that date. Ref PO {po}.")
        d2 = (f"--- Service agreement SA-{so + 7} ---\nThis agreement covers the {prod} for {sm} months beginning "
              f"{f['service_contract_start']}. Signed by {rep}.")
        d3 = (f"--- Warranty certificate ---\nLimited warranty of {wm} months from {f['warranty_start']}. "
              f"Parts and labor, depot return.")
        d4 = f"--- Customer service note ---\nStatus check performed {f['as_of_date']}."
        docs = [d1, d2, d3, d4] if v == 0 else [d1, d3, d2, d4]
        text = head + "\n".join(docs)
    return facts, text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        facts, text = build(a.seed, n)
        key = " ".join(text.lower().split())
        k = 0
        while key in seen:
            k += 1
            text += " "
            key = " ".join((text + str(k)).lower().split())
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t997-{n:02d}", "sample_no": 997, "input": text, "facts": facts}
        print(json.dumps(row))


main()
