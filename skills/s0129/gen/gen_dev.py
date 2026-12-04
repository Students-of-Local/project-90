import argparse
import hashlib
import json

TASK_NO = 129

CUES = {
    'w2_wages': ['Form W-2', 'W-2 wages'],
    'business_income': ['1099-NEC', '1099-K', 'self-employment receipts'],
    'business_expense': ['business expense', 'business supplies', 'business mileage'],
    'interest_income': ['1099-INT', 'bank interest'],
    'dividend_income': ['1099-DIV', 'dividends'],
    'stock_sale': ['1099-B', 'stock sale proceeds'],
    'retirement_distribution': ['1099-R', 'IRA distribution', 'pension distribution'],
    'unemployment_comp': ['1099-G', 'unemployment compensation'],
    'social_security_benefits': ['SSA-1099', 'Social Security benefits'],
    'rental_income': ['rental income', 'rent received'],
    'rental_expense': ['rental expense', 'rental repairs'],
    'mortgage_interest': ['1098 mortgage interest statement', 'mortgage interest'],
    'property_tax': ['property tax'],
    'state_income_tax': ['state income tax paid'],
    'charitable_gift': ['charitable donation', 'donation receipt'],
    'tuition_paid': ['1098-T', 'tuition'],
    'childcare_expense': ['daycare', 'dependent care'],
    'student_loan_interest': ['1098-E', 'student loan interest'],
    'estimated_tax_payment': ['estimated tax payment', '1040-ES'],
}
TYPES = list(CUES.keys())

STATUS_CUES = {
    'single': ['Single', 'filing status: Single'],
    'married_joint': ['Married filing jointly', 'MFJ'],
    'head_of_household': ['Head of household', 'HOH'],
}

FIRST = ['Dana', 'Omar', 'Priya', 'Lucas', 'Mei', 'Tobias', 'Amara', 'Hector', 'Ingrid', 'Jamal',
         'Nadia', 'Rowan', 'Sofia', 'Victor', 'Yusuf', 'Elena', 'Kwame', 'Lena', 'Marcus', 'Noor']
LAST = ['Whitfield', 'Castellanos', 'Okafor', 'Lindqvist', 'Brennan', 'Tanaka', 'Moreau', 'Patel',
        'Kowalski', 'Abernathy', 'Delgado', 'Fairweather', 'Haldane', 'Ibarra', 'Jorgensen',
        'Nakamura', 'Oyelaran', 'Prescott', 'Quinlan', 'Redmond']
PREF = ['Brightwater', 'Pinecrest', 'Lakeview', 'Northgate', 'Eastfield', 'Summit', 'Marlow', 'Harbor',
        'Cedar', 'Ironwood', 'Maple', 'Riverside', 'Stonebridge', 'Westbrook', 'Granite', 'Willow',
        'Falcon', 'Juniper', 'Copperline', 'Alder', 'Tidewater', 'Bayfront', 'Oakmont', 'Sterling',
        'Redwood']

POOLS = {
    'w2_wages': ('pref', ['Dental Group', 'Logistics', 'Manufacturing Inc', 'Staffing Co', 'Health Partners', 'Foods LLC', 'School District', 'Freight Co']),
    'business_income': ('pref', ['Supply Co', 'Design Studio LLC', 'Marketplace Payments', 'Retail Co', 'Consulting Group', 'Media Inc']),
    'business_expense': ('pref', ['Stationery', 'Office Supply Co', 'Print Shop', 'Hardware', 'Software Inc', 'Auto Parts']),
    'interest_income': ('pref', ['Credit Union', 'Savings Bank', 'Community Bank', 'Federal Savings']),
    'dividend_income': ('pref', ['Brokerage', 'Investments', 'Fund Services', 'Capital Inc']),
    'stock_sale': ('pref', ['Securities', 'Brokerage Services', 'Trading Co']),
    'retirement_distribution': ('pref', ['Retirement Trust', 'Annuity Co', 'Plan Administrators']),
    'unemployment_comp': ('fixed', ['State Workforce Agency', 'Dept of Employment Security', 'Labor Benefits Office', 'Employment Insurance Division']),
    'social_security_benefits': ('fixed', ['Social Security Administration', 'Federal Benefits Office']),
    'rental_income': ('fixed', ['Unit 2B tenant', 'Duplex upstairs tenant', 'Unit 4 tenant', 'Garage tenant', 'Lakeside cabin tenant']),
    'rental_expense': ('pref', ['Plumbing', 'Roofing', 'Appliance Repair', 'Landscaping']),
    'mortgage_interest': ('pref', ['Home Loans', 'Mortgage Co', 'Lending Corp']),
    'property_tax': ('pref', ['County', 'County Treasurer', 'Township']),
    'state_income_tax': ('fixed', ['State Revenue Dept', 'State Dept of Revenue', 'State Tax Commission', 'Revenue Services Bureau']),
    'charitable_gift': ('pref', ['Food Bank', 'Library Fund', 'Animal Shelter', 'Community Church', 'Youth Alliance', 'Relief Fund']),
    'tuition_paid': ('pref', ['Community College', 'University', 'Technical Institute']),
    'childcare_expense': ('pref', ['Learning Center', 'Kids Academy', 'Early Care Co']),
    'student_loan_interest': ('pref', ['Loan Servicing', 'Student Aid Services', 'Education Finance']),
    'estimated_tax_payment': ('fixed', ['US Treasury EFTPS', 'IRS Direct Pay', 'Treasury Payment Portal']),
}

RANGES = {
    'w2_wages': (20000, 140000), 'business_income': (1500, 60000), 'business_expense': (80, 9000),
    'interest_income': (12, 3500), 'dividend_income': (40, 6000), 'stock_sale': (500, 45000),
    'retirement_distribution': (1000, 30000), 'unemployment_comp': (800, 9000),
    'social_security_benefits': (6000, 32000), 'rental_income': (6000, 30000),
    'rental_expense': (300, 8000), 'mortgage_interest': (2500, 18000), 'property_tax': (800, 9000),
    'state_income_tax': (500, 9000), 'charitable_gift': (50, 6000), 'tuition_paid': (1500, 12000),
    'childcare_expense': (800, 7000), 'student_loan_interest': (100, 2500),
    'estimated_tax_payment': (500, 8000),
}

NOTES = ['paper copy', 'portal upload', 'corrected copy requested', 'legible', 'client hand-delivered',
         'emailed PDF', 'copy B', 'stapled to cover sheet']
NOISE = ['Prior-year return: not provided', 'Photo ID verified at intake',
         'Engagement letter signed 2025-01-15', 'Client prefers refund by direct deposit',
         'Preparer to confirm e-file authorization', 'Intake call lasted 25 minutes']


class R:
    def __init__(self, key):
        self.key = key
        self.n = 0

    def i(self):
        self.n += 1
        return int(hashlib.sha256(f"{self.key}-{self.n}".encode()).hexdigest()[:12], 16)

    def r(self, m):
        return self.i() % m

    def c(self, lst):
        return lst[self.r(len(lst))]

    def p(self, x):
        return self.r(1000) < int(x * 1000)

    def shuffle(self, lst):
        lst = list(lst)
        for j in range(len(lst) - 1, 0, -1):
            q = self.r(j + 1)
            lst[j], lst[q] = lst[q], lst[j]
        return lst


def and_join(xs):
    xs = [str(x) for x in xs]
    if len(xs) == 1:
        return xs[0]
    return ', '.join(xs[:-1]) + ' and ' + xs[-1]


def make_date(r):
    m = 1 + r.r(3)
    d = 1 + r.r(28)
    if r.p(0.4):
        return f"{['Jan', 'Feb', 'Mar'][m - 1]} {d}"
    return f"2025-{m:02d}-{d:02d}"


def make_issuer(r, t, used):
    kind, lst = POOLS[t]
    for _ in range(40):
        if kind == 'pref':
            s = r.c(PREF) + ' ' + r.c(lst)
        else:
            s = r.c(lst)
        if s not in used:
            used.add(s)
            return s
    return None


def make_amount(r, t):
    lo, hi = RANGES[t]
    v = lo + r.r(hi - lo + 1)
    if hi >= 5000 and r.p(0.5):
        v = max(lo, (v // 100) * 100)
    return max(1, v)


def build(seed, k):
    r = R(f"{seed}-{k}")
    g = seed * 10 + k
    name = r.c(FIRST) + ' ' + r.c(LAST)
    status = r.c(list(STATUS_CUES.keys()))
    if k % 4 == 1:
        status = list(STATUS_CUES.keys())[(g // 4) % 3]
    nk = r.c([0, 0, 1, 1, 2, 2, 3])
    ages = [1 + r.r(20) for _ in range(nk)]
    # choose types
    chosen = [TYPES[g % 19], TYPES[(g * 3 + 5) % 19]]
    for t in TYPES:
        pr = 0.8 if t == 'w2_wages' else 0.33
        if r.p(pr) and t not in chosen:
            chosen.append(t)
    while len(chosen) < 4:
        t = r.c(TYPES)
        if t not in chosen:
            chosen.append(t)
    if 'childcare_expense' in chosen and not ages:
        ages = [1 + r.r(12)]
    if status == 'head_of_household' and not ages:
        ages = [1 + r.r(17)]
    used = set()
    docs = []
    for t in chosen:
        cnt = 2 if (r.p(0.2) and (POOLS[t][0] == 'pref' or t == 'rental_income')) else 1
        for _ in range(cnt):
            iss = make_issuer(r, t, used)
            if iss is None:
                continue
            docs.append({'doc_type': t, 'issuer': iss, 'amount': make_amount(r, t)})
    docs = docs[:14]
    # edge adjustments
    def idx(t):
        return [i for i, d in enumerate(docs) if d['doc_type'] == t]
    pt, st = idx('property_tax'), idx('state_income_tax')
    if pt and st and r.p(0.35):
        a = docs[pt[0]]['amount']
        docs[st[0]]['amount'] = max(1, 10000 - a) if a < 10000 else 500
    bi, be = idx('business_income'), idx('business_expense')
    if bi and be:
        x = r.r(10)
        tot = sum(docs[i]['amount'] for i in bi)
        if x < 3:
            docs[be[0]]['amount'] = tot + 50 + r.r(3000)
        elif x == 3:
            docs[be[0]]['amount'] = tot
    ii, di = idx('interest_income'), idx('dividend_income')
    if ii and di and r.p(0.25):
        a = sum(docs[i]['amount'] for i in ii)
        if a < 1500:
            docs[di[0]]['amount'] = 1500 - a
    sl = idx('student_loan_interest')
    if sl and r.p(0.3):
        docs[sl[0]]['amount'] = 2500
    docs = r.shuffle(docs)
    for d in docs:
        d['cue'] = r.c(CUES[d['doc_type']])
        d['date'] = make_date(r)
        d['note'] = r.c(NOTES)

    comma = r.p(0.5)
    dollar = r.p(0.5)

    def fm(a):
        return ('$' if dollar else '') + (f"{a:,}" if comma else str(a))

    # status text
    scue = r.c(STATUS_CUES[status])
    if scue.startswith('filing status'):
        stxt = scue
    else:
        stxt = f"{r.c(['Filing status', 'Status on file', 'Client status'])}: {scue}"
    # dependents text
    if not ages:
        dtxt = r.c(['Dependent children: none', 'No dependent children listed', 'Dependents: none claimed'])
    elif r.p(0.5):
        dtxt = f"Dependent children (ages): {', '.join(str(a) for a in ages)}"
    else:
        dtxt = f"Children on the return: {len(ages)}, aged {and_join(ages)}"

    layout = (k + seed) % 3
    name_first = r.p(0.5)
    n = len(docs)
    if layout == 0:
        text = render_a(r, name, stxt, dtxt, docs, fm, name_first)
    elif layout == 1:
        text = render_b(r, name, stxt, dtxt, docs, fm, name_first)
    else:
        text = render_c(r, name, stxt, dtxt, docs, fm, name_first)
    facts = {
        'taxpayer_name': name,
        'filing_status': status,
        'dependent_child_ages': ages,
        'documents': [{'doc_type': d['doc_type'], 'issuer': d['issuer'], 'amount': d['amount']} for d in docs],
    }
    return {'id': f"d-s{seed}-t{TASK_NO}-{k:02d}", 'sample_no': TASK_NO, 'input': text, 'facts': facts}


def render_a(r, name, stxt, dtxt, docs, fm, name_first):
    head = []
    if name_first:
        first = f"{name} | tax year 2024 | individual return organizer"
        rest = [stxt, dtxt, r.c(NOISE)]
        head = [first] + r.shuffle(rest)
    else:
        first = r.c(['Individual return organizer - tax year 2024', '2024 TAX ORGANIZER (individual)'])
        rest = [f"{r.c(['Client', 'Prepared for', 'Taxpayer'])}: {name}", stxt, dtxt, r.c(NOISE)]
        head = [first] + r.shuffle(rest)
    lab = {'ref': r.c(['Ref', 'No.', 'Line']), 'recv': r.c(['Received', 'Date in']),
           'doc': r.c(['Document', 'Form or receipt', 'Type']),
           'iss': r.c(['Issuer', 'Payer / vendor', 'From']),
           'amt': r.c(['Amount', 'Total', 'Amt']), 'note': r.c(['Note', 'Remarks'])}
    cols = ['doc', 'iss', 'amt']
    for extra in ['ref', 'recv', 'note']:
        if r.p(0.7):
            cols.append(extra)
    cols = r.shuffle(cols)
    lines = list(head)
    lines.append('')
    lines.append(' | '.join(lab[c] for c in cols))
    refstyle = r.r(2)
    for i, d in enumerate(docs):
        cell = {'ref': (f"R-{i + 1:03d}" if refstyle == 0 else f"#{i + 1}"), 'recv': d['date'],
                'doc': d['cue'], 'iss': d['issuer'], 'amt': fm(d['amount']), 'note': d['note']}
        lines.append(' | '.join(cell[c] for c in cols))
    lines.append('')
    lines.append(f"Lines logged: {len(docs)}. Preparer to review the folder and set up the return.")
    return '\n'.join(lines)


def render_b(r, name, stxt, dtxt, docs, fm, name_first):
    d0 = make_date(r)
    if name_first:
        intro = f"{name} brought in a folder on {d0} for the 2024 return."
    else:
        intro = r.c([f"Intake notes, {d0}: the client, {name}, dropped off a folder for the 2024 return.",
                     f"For tax year 2024 the preparer received a folder from {name} on {d0}."])
    sents = [intro, stxt + '.', dtxt + '.']
    tmpl = [
        lambda d: f"The folder has {d['cue']} from {d['issuer']} for {fm(d['amount'])}.",
        lambda d: f"{d['issuer']} is listed with {d['cue']}, {fm(d['amount'])}, dated {d['date']}.",
        lambda d: f"Dated {d['date']}: {d['cue']} ({d['issuer']}), {fm(d['amount'])}.",
        lambda d: f"There is a page marked {d['cue']} issued by {d['issuer']} showing {fm(d['amount'])}, {d['note']}.",
    ]
    paras = [' '.join(sents)]
    cur = []
    for d in docs:
        cur.append(r.c(tmpl)(d))
        if len(cur) == 3:
            paras.append(' '.join(cur))
            cur = []
    if cur:
        paras.append(' '.join(cur))
    paras.append(r.c(NOISE) + '. ' + r.c(NOISE) + '.')
    return '\n\n'.join(paras)


def render_c(r, name, stxt, dtxt, docs, fm, name_first):
    n = len(docs)
    memo = []
    if name_first:
        memo.append(f"{name} - cover memo for the 2024 individual return folder.")
        memo += r.shuffle([stxt, dtxt, r.c(NOISE)])
    else:
        memo.append('COVER MEMO - 2024 individual return folder')
        memo += r.shuffle([f"Client name: {name}", stxt, dtxt, r.c(NOISE)])
    memo.append(f"Pages enclosed: {n}")
    blocks = ['\n'.join(memo)]
    tl = r.c(['Type', 'Document', 'Form / receipt', 'Category'])
    al = r.c(['Amount', 'Total', 'Amount reported', 'Paid'])
    for i, d in enumerate(docs):
        acct = 1000 + r.r(9000)
        l1 = r.c([
            f"Received {d['date']}: item {i + 1} of {n} from {d['issuer']}, acct ending {acct}.",
            f"{d['issuer']} - ref {acct}-{i + 1}, logged {d['date']}.",
            f"Item {i + 1}/{n} | {d['issuer']} | scanned {d['date']}",
        ])
        fields = r.shuffle([f"{tl}: {d['cue']}", f"{al}: {fm(d['amount'])}", 'Tax year: 2024'])
        l2 = ' | '.join(fields)
        l3 = f"Remarks: {d['note']}"
        blocks.append(f"=== Document {i + 1} ===\n{l1}\n{l2}\n{l3}")
    return '\n\n'.join(blocks)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, required=True)
    ap.add_argument('--per-task', type=int, required=True)
    a = ap.parse_args()
    for k in range(a.per_task):
        print(json.dumps(build(a.seed, k), ensure_ascii=False))


if __name__ == '__main__':
    main()
