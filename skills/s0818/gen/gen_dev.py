import argparse
import hashlib
import json

PREFIX = ["Harbor", "Maple Ridge", "Cedar Hollow", "Willow Creek", "Northgate", "Lakeview",
          "Stonebridge", "Briar Hill", "Sunset Valley", "Copper Run", "Alder Point", "Fernwood",
          "Redwood", "Tidewater", "Juniper", "Oakmont", "Pinecrest", "Meadowbrook", "Silver Lake",
          "Granite Falls"]
SUFFIX = ["Animal Clinic", "Veterinary Hospital", "Pet Care Center", "Animal Hospital",
          "Veterinary Clinic", "Companion Animal Practice"]
PETS = ["Biscuit", "Mochi", "Juno", "Pepper", "Waffles", "Otis", "Luna", "Bruno", "Nova", "Tilly",
        "Rascal", "Maple", "Gizmo", "Daisy", "Copper", "Ziggy", "Hazel", "Moose"]
SURN = ["Okafor", "Lindqvist", "Tran", "Marchetti", "Abara", "Whitlock", "Duarte", "Nakamura",
        "Hollis", "Petrov", "Quill", "Barrow", "Salazar", "Fenwick", "Ibarra", "Kowalski"]
REASONS = ["dental cleaning", "vaccination", "wellness exam", "spay surgery", "limping recheck",
           "skin allergy visit", "microchip", "senior blood panel", "ear infection", "follow-up"]
BOOK_CUES = {"booked": ["booked", "scheduled"], "cancelled": ["cancelled", "canceled"]}
PAY_CUES = {"card": ["card", "visa"], "cash": ["cash"], "check": ["check", "cheque"],
            "invoice": ["invoice", "billed"]}
METHODS = ["card", "cash", "check", "invoice"]
PLAN_LABELS = ["Planned budget (ceiling)", "Planned budget (cap)", "Planned budget (limit)",
               "Planned budget, maximum"]
ACT_LABELS = ["Actual spend YTD", "Actual spend to date", "Actual spend (YTD)",
              "Actual spend this period"]
NOTES = ["Reception to confirm reminders with owners.", "Front desk will file the signed copies.",
         "Supply orders are tracked separately by the office manager.",
         "Please keep the output consistent with last period."]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def u(self):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).hexdigest()
        self.k += 1
        return int(d[:12], 16) / float(16 ** 12)

    def ri(self, a, b):
        return a + int(self.u() * (b - a + 1))

    def ch(self, lst):
        return lst[self.ri(0, len(lst) - 1)]


def money(cents, rng):
    d, r = divmod(cents, 100)
    comma = d >= 1000 and rng.u() < 0.5
    if r == 0 and rng.u() < 0.5:
        s = f"{d:,}" if comma else str(d)
    else:
        s = f"{d:,}.{r:02d}" if comma else f"{d}.{r:02d}"
    if rng.u() < 0.7:
        s = "$" + s
    return s


def build(seed, n):
    rng = R(seed, n)
    clinic = rng.ch(PREFIX) + " " + rng.ch(SUFFIX)
    year = rng.ch([2025, 2026])
    # appointments
    nb = rng.ri(2, 7)
    nc = rng.ri(0, 3)
    dates = set()
    while len(dates) < nb + nc:
        dates.add(f"{year}-{rng.ri(1, 12):02d}-{rng.ri(1, 28):02d}")
    dl = sorted(dates, key=lambda x: hashlib.sha256((x + str(seed) + str(n)).encode()).hexdigest())
    appts = []
    for i, dt in enumerate(dl):
        appts.append({"date": dt, "status": "booked" if i < nb else "cancelled"})
    appts.sort(key=lambda a: hashlib.sha256((a["date"] + "x" + str(n) + str(seed)).encode()).hexdigest())
    # payments
    main = METHODS[(n + seed) % 4]
    single = n % 3 == 0
    k = rng.ri(1, 4) if single else rng.ri(3, 5)
    first = rng.ri(4000, 180000)
    pays = [(first, main)]
    mains = k // 2 + 1 if not single else k
    for i in range(1, k):
        amt = rng.ri(1800, first - 1) if first > 1801 else 1800
        if i < mains:
            m = main
        else:
            m = rng.ch([x for x in METHODS if x != main])
        pays.append((amt, m))
    rest = pays[1:]
    rest.sort(key=lambda p: hashlib.sha256(f"{p[0]}{p[1]}{n}{seed}".encode()).hexdigest())
    pays = [pays[0]] + rest
    # budget
    planned = rng.ri(60, 1200) * 5000
    mode = (n + 2 * seed) % 5
    if mode == 0:
        actual = planned - (planned * rng.ri(3, 25) // 100 + rng.ri(0, 99))
    elif mode == 1:
        actual = planned
    elif mode == 2:
        actual = planned + planned * rng.ri(3, 25) // 100 + rng.ri(0, 99)
    elif mode == 3:
        actual = planned + rng.ri(1, 5000)
    else:
        actual = planned - rng.ri(1, 5000)
    facts = {
        "clinic": clinic,
        "appointments": appts,
        "payments": [{"amount": c / 100.0, "method": m} for c, m in pays],
        "budget_planned": planned / 100.0,
        "budget_actual": actual / 100.0,
    }
    layout = rng.ri(0, 3)
    table = layout in (0, 2)
    appt_rows = []
    for a in appts:
        cue = rng.ch(BOOK_CUES[a["status"]])
        pet = rng.ch(PETS)
        sur = rng.ch(SURN)
        reason = rng.ch(REASONS)
        if table:
            appt_rows.append(f"{a['date']} | {pet} ({sur}) | {reason} | {cue}")
        else:
            appt_rows.append(f"- {pet} ({sur}), {reason}, {a['date']}, status: {cue}.")
    pay_rows = []
    for c, m in pays:
        cue = rng.ch(PAY_CUES[m])
        sur = rng.ch(SURN)
        rc = f"RC{rng.ri(100, 999)}"
        amt = money(c, rng)
        if table:
            pay_rows.append(f"{rc} | {sur} | {amt} | {cue}")
        else:
            pay_rows.append(f"- Payment of {amt} from the {sur} household (receipt {rc}), method: {cue}.")
    pl = rng.ch(PLAN_LABELS)
    al = rng.ch(ACT_LABELS)
    ptxt = money(planned, rng)
    atxt = money(actual, rng)
    note = rng.ch(NOTES)
    ab = "\n".join(appt_rows)
    pr = "\n".join(pay_rows)
    if layout == 0:
        text = (f"{clinic}\nFront desk packet\n\nAPPOINTMENT BOOK\ndate | patient | reason | status\n{ab}\n\n"
                f"PAYMENT LEDGER\nreceipt | client | amount | method\n{pr}\n\n"
                f"BUDGET SUMMARY\n{pl}: {ptxt}\n{al}: {atxt}\n\n{note}")
    elif layout == 1:
        text = (f"Please reconcile the front-desk records for {clinic} and prepare the summary for the "
                f"practice owner.\n\nAppts:\n{ab}\n\nPayments received:\n{pr}\n\n"
                f"Budget notes: {pl} {ptxt}; {al} {atxt}.\n{note}")
    elif layout == 2:
        text = (f"LEDGER HEADER\nClinic: {clinic}\nPrepared by: front desk\n\n"
                f"PAYMENTS\nreceipt | client | amount | method\n{pr}\n\n"
                f"APPOINTMENT BOOK\ndate | patient | reason | status\n{ab}\n\n"
                f"BUDGET\n{pl} = {ptxt}\n{al} = {atxt}\n{note}")
    else:
        text = (f"Hi Dr. Imani,\n\nBelow are this period's records from {clinic}. Can you turn them into "
                f"the usual summary?\n\nAppointment list:\n{ab}\n\nClient payments:\n{pr}\n\n"
                f"Budget: {pl} was {ptxt} and {al} came to {atxt}.\n\n{note}")
    return {"id": f"d-s{seed}-t818-{n:02d}", "sample_no": 818, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n)))


if __name__ == "__main__":
    main()
