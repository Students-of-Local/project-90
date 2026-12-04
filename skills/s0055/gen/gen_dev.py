import argparse
import hashlib
import json
from datetime import date, timedelta

SAMPLE_NO = 55

CUES = {
    'clinic_visit': ['clinic visit', 'outpatient visit'],
    'procedure': ['procedure'],
    'inpatient_stay': ['inpatient stay', 'admission'],
}

CLINIC_STATIC = ['Interim Follow-up', 'Safety Follow-up', 'Pharmacokinetic Sampling Visit',
                 'End of Treatment Visit', 'Early Efficacy Review', 'Dose Titration Visit',
                 'Long-term Follow-up Visit']
PROC = ['Liver Biopsy', 'Cardiac MRI', 'Bone Density Scan', 'Echocardiogram', 'Skin Punch Biopsy',
        'Lumbar Puncture', 'Colonoscopy', 'Retinal Imaging', 'Pulmonary Function Test',
        'Leukapheresis', 'Bronchoscopy', 'Tumor CT Scan']
INP = ['Observation Stay', 'Dose Escalation Admission', 'PK Inpatient Confinement',
       'Overnight Monitoring', 'Sleep Study Admission', 'Infusion Admission',
       'Cardiac Telemetry Stay']
PREFIXES = ['S-', 'SUB-', 'RC-', 'P-', 'CR-']


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def i(self, m):
        h = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).digest()
        self.k += 1
        return int.from_bytes(h[:8], 'big') % m

    def pick(self, seq):
        return seq[self.i(len(seq))]

    def chance(self, p):
        return self.i(100) < p

    def shuffle(self, seq):
        for j in range(len(seq) - 1, 0, -1):
            k = self.i(j + 1)
            seq[j], seq[k] = seq[k], seq[j]
        return seq


def dd(n):
    return f"{n} day" + ("" if n == 1 else "s")


def nn(n):
    return f"{n} night" + ("" if n == 1 else "s")


def build_visits(r):
    types = ['clinic_visit', 'procedure', 'inpatient_stay']
    if r.chance(12):
        count = 2
    else:
        count = 3 + r.i(4)
    seq = r.shuffle(types[:])
    while len(seq) < count:
        seq.append(r.pick(types))
    seq = r.shuffle(seq[:count])
    visits = []
    used = set()
    last = 0
    for t in seq:
        name = None
        day = None
        for _ in range(20):
            if t == 'clinic_visit':
                kind = r.i(4)
                if kind == 0:
                    w = last // 7 + 1 + r.i(3)
                    day = 7 * w
                    name = f"Week {w} Clinic Visit"
                elif kind == 1:
                    day = last + 3 + r.i(25)
                    name = f"Day {day} Safety Check"
                else:
                    day = last + 3 + r.i(25)
                    name = r.pick(CLINIC_STATIC)
            elif t == 'procedure':
                day = last + 2 + r.i(25)
                name = r.pick(PROC)
            else:
                day = last + 3 + r.i(30)
                name = r.pick(INP)
            if name not in used:
                break
        if name in used:
            name = name + " Repeat"
        used.add(name)
        if not visits:
            day = max(day, 3 + r.i(12))
        last = day
        x = r.i(100)
        if x < 18:
            b, a = 0, 0
        elif x < 62:
            k = 1 + r.i(5)
            b, a = k, k
        else:
            b, a = r.i(6), r.i(6)
        b = min(b, day)
        nights = 1 + r.i(5) if t == 'inpatient_stay' else 0
        visits.append({'name': name, 'visit_type': t, 'day': day, 'window_before': b,
                       'window_after': a, 'nights': nights})
    return visits


def make_closed(r, base, visits):
    closed = set()
    blocked = False
    for v in visits:
        t = base + timedelta(days=v['day'])
        b = v['window_before']
        a = v['window_after']
        m = r.i(10)
        if m < 3:
            pass
        elif m < 6:
            closed.add(t)
        elif m < 8:
            side = 1 if a >= b else -1
            L = a if side > 0 else b
            if L == 0:
                closed.add(t)
            else:
                k = r.i(L)
                for j in range(k + 1):
                    closed.add(t + timedelta(days=side * j))
        elif m == 8 or m == 9:
            if (not blocked) and a + b <= 4 and r.chance(70):
                blocked = True
                for j in range(-b, a + 1):
                    closed.add(t + timedelta(days=j))
            else:
                closed.add(t)
    span = visits[-1]['day'] + 10
    extra = 1 + r.i(2)
    for _ in range(extra):
        closed.add(base + timedelta(days=1 + r.i(span)))
    while len(closed) < 2:
        closed.add(base + timedelta(days=1 + r.i(span)))
    return [d.isoformat() for d in sorted(closed)]


def tp(r, t):
    return r.pick(CUES[t])


def closing_line(r, closed):
    s = ', '.join(closed)
    return r.pick([
        f"Site calendar - closed dates: {s}",
        f"Facility closures (holidays, maintenance): {s}",
        f"The unit cannot book anything on these dates: {s}",
    ])


def lay_table(r, f, site, ver):
    sid, base, closed, visits = f['subject_id'], f['baseline_date'], f['closed_dates'], f['visits']
    cols = ['type', 'day', 'wb', 'wa', 'nights']
    if r.chance(40):
        cols.append('fee')
    r.shuffle(cols)
    heads = {
        'type': ['Type', 'Visit type', 'Category'],
        'day': ['Study day', 'Target day', 'Day'],
        'wb': ['Window before', 'Days early', 'Win before'],
        'wa': ['Window after', 'Days late', 'Win after'],
        'nights': ['Nights', 'Overnights', 'Inpatient nights'],
        'fee': ['Fee', 'Payment'],
    }
    lbl = r.pick(['Baseline date (Day 0)', 'Day 0 / baseline', 'Baseline'])
    pre = r.i(3)
    if pre == 0:
        head0 = f"ENROLLMENT RECORD\nSubject ID: {sid}\n{lbl}: {base}\nSite: {site}  Protocol version {ver}"
    elif pre == 1:
        head0 = f"{sid} - enrollment summary\nSite {site}; {lbl}: {base}"
    else:
        head0 = f"Visit planning sheet for participant {sid} (site {site}).\n{lbl}: {base}"
    namehead = r.pick(['Visit', 'Assessment', 'Visit name'])
    head = ' | '.join([namehead] + [r.pick(heads[c]) for c in cols])
    commas = r.chance(50)
    rows = []
    for v in visits:
        cells = [v['name']]
        for c in cols:
            if c == 'type':
                cells.append(tp(r, v['visit_type']))
            elif c == 'day':
                cells.append(str(v['day']))
            elif c == 'wb':
                cells.append(str(v['window_before']))
            elif c == 'wa':
                cells.append(str(v['window_after']))
            elif c == 'nights':
                cells.append(str(v['nights']))
            else:
                fee = 150 + r.i(4700)
                cells.append(f"${fee:,}" if commas else f"${fee}")
        rows.append(' | '.join(cells))
    notes = r.pick(['', '\nNote: transport vouchers are arranged for inpatient visits.',
                    '\nCoordinator note: subject prefers morning slots.'])
    return (head0 + "\n\nSchedule of assessments\n" + head + "\n" + "\n".join(rows) + "\n\n"
            + closing_line(r, closed) + notes)


def nstr(r, n):
    if n == 0:
        return r.pick(['no overnight stay (0 nights)', '0 nights'])
    return r.pick([f"an overnight stay of {nn(n)}", f"{nn(n)} in the unit"]) if n > 1 else "1 night in the unit"


def lay_prose(r, f, site, ver):
    sid, base, closed, visits = f['subject_id'], f['baseline_date'], f['closed_dates'], f['visits']
    o = r.i(3)
    if o == 0:
        op = f"{sid} was enrolled at site {site} and reached baseline on {base}, which counts as Day 0 of the study."
    elif o == 1:
        op = f"Please plan the study visits for subject {sid}, whose baseline date (Day 0) is {base}."
    else:
        op = f"For participant {sid} at site {site}, Day 0 (the baseline date) falls on {base}."
    parts = [op, "The protocol schedule of assessments contains the following."]
    for v in visits:
        t = tp(r, v['visit_type'])
        b, a, d = v['window_before'], v['window_after'], v['day']
        ns = nstr(r, v['nights'])
        s = r.i(3)
        if s == 0:
            parts.append(f"The {v['name']} is a {t} set for study day {d}; it may be done {dd(b)} before or {dd(a)} after that day, and it involves {ns}.")
        elif s == 1:
            parts.append(f"{v['name']} ({t}): target day {d}, window of {dd(b)} before and {dd(a)} after, {ns}.")
        else:
            parts.append(f"Then the {v['name']}, listed as {t} on day {d} (earliest {dd(b)} before, latest {dd(a)} after the target), {ns}.")
    c = ', '.join(closed)
    parts.append(r.pick([f"The site calendar lists these closed dates: {c}.",
                         f"Nothing can be booked at the site on these dates: {c}."]))
    return " ".join(parts)


def lay_packet(r, f, site, ver):
    sid, base, closed, visits = f['subject_id'], f['baseline_date'], f['closed_dates'], f['visits']
    lbl = r.pick(['Baseline date (Day 0)', 'Day 0 / baseline', 'Baseline'])
    who = r.pick(['Subject ID', 'Participant', 'Subject'])
    out = []
    if r.chance(35):
        out.append(f"{sid} / scheduling packet")
    out.append("=== ENROLLMENT RECORD ===")
    out.append(f"{who}: {sid}")
    out.append(f"{lbl}: {base}")
    out.append(f"Site: {site}")
    out.append("")
    out.append("=== PROTOCOL SCHEDULE OF ASSESSMENTS (excerpt) ===")
    style = r.i(2)
    for k, v in enumerate(visits, 1):
        t = tp(r, v['visit_type'])
        b, a, d, n = v['window_before'], v['window_after'], v['day'], v['nights']
        if style == 0:
            out.append(f"V{k}: {v['name']} - {t} - Day {d} - window {dd(b)} before / {dd(a)} after - {nn(n)}")
        else:
            out.append(f"{k}. {v['name']} [{t}] target Day {d}; may occur up to {dd(b)} before and up to {dd(a)} after; stay: {nn(n)}")
    out.append("")
    out.append(r.pick(["=== SITE OPERATIONS MEMO ===", "=== FACILITIES NOTICE ==="]))
    out.append(r.pick(["Closed dates: ", "Site closed on: ", "No bookings possible on: "]) + ', '.join(closed))
    out.append(r.pick(["Reminder: send the visit calendar to the subject after booking.",
                       "Reminder: inpatient beds are shared with the cardiology ward.",
                       "Reminder: confirm every booking with the principal investigator."]))
    return "\n".join(out)


def make_case(seed, idx, attempt):
    r = R(seed, SAMPLE_NO * 1000 + idx * 10 + attempt)
    sid = f"{r.pick(PREFIXES)}{1000 + r.i(9000)}"
    base = date(2025, 9, 1) + timedelta(days=r.i(640))
    visits = build_visits(r)
    closed = make_closed(r, base, visits)
    facts = {'subject_id': sid, 'baseline_date': base.isoformat(),
             'closed_dates': closed, 'visits': visits}
    site = 10 + r.i(80)
    ver = 1 + r.i(5)
    layout = (idx + seed) % 3
    if layout == 0:
        text = lay_table(r, facts, site, ver)
    elif layout == 1:
        text = lay_prose(r, facts, site, ver)
    else:
        text = lay_packet(r, facts, site, ver)
    return text, facts


def norm(s):
    return ' '.join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    seen = set()
    for idx in range(args.per_task):
        for attempt in range(10):
            text, facts = make_case(args.seed, idx, attempt)
            if norm(text) not in seen:
                break
        seen.add(norm(text))
        row = {'id': f"d-s{args.seed}-t{SAMPLE_NO}-{idx:02d}", 'sample_no': SAMPLE_NO,
               'input': text, 'facts': facts}
        print(json.dumps(row))


if __name__ == '__main__':
    main()
