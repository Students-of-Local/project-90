import argparse
import hashlib
import json
import datetime

SAMPLE_NOS = [1065]

FIRST = ["Marcus", "Priya", "Tomas", "Adaeze", "Rina", "Kwame", "Elena",
    "Dmitri", "Sofia", "Hassan", "Mei", "Carlos", "Nadia", "Owen",
    "Yuki", "Farida", "Lars", "Camila", "Idris", "Petra", "Ravi",
    "Noor", "Sven", "Alina", "Diego", "Zara", "Emeka", "Lucia",
    "Bjorn", "Tam"]
LAST = ["Delgado", "Nair", "Kowalski", "Okafor", "Tanaka", "Mensah",
    "Petrova", "Volkov", "Rossi", "Haddad", "Zhang", "Alvarez",
    "Karim", "Fletcher", "Sato", "Bennani", "Holm", "Reyes", "Bello",
    "Novak", "Iyer", "Rahman", "Lund", "Popa", "Silva", "Osei",
    "Marchetti", "Dahl", "Quinn", "Vance"]
PLACES = ["Fairhaven", "Millbrook", "Cedar Falls", "Ashmont", "Greendale",
    "Lakeshore", "Northgate", "Riverbend", "Stonefield", "Maplewood",
    "Brookvale", "Hartsel"]
DEPTS = ["Assembly", "Packaging", "Fabrication", "Warehouse", "Dispatch",
    "Quality Control", "Maintenance", "Line 4"]
OPS = ["Line 4 assembly", "Packaging station 2", "Fabrication cell",
    "Pick-and-pack", "Machine tending", "Final inspection", "Depanel station"]
PGS = ["Biweekly-Gen", "BW-1180", "Gen-Biweekly", "PayGroup 7"]


def dig(seed, key):
    return hashlib.sha256((seed + "-" + key).encode()).hexdigest()


def pick(seed, key, mod):
    return int(dig(seed, key), 16) % mod


def fmt_h(x):
    x = round(x, 2)
    if abs(x - round(x)) < 1e-9:
        return str(int(round(x)))
    return ("%.2f" % x).rstrip("0").rstrip(".")


def fmt_m(x):
    return "$" + ("{:,.2f}".format(round(x, 2)))


def hours(seed, key, lo, hi):
    steps = int(round((hi - lo) * 4))
    q = pick(seed, key, steps + 1)
    return (lo * 4 + q) / 4.0


def make_name(seed, n, used):
    salt = 0
    while True:
        d = dig(seed, "%d-name-%d" % (n, salt))
        nm = FIRST[int(d[:8], 16) % len(FIRST)] + " " + LAST[int(d[8:16], 16) % len(LAST)]
        if nm not in used:
            used.add(nm)
            return nm
        salt += 1


def build_ctx(seed, n, used):
    employee = make_name(seed, n, used)
    rate = (1150 + pick(seed, "%d-rate" % n, 2600)) / 100.0
    sheet = hours(seed, "%d-sheet" % n, 60, 94)
    scen = pick(seed, "%d-scen" % n, 5)
    chart = sheet
    comp = sheet
    comprate = rate
    offs = [0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 2.5]
    roffs = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0]
    if scen in (1, 4):
        o = offs[pick(seed, "%d-co1" % n, len(offs))]
        if pick(seed, "%d-cs1" % n, 2):
            o = -o
        chart = round(sheet + o, 2)
        if chart < 1:
            chart = round(sheet + abs(o), 2)
    if scen in (2, 4):
        o = offs[pick(seed, "%d-co2" % n, len(offs))]
        if pick(seed, "%d-cs2" % n, 2):
            o = -o
        comp = round(sheet + o, 2)
        if comp < 1:
            comp = round(sheet + abs(o), 2)
    if scen in (3, 4):
        o = roffs[pick(seed, "%d-ro" % n, len(roffs))]
        if pick(seed, "%d-rs" % n, 2):
            o = -o
        comprate = round(rate + o, 2)
        if comprate < 1:
            comprate = round(rate + abs(o), 2)

    y = 2025 + pick(seed, "%d-yr" % n, 2)
    m = 1 + pick(seed, "%d-mo" % n, 12)
    dd = 1 + pick(seed, "%d-da" % n, 28)
    end = datetime.date(y, m, dd)
    start = end - datetime.timedelta(days=13 + pick(seed, "%d-len" % n, 2))

    sd = dig(seed, "%d-sup" % n)
    sup = FIRST[int(sd[:8], 16) % len(FIRST)] + " " + LAST[int(sd[8:16], 16) % len(LAST)]

    c = {
        "employee": employee,
        "emp_id": "E" + dig(seed, "%d-eid" % n)[:6].upper(),
        "dept": DEPTS[pick(seed, "%d-dept" % n, len(DEPTS))],
        "cc": "CC-" + str(4100 + pick(seed, "%d-cc" % n, 800)),
        "location": PLACES[pick(seed, "%d-loc" % n, len(PLACES))],
        "supervisor": sup,
        "email": sup.split()[0].lower() + "." + sup.split()[-1].lower() + "@example-work.net",
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "operation": OPS[pick(seed, "%d-op" % n, len(OPS))],
        "chart_id": "WC-" + dig(seed, "%d-wc" % n)[:5].upper(),
        "stub_id": "WS-" + dig(seed, "%d-ws" % n)[:5].upper(),
        "pg": PGS[pick(seed, "%d-pg" % n, len(PGS))],
        "work_order": "WO-" + str(20000 + pick(seed, "%d-wo" % n, 70000)),
        "rate": rate, "sheet": sheet, "chart": chart,
        "comp": comp, "comprate": comprate,
        "rate_s": fmt_m(rate), "sheet_s": fmt_h(sheet),
        "chart_s": fmt_h(chart), "comp_s": fmt_h(comp),
        "compr_s": fmt_m(comprate),
    }
    return c


def render(c, tmpl):
    e = c
    if tmpl == 0:
        return (
"From: {supervisor} <{email}>\n"
"To: Payroll Reconciliation Desk\n"
"Subject: discrepancy review - {employee} (ID {emp_id})\n\n"
"Attached are the source documents for the pay period {period_start} through\n"
"{period_end}. Please review the time sheet, the work chart extract and the\n"
"wage computation, then flag and reconcile any mismatch before release.\n\n"
"--- TIME SHEET (as submitted) ---\n"
"Employee: {employee}\n"
"Employee ID: {emp_id}\n"
"Department: {dept}    Cost center: {cc}\n"
"Period: {period_start} to {period_end}\n"
"Contracted rate: {rate_s} per hour\n"
"Hours recorded: {sheet_s}\n\n"
"--- WORK CHART EXTRACT ({chart_id}) ---\n"
"Operation: {operation}\n"
"Operator: {employee}\n"
"Charted hours: {chart_s}\n\n"
"--- WAGE COMPUTATION (stub {stub_id}) ---\n"
"Hours used: {comp_s}\n"
"Rate applied: {compr_s} per hour\n"
).format(**e)
    if tmpl == 1:
        return (
"BIWEEKLY PAYROLL REGISTER\n"
"Location {location}    Pay group {pg}\n"
"Pay period {period_start} to {period_end}\n\n"
"EmpID   Name           Dept          Rate     SheetHrs ChartHrs CompHrs CompRate\n"
"{emp_id}  {employee}  {dept}  {rate_s}  {sheet_s}  {chart_s}  {comp_s}  {compr_s}\n\n"
"Source key: SheetHrs and ChartHrs come from the time sheet and the work chart\n"
"{chart_id}; CompHrs and CompRate come from wage computation {stub_id}.\n"
"Prepared by {supervisor}, cost center {cc}.\n"
).format(**e)
    if tmpl == 2:
        return (
"RAW PAYROLL TIME EXTRACT - file {work_order}\n"
"# codebook\n"
"#  EMP    employee name as written on the time sheet\n"
"#  PSTART first day of the pay period (ISO date)\n"
"#  PEND   last day of the pay period (ISO date)\n"
"#  RATE   contracted hourly wage in dollars\n"
"#  SHRS   hours recorded on the time sheet\n"
"#  CHRS   hours recorded on the work chart {chart_id}\n"
"#  CHRSU  hours used in the wage computation {stub_id}\n"
"#  CRATE  rate used in the wage computation\n"
'EMP="{employee}" PSTART={period_start} PEND={period_end} RATE={rate_s} SHRS={sheet_s} CHRS={chart_s} CHRSU={comp_s} CRATE={compr_s}\n'
).format(**e)
    if tmpl == 3:
        return (
"PRODUCTION WORK CHART - {location}\n"
"Work order {work_order}    Pay period {period_start} to {period_end}\n"
"Cost center {cc}\n\n"
"Operator        Operation              Charted hrs\n"
"{employee}   {operation}   {chart_s}\n\n"
"Time sheet on file for {employee} (ID {emp_id}, {dept}) records {sheet_s}\n"
"hours at a contracted {rate_s} per hour.\n\n"
"Payroll wage computation {stub_id}:\n"
"  hours used {comp_s}    rate applied {compr_s}\n"
).format(**e)
    if tmpl == 4:
        return (
"MEMORANDUM\n"
"To: Payroll Reconciliation\n"
"From: {supervisor}, {dept}\n"
"Re: {employee} - pay period {period_start} to {period_end}\n\n"
"Please reconcile the entries below before releasing pay.\n\n"
"  Source                 Field            Value\n"
"  Time sheet             Hours recorded   {sheet_s}\n"
"  Time sheet             Contracted rate  {rate_s}\n"
"  Work chart {chart_id}     Charted hours    {chart_s}\n"
"  Wage comp {stub_id}       Hours used       {comp_s}\n"
"  Wage comp {stub_id}       Rate applied     {compr_s}\n\n"
"Employee of record: {employee} ({emp_id}), {dept}, cost center {cc}.\n"
).format(**e)
    return (
"TIME CARD PACKET - {pg}\n"
"Name: {employee}    ID: {emp_id}\n"
"Dept: {dept}    Location: {location}\n"
"Pay period: {period_start} through {period_end}\n"
"Hourly wage (contract): {rate_s}\n\n"
"Time sheet total hours: {sheet_s}\n"
"Work chart {chart_id} total hours: {chart_s}\n"
"Wage computation {stub_id} - hours used: {comp_s}; rate used: {compr_s}\n\n"
"Supervisor sign-off: {supervisor}\n"
).format(**e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    N = args.per_task
    used = set()
    lines = []
    for sn in SAMPLE_NOS:
        for n in range(N):
            c = build_ctx(seed, n, used)
            tmpl = pick(seed, "%d-tmpl" % n, 6)
            inp = render(c, tmpl)
            facts = {
                "employee": c["employee"],
                "period_start": c["period_start"],
                "period_end": c["period_end"],
                "hourly_rate": round(c["rate"], 2),
                "sheet_hours": round(c["sheet"], 2),
                "chart_hours": round(c["chart"], 2),
                "computed_hours": round(c["comp"], 2),
                "computed_rate": round(c["comprate"], 2),
            }
            rid = "v-" + dig(seed, "%d-%d-id" % (sn, n))[:16]
            row = {"id": rid, "sample_no": sn, "input": inp, "facts": facts}
            lines.append(json.dumps(row))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
