import argparse
import hashlib
import json

NL = chr(10)

FIRST = ['Dana', 'Marcus', 'Priya', 'Tobias', 'Lucia', 'Henrik', 'Amara', 'Jonas', 'Keiko', 'Rafael',
         'Noor', 'Gwen', 'Dmitri', 'Imani', 'Bruno', 'Selene', 'Corwin', 'Talia', 'Emeka', 'Odette',
         'Pavel', 'Rosalind', 'Mateo', 'Yara', 'Silas', 'Ingrid', 'Tomas', 'Leena', 'Quinn', 'Harlan']
LAST = ['Whitfield', 'Ortega', 'Rennick', 'Nakamura', 'Halvorsen', 'Okafor', 'Delacroix', 'Brandt', 'Castellano',
        'Lindqvist', 'Mbeki', 'Pruitt', 'Vasquez', 'Thorne', 'Abernathy', 'Kowalczyk', 'Fairbanks', 'Idowu',
        'Moreau', 'Strand', 'Lopez-Ruiz', 'Garrity', 'Sandoval', 'Petrov', 'Hargrove', 'Tanaka', 'Ellison',
        'Navarro', 'Birch', 'Quintero']
OFFICES = ['Hartwell County Clerk', 'Brindle City Licensing Office', 'Marlow Municipal Court Clerk Office',
           'Orrin Township Clerk', 'Pellam Borough Licensing Desk', 'Riverton County Probate and Licensing Office']
TYPES = [
    ('Marriage License', [35.0, 40.0, 60.0, 75.0], [0.0, 0.5]),
    ('Business License', [150.0, 175.0, 225.0, 1200.0], [0.0, 1.0, 2.0]),
    ('Dog License', [12.5, 18.5, 20.0, 25.0], [0.0, 0.5]),
    ('Liquor License', [750.0, 1250.0, 1500.0], [1.0, 2.0, 3.0]),
    ('Taxi Operator License', [200.0, 325.0, 480.0], [0.5, 1.0]),
    ('Contractor License', [300.0, 450.0, 1100.0], [2.0, 3.0]),
    ('Street Vendor License', [85.0, 95.0, 120.0], [0.5, 1.0]),
    ('Fishing License', [25.0, 45.0], [0.5, 1.0]),
    ('Firearm Carry License', [100.0, 140.0, 220.0], [1.0, 2.0]),
    ('Kennel License', [60.0, 90.0, 135.0], [0.5, 1.0, 2.0]),
]
MISS_POOL = ['signature', 'phone number', 'mailing address', 'ID number', 'employer name',
             'emergency contact', 'witness signature', 'parcel number']
INC_POOL = ['DOB vs stated age', 'ZIP vs city', 'signature date precedes form date',
            'residency start date vs stated years', 'ID expiry before application date',
            'business address vs mailing county']
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
LS = [
    dict(age='Age', miss='Required fields left blank', inc='Fields conflicting with other entries',
         res='Years of residency', resreq='Minimum residency (years)', paid='Fee paid',
         req='Fee required', status='Status'),
    dict(age='Age (yrs)', miss='Blank required fields', inc='Inconsistent fields',
         res='Residency (yrs)', resreq='Min. residency (yrs)', paid='Amount received',
         req='Fee due', status='Application status'),
    dict(age='Stated age', miss='Missing required items', inc='Cross-check conflicts',
         res='Years resident in jurisdiction', resreq='Residency requirement (years)',
         paid='Payment on receipt', req='Scheduled fee', status='Recorded status'),
]
HDR = [
    dict(age='age', miss='blank_req', inc='conflicts', res='res_yrs', paid='paid'),
    dict(age='age_yrs', miss='missing_n', inc='mismatch_n', res='yrs_resident', paid='fee_pd'),
]
CUES = {'submitted': ['submitted', 'filed'], 'withdrawn': ['withdrawn', 'cancelled by applicant']}


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def u(self):
        h = hashlib.sha256(f'{self.seed}-{self.n}-{self.k}'.encode()).digest()
        self.k += 1
        return int.from_bytes(h[:8], 'big')

    def pick(self, L):
        return L[self.u() % len(L)]

    def rint(self, a, b):
        return a + self.u() % (b - a + 1)

    def chance(self, p):
        return self.u() % 1000 < p * 1000

    def shuffle(self, L):
        L = list(L)
        for i in range(len(L) - 1, 0, -1):
            j = self.u() % (i + 1)
            L[i], L[j] = L[j], L[i]
        return L


def money(x, comma, cents):
    if abs(x - round(x)) < 1e-9:
        iv = int(round(x))
        s = f'{iv:,}' if comma else str(iv)
        if cents:
            s += '.00'
    else:
        s = f'{x:,.2f}' if comma else f'{x:.2f}'
    return '$' + s


def fdate(y, m, d, k):
    if k == 0:
        return f'{y}-{m:02d}-{d:02d}'
    if k == 1:
        return f'{m:02d}/{d:02d}/{y}'
    return f'{d} {MONTHS[m - 1]} {y}'


def plural(k, w):
    return f'{k} {w}' + ('' if k == 1 else 's')


def build(seed, i):
    r = R(seed, i)
    sc = (i + 3 * seed) % 8
    name = r.pick(FIRST) + ' ' + r.pick(LAST)
    t = r.pick(TYPES)
    ltype = t[0]
    fee_req = r.pick(t[1])
    res_opts = t[2]
    if sc == 3:
        res_opts = [x for x in res_opts if x > 0]
    res_req = r.pick(res_opts)
    if sc == 5:
        age = r.pick([15, 16, 17, 17])
    elif sc == 6:
        age = 18
    else:
        age = r.pick(list(range(19, 80)))
    miss = 0
    inc = 0
    if sc == 1:
        miss = r.rint(1, 4)
    elif sc == 2:
        inc = r.rint(1, 3)
    elif sc == 7:
        miss = r.rint(1, 3)
        inc = r.rint(1, 2)
    elif sc in (3, 4, 5) and r.chance(0.2):
        miss = 1
    # residency
    if sc == 3 or (sc == 7 and res_req > 0 and r.chance(0.5)):
        res_years = max(0.0, res_req - r.pick([0.5, 1.0]))
        if res_years >= res_req:
            res_years = 0.0
    elif sc == 6:
        res_years = res_req
    else:
        res_years = res_req + r.pick([0.0, 0.5, 1.0, 2.5, 6.0])
    # fee
    if sc == 4 or (sc == 7 and r.chance(0.5)):
        fee_paid = r.pick([0.0, round(fee_req * 0.5, 2)])
    elif sc == 6:
        fee_paid = fee_req
    elif r.chance(0.2):
        fee_paid = fee_req + 5.0
    else:
        fee_paid = fee_req
    status = 'withdrawn' if (i + seed) % 5 in (1, 3) else 'submitted'
    cue = r.pick(CUES[status])
    comma = r.chance(0.5)
    cents = r.chance(0.4)
    miss_list = r.shuffle(MISS_POOL)[:miss]
    inc_list = r.shuffle(INC_POOL)[:inc]
    dfk = r.rint(0, 2)
    dm, dd = r.rint(1, 8), r.rint(1, 28)
    dy = 2024 - age - (r.rint(3, 6) if 'DOB vs stated age' in inc_list else 0)
    am, ad = r.rint(9, 12), r.rint(1, 28)
    others = [x for x in TYPES if x[0] != ltype]
    others = r.shuffle(others)[:3]
    rules = [(ltype, fee_req, res_req)] + [(o[0], r.pick(o[1]), r.pick(o[2])) for o in others]
    rules = r.shuffle(rules)
    c = dict(
        r=r, name=name, ltype=ltype, age=age, miss=miss, inc=inc, res=res_years, res_req=res_req,
        paid=fee_paid, req=fee_req, status=status, cue=cue, comma=comma, cents=cents,
        L=r.pick(LS), H=r.pick(HDR), office=r.pick(OFFICES), nf=r.chance(0.5),
        miss_list=miss_list, inc_list=inc_list, dob=fdate(dy, dm, dd, dfk),
        date=fdate(2024, am, ad, dfk), app_no=f'{seed}{i:02d}{r.rint(100, 999)}',
        rc=f'R-{r.rint(1000, 9999)}', rules=rules,
    )
    c['m'] = lambda x: money(x, comma, cents)
    c['facts'] = dict(
        applicant_name=name, license_type=ltype, age=age, required_fields_missing=miss,
        fields_inconsistent=inc, residency_years=float(res_years), residency_required=float(res_req),
        fee_paid=float(fee_paid), fee_required=float(fee_req), status=status)
    return c


def lay_a(c):
    L = c['L']
    r = c['r']
    m = c['m']
    rows = [
        (L['age'], str(c['age']), r.pick(['as entered', 'per form', 'stated by applicant'])),
        ('Date of birth', c['dob'], ''),
        (L['miss'], str(c['miss']), ', '.join(c['miss_list']) if c['miss_list'] else 'none'),
        (L['inc'], str(c['inc']), ', '.join(c['inc_list']) if c['inc_list'] else 'none'),
        (L['res'], f"{c['res']:.1f}", 'stated on form'),
        (L['paid'], m(c['paid']), 'receipt ' + c['rc']),
        (L['status'], c['cue'], ''),
    ]
    rows = [('Applicant', c['name'], ''), ('License requested', c['ltype'], '')] + r.shuffle(rows)
    if c['nf']:
        head = f"{c['name']} | {c['ltype']} | intake record {c['app_no']}"
    else:
        head = f"{c['office']} - license intake record {c['app_no']}"
    out = [head, f"Received {c['date']}; entered at the front counter", '']
    out.append('Field                                    | Entry                  | Clerk note')
    for a, b, n in rows:
        out.append(f'{a:<40} | {b:<22} | {n}'.rstrip())
    out.append('')
    out.append('Fee and residency schedule (excerpt)')
    out.append(f"License type           | {L['req']} | {L['resreq']}")
    for t, fee, rs in c['rules']:
        out.append(f'{t:<22} | {m(fee)} | {rs:.1f}')
    return NL.join(out)


def lay_b(c):
    r = c['r']
    m = c['m']
    if c['nf']:
        s1 = f"{c['name']} applied for a {c['ltype']} at the {c['office']} on {c['date']}, application {c['app_no']}."
    else:
        s1 = f"At the {c['office']} on {c['date']}, application {c['app_no']} for a {c['ltype']} was taken in from {c['name']}."
    agep = r.pick([f"The form gives the applicant age as {c['age']}",
                   f"The applicant states an age of {c['age']}"])
    s2 = f"{agep}, reports {c['res']:.1f} years of residency in the jurisdiction, and lists a date of birth of {c['dob']}."
    mt = f"{plural(c['miss'], 'required field')} left blank"
    if c['miss_list']:
        mt += ' (' + ', '.join(c['miss_list']) + ')'
    it = f"{plural(c['inc'], 'field')} conflicting with other entries"
    if c['inc_list']:
        it += ' (' + ', '.join(c['inc_list']) + ')'
    s3 = f'On review the clerk counted {mt}, and {it}.'
    s4 = r.pick([
        f"The cashier collected {m(c['paid'])} against a required fee of {m(c['req'])} (receipt {c['rc']}).",
        f"Receipt {c['rc']} shows {m(c['paid'])} received; the schedule fee for this license is {m(c['req'])}."])
    rl = '; '.join(f'{t} - fee {m(fee)}, minimum residency {rs:.1f} years' for t, fee, rs in c['rules'])
    s5 = 'The ordinance excerpt on the desk reads: ' + rl + '.'
    s6 = r.pick([f"The log records the application status as {c['cue']}.",
                 f"Status on the log: {c['cue']}."])
    mid = r.shuffle([s2, s3, s4])
    tail = r.shuffle([s5, s6])
    return ' '.join([s1] + mid + tail)


def lay_c(c):
    r = c['r']
    m = c['m']
    d1 = NL.join([
        'APPLICATION FORM (copy)',
        f"Name: {c['name']}",
        f"License type: {c['ltype']}",
        f"Date of birth: {c['dob']}",
        f"Age: {c['age']}",
        f"Years living in jurisdiction: {c['res']:.1f}",
        f"Date received: {c['date']}"])
    d2 = NL.join([
        'CASHIER RECEIPT',
        f"Receipt {c['rc']}, application {c['app_no']}",
        f"{c['ltype']} - amount received {m(c['paid'])}"])
    d3 = NL.join(['ORDINANCE EXCERPT - fees and residency'] + [
        f'{t}: fee {m(fee)}; minimum residency {rs:.1f} years' for t, fee, rs in c['rules']])
    d4 = NL.join([
        'CLERK CHECKLIST',
        f"Required fields left blank: {c['miss']}" + (' (' + ', '.join(c['miss_list']) + ')' if c['miss_list'] else ' (none)'),
        f"Entries conflicting with other fields: {c['inc']}" + (' (' + ', '.join(c['inc_list']) + ')' if c['inc_list'] else ' (none)'),
        f"Status: {c['cue']}"])
    docs = r.shuffle([d1, d2, d3, d4])
    if c['nf']:
        head = f"{c['name']} - {c['ltype']} - file {c['app_no']}"
    else:
        head = f"File {c['app_no']}: papers received at the {c['office']}"
    parts = [head]
    for k, d in enumerate(docs):
        parts.append(f'[{k + 1}]')
        parts.append(d)
    return (NL + '-----' + NL).join(parts[:1] + [NL.join(parts[k:k + 2]) for k in range(1, len(parts), 2)])


def lay_d(c):
    H = c['H']
    m = c['m']
    cols = ['app_id', 'applicant', 'license', 'received', 'dob', H['age'], H['miss'], H['inc'], H['res'], H['paid'], 'status']
    vals = [c['app_no'], c['name'], c['ltype'], c['date'], c['dob'], str(c['age']), str(c['miss']),
            str(c['inc']), f"{c['res']:.1f}", m(c['paid']), c['cue']]
    out = [f"{c['office']} - nightly intake export", ' | '.join(cols), ' | '.join(vals), '',
           'Codebook:',
           f"{H['miss']} = number of required fields left empty; {H['inc']} = number of fields contradicting another field on the form;",
           f"{H['res']} = years of residency stated; {H['paid']} = fee amount received in dollars; status = application status as recorded.",
           '', 'license | fee | min_res_yrs']
    for t, fee, rs in c['rules']:
        out.append(f'{t} | {m(fee)} | {rs:.1f}')
    fl = 'Intake flags: blank - ' + (', '.join(c['miss_list']) if c['miss_list'] else 'none')
    fl += '; conflicts - ' + (', '.join(c['inc_list']) if c['inc_list'] else 'none')
    out.append('')
    out.append(fl)
    return NL.join(out)


LAYOUTS = [lay_a, lay_b, lay_c, lay_d]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        c = build(a.seed, i)
        text = LAYOUTS[(i + a.seed) % 4](c)
        assert c['name'] in text and c['ltype'] in text and c['cue'] in text
        print(json.dumps({'id': f's-placeholder', 'sample_no': 1249, 'input': text, 'facts': c['facts']}
                         if False else
                         {'id': f'd-s{a.seed}-t1249-{i:02d}', 'sample_no': 1249, 'input': text,
                          'facts': c['facts']}))


if __name__ == '__main__':
    main()
