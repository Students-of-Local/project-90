import argparse
import hashlib
import json
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

CONSENT = {
    "signed": ["consent signed", "consent on file"],
    "missing": ["consent missing", "no consent"],
}
INTAKE = {
    "complete": ["intake complete"],
    "incomplete": ["intake incomplete", "intake pending"],
}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
REFERRALS = ["self-referred", "primary care physician", "school counselor", "employer assistance program", "court-ordered evaluation", "psychiatry clinic"]
CONCERNS = ["persistent low mood", "panic episodes", "work-related burnout", "grief after a family loss", "sleep disruption", "social anxiety", "trauma symptoms", "anger management"]
STYPES = ["individual CBT", "individual therapy", "supportive counseling", "psychotherapy 50 min", "skills session"]
REPORTS = ["progress summary", "discharge summary", "referral update letter", "treatment plan review", "insurance utilization report"]


def rr(seed, n, tag, m):
    d = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(d[:12], 16) % m


def fmt_date(d, style):
    if style == 0:
        return d.isoformat()
    if style == 1:
        return f"{d.month:02d}/{d.day:02d}/{d.year}"
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def make_id(seed, n):
    k = rr(seed, n, "idf", 4)
    if k == 0:
        return f"C-{rr(seed, n, 'idn', 9000) + 1000}"
    if k == 1:
        return f"PT{rr(seed, n, 'idn', 90000) + 10000}"
    if k == 2:
        return f"MH-{23 + rr(seed, n, 'idy', 3)}-{rr(seed, n, 'idn', 900) + 100}"
    return f"K{rr(seed, n, 'idn', 9000) + 1000}"


def build(seed, n):
    r = lambda tag, m: rr(seed, n, tag, m)
    mode = r("mode", 8)
    if mode == 0:
        sch = r("s", 20) + 4
        att = sch
    elif mode == 1:
        sch = r("s", 20) + 2
        att = 0
    elif mode == 2:
        sch = 1 + r("s", 3)
        att = r("a", sch + 1)
    else:
        sch = 6 + r("s", 19)
        att = max(0, min(sch, round(sch * (40 + r("p", 56)) / 100)))
    if n == 0 and seed == 0:
        sch, att = 12, 9

    dec = (Decimal(att) * 100 / Decimal(sch)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    rate = float(dec)
    if rate == int(rate):
        rate_num = str(int(rate))
    else:
        rate_num = str(rate)
    rate_txt = rate_num + ("%" if r("pc", 2) == 0 else " percent")

    k = (n + seed) % 4
    consent = "signed" if k in (0, 1) else "missing"
    intake = "complete" if k in (0, 2) else "incomplete"
    c_phrase = CONSENT[consent][r("cp", 2)]
    i_opts = INTAKE[intake]
    i_phrase = i_opts[r("ip", len(i_opts))]

    cid = make_id(seed, n)

    # which sessions attended
    order = sorted(range(sch), key=lambda i: hashlib.sha256(f"{seed}-{n}-o{i}".encode()).hexdigest())
    att_set = set(order[:att])
    start = date(2024, 1, 1) + timedelta(days=r("d", 200))
    ds = r("df", 3)
    rows = []
    cur = start
    for i in range(sch):
        if i in att_set:
            st = ["attended", "present", "attended"][r(f"st{i}", 3)]
        else:
            st = ["no-show", "cancelled by client", "no-show"][r(f"st{i}", 3)]
        rows.append((fmt_date(cur, ds), STYPES[r("ty", len(STYPES))], st))
        cur = cur + timedelta(days=7 + r(f"j{i}", 3))
    period = f"{fmt_date(start, ds)} to {fmt_date(cur, ds)}"

    layout = r("lay", 4)
    first = r("first", 2) == 0
    if first:
        head = f"{cid} - outpatient session log, {period}"
    else:
        head = [
            f"Outpatient session log for client {cid}, {period}",
            f"Clinic scheduling export, period {period}, client {cid}",
            f"Quarterly chart review prepared for {cid} covering {period}",
            f"Session log (counseling service) - patient file {cid} - {period}",
        ][r("hd", 4)]

    if layout == 0:
        log = "\n".join(f"{d} | {t} | {s}" for d, t, s in rows)
    elif layout == 1:
        log = "\n".join(f"#{i + 1} {d} {t}: {s}" for i, (d, t, s) in enumerate(rows))
    elif layout == 2:
        log = "\n".join(f"- {d}, {s} ({t})" for d, t, s in rows)
    else:
        log = "Date; Type; Status\n" + "\n".join(f"{d}; {t}; {s}" for d, t, s in rows)

    sm = r("sum", 3)
    if sm == 0:
        summary = f"Summary: {att} of {sch} scheduled sessions attended, attendance {rate_txt}."
    elif sm == 1:
        summary = f"Att {att} / Sched {sch}; att rate {rate_txt}."
    else:
        summary = (f"Over the period the client was scheduled for {sch} sessions and attended {att}, "
                   f"an attendance rate of {rate_txt}.")

    ref = REFERRALS[r("ref", len(REFERRALS))]
    con = CONCERNS[r("con", len(CONCERNS))]
    phq = r("phq", 25)
    intake_block = f"Intake packet: referral source {ref}; presenting concern {con}; PHQ-9 total {phq}."
    pw = r("pw", 3)
    if pw == 0:
        paper = f"Paperwork check: {c_phrase}; {i_phrase}."
    elif pw == 1:
        paper = f"Front desk note - {i_phrase}, {c_phrase}."
    else:
        paper = f"Records status for the chart: {c_phrase} and {i_phrase}."

    extra = []
    if r("bal", 2) == 0:
        amt = 150 * (r("balm", 12) + 1) + 50
        extra.append("Account balance: $" + (f"{amt:,}" if r("bc", 2) == 0 else str(amt)) + ".")
    report = f"Report requested: {REPORTS[r('rep', len(REPORTS))]}, due within {5 + r('due', 20)} days."

    blocks = [head, log, summary, intake_block, paper] + extra + [report]
    if layout == 3:
        blocks = [head, intake_block, log, summary, paper] + extra + [report]
    text = "\n".join(blocks)

    facts = {
        "client_id": cid,
        "sessions_attended": att,
        "sessions_scheduled": sch,
        "attendance_rate": rate,
        "paperwork": {"consent_form": consent, "intake_status": intake},
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        bump = 0
        while key in seen:
            bump += 1
            text = text + "\nChart ref " + str(bump)
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t571-{n:02d}", "sample_no": 571, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
