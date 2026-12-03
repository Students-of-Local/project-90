import argparse
import hashlib
import json

CLASSES = ["residential", "commercial", "industrial"]
CUES = {
    "residential": ["residential", "single-family", "home"],
    "commercial": ["commercial", "business"],
    "industrial": ["industrial", "manufacturing"],
}
PIPES = {
    "residential": ["3/4", "1"],
    "commercial": ["2", "3", "4"],
    "industrial": ["6", "8", "10"],
}
PERIODS = [
    ("Jan 5", "Feb 4"), ("Feb 3", "Mar 5"), ("Mar 6", "Apr 4"), ("Apr 7", "May 6"),
    ("May 4", "Jun 3"), ("Jun 5", "Jul 6"), ("Jul 8", "Aug 7"), ("Aug 5", "Sep 4"),
    ("Sep 6", "Oct 5"), ("Oct 4", "Nov 3"), ("Nov 5", "Dec 4"), ("Dec 3", "Jan 2"),
]
STREETS = ["Alder Way", "Birchwood Lane", "Cedar Court", "Dunmore Road", "Elm Terrace",
           "Fairview Drive", "Granite Street", "Harbor Loop", "Ivy Park Road", "Juniper Row"]


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()[:12], 16)


def fmt_t(t, comma):
    ip = t // 10
    s = f"{ip:,}" if comma else str(ip)
    return f"{s}.{t % 10}"


def fmt_h(v, dollar=True):
    s = f"{v // 100}.{v % 100:02d}"
    return "$" + s if dollar else s


def fmt_int(v, comma):
    return f"{v:,}" if comma else str(v)


def build(seed, i):
    n = seed * 10 + i
    cls = CLASSES[n % 3]
    r = lambda tag, mod: H(seed, n, tag) % mod
    comma = r("comma", 2) == 0
    # usage and winter average (tenths of kgal)
    if cls == "residential":
        used = 30 + r("used", 371)
        mode = r("mode", 3)
        if mode == 0:
            w = max(10, used - 5 - r("w", 96))
        elif mode == 1:
            w = used + 5 + r("w", 96)
        else:
            w = used
        rate = 350 + r("rate", 601)
        base = 800 + 25 * r("base", 109)
        cap = 400 + 25 * r("cap", 85)
        units = [10, 10, 15, 20][r("units", 4)]
    elif cls == "commercial":
        used = 200 + r("used", 5801)
        w = 0 if r("mode", 10) < 7 else 100 + r("w", max(1, used - 99))
        rate = 400 + r("rate", 501)
        base = 2500 + 25 * r("base", 261)
        cap = 600 + 25 * r("cap", 97)
        units = 15 + 5 * r("units", 22)
    else:
        used = 5000 + r("used", 85001)
        w = 0 if r("mode", 10) < 8 else 1000 + r("w", 4000)
        rate = 300 + r("rate", 501)
        base = 5000 + 25 * r("base", 801)
        cap = 800 + 50 * r("cap", 65)
        units = 50 + 10 * r("units", 56)
    facts = {
        "customer_class": cls,
        "metered_kgal": used / 10,
        "winter_avg_kgal": w / 10,
        "service_rate": rate / 100,
        "base_charge": base / 100,
        "capacity_rate": float(cap),
        "connection_units": units / 10,
    }
    cues = CUES[cls]
    cue = cues[r("cue", len(cues))]
    longu = r("unit", 2) == 0
    U = "thousand gallons" if longu else "kgal"
    edu = ["EDU", "equivalent units"][r("edu", 2)]
    usedS = fmt_t(used, comma)
    wS = fmt_t(w, comma)
    rateS = fmt_h(rate, r("d1", 2) == 0)
    baseS = fmt_h(base, True)
    capS = ("$" if r("d2", 2) == 0 else "") + fmt_int(cap, comma)
    if r("d3", 3) == 0:
        capS += ".00"
    unitsS = str(units // 10) if (units % 10 == 0 and r("d4", 2) == 0) else fmt_t(units, False)
    pipe = PIPES[cls][r("pipe", len(PIPES[cls]))]
    acct = f"{10 + r('a1', 90)}-{1000 + r('a2', 9000)}-{10 + r('a3', 90)}"
    m1, m2 = PERIODS[r("per", len(PERIODS))]
    street = STREETS[r("st", len(STREETS))]
    prev_t = 1000 + r("prev", 900000)
    prev = fmt_t(prev_t, True)
    cur = fmt_t(prev_t + used, True)
    yr = 2020 + r("yr", 6)
    ask = [
        "Prepare the data needed to calculate the sewer service charge and capacity fee.",
        "Please get the billing data ready for the sewer service charge and the capacity fee.",
        "Task: prepare the data to calculate sewer service charges and capacity fees for this account.",
    ][r("ask", 3)]
    t = (n + n // 3) % 6
    if t == 0:
        text = (f"Sewer billing worksheet, account {acct}. Customer class: {cue}. "
                f"Billing period {m1} to {m2}: meter read {prev} to {cur}, {usedS} {U} metered. "
                f"Winter average monthly use on file: {wS} {U}. "
                f"Fee schedule: sewer service rate {rateS} per {U}, fixed monthly base charge {baseS}. "
                f"Capacity fee {capS} per {edu if edu != 'EDU' else 'equivalent unit'}; the {pipe}-inch service connection is rated at {unitsS} {edu}. {ask}")
    elif t == 1:
        text = (f"UTILITY CUSTOMER RECORD\nAcct: {acct}\nClass: {cue}\nService address: {street}\n"
                f"Meter size: {pipe} in\nPrior read: {prev}  Current read: {cur}\n"
                f"Billing period usage (metered): {usedS} {U}\nWinter avg monthly use: {wS} {U}\n"
                f"--- Sewer fee schedule FY{yr} ---\nVolume rate: {rateS} per {U}\n"
                f"Monthly base: {baseS}\nCapacity fee: {capS} per {edu}\n"
                f"Connection size: {unitsS} {edu}\n{ask}")
    elif t == 2:
        text = (f"Hi, can you get the numbers ready for the {cue} account on {street}? "
                f"The meter shows {usedS} {U} for {m1} - {m2} (reads {prev} then {cur}). "
                f"The winter average is {wS} {U}. Current sewer rate is {rateS} per {U} "
                f"plus a {baseS} base charge each month. Capacity fee is {capS} per {edu} "
                f"and the {pipe}-inch tap is sized at {unitsS} {edu}. Thanks! {ask}")
    elif t == 3:
        text = (f"Acct | Class | Period | Metered ({U}) | Winter avg ({U}) | Meter size\n"
                f"{acct} | {cue} | {m1}-{m2} | {usedS} | {wS} | {pipe} in\n\n"
                f"Rate sheet FY{yr}\nSewer service rate: {rateS} per {U}\n"
                f"Base charge per month: {baseS}\nCapacity fee: {capS} per unit of connection size\n"
                f"Connection size for this account: {unitsS} {edu}\n{ask}")
    elif t == 4:
        text = (f"Capacity fee and service charge review, permit file {acct}. The {cue} customer at {street} "
                f"has a {pipe}-inch connection counted as {unitsS} {edu}. Ordinance excerpt, sewer section: "
                f"capacity fee {capS} per unit; volume charge {rateS} per {U} of billable use; "
                f"fixed base charge {baseS} per month. Latest billing period ({m1} to {m2}) metered use was "
                f"{usedS} {U}; winter average use is {wS} {U}. {ask}")
    else:
        text = (f"Field note, {m2}: inspected the {cue} service at {street}, acct {acct}. "
                f"Meter register went from {prev} to {cur}, so use for the period was {usedS} {U}. "
                f"Winter average (from the Dec-Feb reads) is {wS} {U}. Connection: {pipe}-inch, {unitsS} {edu}. "
                f"Rates from the current schedule: {rateS} per {U} sewer service, {baseS} monthly base, "
                f"{capS} capacity fee per unit. {ask}")
    return {"id": f"d-s{seed}-t204-{i:02d}", "sample_no": 204, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        print(json.dumps(build(a.seed, i)))


main()
