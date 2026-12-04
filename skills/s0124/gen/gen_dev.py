import argparse
import hashlib
import json

NL = chr(10)

ADJ = ['Harbor', 'Tidewater', 'Granite', 'Cedar', 'Maple', 'Ridgeway', 'Copperfield', 'Lakeshore',
       'Summit', 'Alder', 'Brightwater', 'Northgate', 'Stonebridge', 'Willow', 'Fairmont', 'Oakhurst']
NOUN = ['Supply', 'Parts', 'Fabrication', 'Dental Group', 'Logistics', 'Hardware', 'Printing', 'Catering',
        'Electric', 'Design Studio', 'Tooling', 'Landscaping', 'Foods', 'Plumbing', 'Textiles', 'Consulting']
ENTS = ['c_corporation', 's_corporation', 'partnership', 'sole_proprietorship']
SUF = {
    'c_corporation': ['Inc', 'Corp', 'Co'],
    's_corporation': ['Inc', 'Co', 'LLC'],
    'partnership': ['LLP', 'Partners', 'Co'],
    'sole_proprietorship': ['Services', 'Works', 'Co'],
}
ENTCUE = {
    'c_corporation': 'C corporation',
    's_corporation': 'S corporation',
    'partnership': 'Partnership',
    'sole_proprietorship': 'Sole proprietorship',
}
FORM = {
    'c_corporation': 'Form 1120',
    's_corporation': 'Form 1120-S',
    'partnership': 'Form 1065',
    'sole_proprietorship': 'Schedule C',
}
PAIRS = [(2018, 25000000), (2019, 26000000), (2020, 26000000), (2021, 26000000), (2022, 27000000),
         (2023, 29000000), (2024, 30000000), (2025, 31000000), (2024, 31000000), (2023, 31000000)]
SZ = ['under', 'over', 'exact', 'just_over', 'just_under', 'over']
INC_DESC = ['Customer invoice', 'Service revenue', 'Deposit applied', 'Contract billing']
EXP_DESC = ['Vendor bill', 'Rent', 'Insurance premium', 'Professional fees', 'Utilities', 'Equipment repair']


def H(seed, n, tag, mod):
    d = hashlib.sha256((str(seed) + '-' + str(n) + '-' + tag).encode()).hexdigest()
    return int(d[:12], 16) % mod


def build(seed, n):
    idx = seed * 10 + n

    def g(tag, mod):
        return H(seed, n, tag, mod)

    ent = ENTS[g('ent', 4)]
    inv = ['yes', 'no'][g('inv', 2)]
    meth = ['cash', 'accrual'][g('meth', 2)]
    Y, L = PAIRS[g('pair', len(PAIRS))]
    name = ADJ[idx % 16] + ' ' + NOUN[(idx * 5 + g('n', 16)) % 16] + ' ' + SUF[ent][g('suf', 3)]
    comma = g('comma', 2) == 1
    dollar = g('dollar', 2) == 1

    def M(x):
        s = '{:,}'.format(x) if comma else str(x)
        return ('$' + s) if dollar else s

    # receipts
    kind = SZ[idx % 6]
    if kind == 'under':
        A = int(round(L * (30 + g('pct', 40)) / 100.0 / 1000)) * 1000
    elif kind == 'over':
        A = int(round(L * (120 + g('pct', 150)) / 100.0 / 1000)) * 1000
    elif kind == 'exact':
        A = L
    elif kind == 'just_over':
        A = L + 1000
    else:
        A = L - 1000
    off1 = int(round(A * (g('o1', 9) - 4) / 100.0 / 1000)) * 1000
    off2 = int(round(A * (g('o2', 9) - 4) / 100.0 / 1000)) * 1000
    rows = [(Y - 1, A + off1, 'prior'), (Y - 2, A + off2, 'prior'), (Y - 3, A - off1 - off2, 'prior')]
    ex = g('extra', 4)
    if ex in (1, 3):
        rows.append((Y - 4, int(A * (60 + g('old', 30)) / 100000) * 1000, 'older'))
    if ex in (2, 3):
        rows.append((Y, int(A * (110 + g('cur', 40)) / 100000) * 1000, 'current'))
    rows.sort(key=lambda r: -r[0])
    om = g('ord', 3)
    if om == 1:
        rows.reverse()
    elif om == 2:
        rows.sort(key=lambda r: H(seed, n, 'p' + str(r[0]), 1000))

    # entries
    m = 2 + g('m', 5)
    prefix = ['JE-', 'AC-', 'LG-', 'INV-', 'TX-', 'GL-'][g('pre', 6)]
    cur = [7, 42, 1042, 310, 5120, 88, 2301][g('base', 7)]
    entries = []
    for i in range(m):
        def t(tag, mod, i=i):
            return H(seed, n, tag + str(i), mod)
        if i == 0:
            e = Y - 1
            c = Y
        else:
            e = [Y - 1, Y - 1, Y, Y - 2, Y][t('e', 5)]
            cm = t('c', 20)
            if cm < 10:
                c = e
            elif cm < 17:
                c = min(e + 1, Y)
            else:
                c = e - 1
        if Y not in (e, c):
            other = Y
        elif (Y - 1) not in (e, c):
            other = Y - 1
        else:
            other = Y - 2
        opts = [e, c, e, c, other]
        r = opts[t('r', 5)]
        sc = t('sc', 4)
        if sc == 0:
            amt = t('a', 900) + 100
        elif sc == 1:
            amt = (t('a', 90) + 10) * 100
        elif sc == 2:
            amt = (t('a', 400) + 20) * 500
        else:
            amt = (t('a', 250) + 5) * 1000
        k = 'income' if t('k', 2) == 0 else 'expense'
        dl = INC_DESC if k == 'income' else EXP_DESC
        desc = dl[t('d', len(dl))]
        entries.append({'id': prefix + str(cur), 'amount': amt, 'e': e, 'c': c, 'r': r, 'kind': k, 'desc': desc})
        cur += 1 + t('s', 6)

    # shared labels
    ref = 'EX-' + str(1000 + g('ref', 9000))
    tp_label = ['Taxpayer', 'Taxpayer name'][g('tpl', 2)]
    ent_label = ['Entity type', 'Legal form per return'][g('el', 2)]
    meth_label = ['Accounting method reported', 'Method used on return'][g('ml', 2)]
    yr_label = ['Tax year under examination', 'Exam year'][g('yl', 2)]
    inv_phrase = 'Inventory held for sale: ' + ('Yes' if inv == 'yes' else 'No')
    ent_line = ent_label + ': ' + ENTCUE[ent]
    meth_line = meth_label + ': ' + ('Cash method' if meth == 'cash' else 'Accrual method')
    yr_line = yr_label + ': ' + str(Y)
    name_first = g('nf', 2) == 0

    sv = g('stat', 3)
    if sv == 0:
        statute = ('IRC Sec. 448(c): a taxpayer meets the gross receipts test if its average annual gross receipts '
                   'for the three tax years before the tax year do not exceed ' + M(L) + '.')
    elif sv == 1:
        statute = ('Statute excerpt: the average annual gross receipts ceiling for the exception is ' + M(L) +
                   ', measured over the three tax years preceding the exam year; receipts of the exam year and later are not counted.')
    else:
        statute = ('Small-business exception cap: average gross receipts over the prior three tax years must be at or under a limit of '
                   + M(L) + ' (Sec. 448(c)).')

    def src(kd):
        return 'YTD ledger' if kd == 'current' else FORM[ent] + ' gross receipts'

    layout = idx % 3
    out = []

    if layout == 0:
        if name_first:
            out.append(name + ' | examination workpaper ' + ref)
        else:
            out.append('EXAMINATION WORKPAPER ' + ref)
            out.append(tp_label + ': ' + name)
        prof = [ent_line, inv_phrase, meth_line, yr_line]
        k = g('rot', 4)
        prof = prof[k:] + prof[:k]
        out.append(' | '.join(prof[:2]))
        out.append(' | '.join(prof[2:]))
        out.append('')
        out.append(statute)
        out.append('')
        out.append('Gross receipts per returns on file')
        rc = g('rc', 2)
        if rc == 0:
            out.append('Tax year | Source | Gross receipts')
            for (yr, am, kd) in rows:
                out.append(str(yr) + ' | ' + src(kd) + ' | ' + M(am))
        else:
            out.append('Source | Year | Receipts')
            for (yr, am, kd) in rows:
                out.append(src(kd) + ' | ' + str(yr) + ' | ' + M(am))
        out.append('')
        out.append('Ledger sample drawn from general ledger detail')
        hv = g('hv', 2)
        hd = {
            'id': ['Entry', 'Ref'][hv], 'kind': ['Type', 'Class'][hv], 'desc': ['Description', 'Memo'][hv],
            'amt': ['Amount', 'Amt'][hv], 'e': ['Earned/incurred', 'Event yr'][hv],
            'c': ['Cash paid/recd', 'Cash yr'][hv], 'r': ['Booked', 'Recorded in'][hv],
        }
        orders = [['id', 'kind', 'desc', 'amt', 'e', 'c', 'r'],
                  ['id', 'desc', 'e', 'c', 'r', 'amt', 'kind'],
                  ['id', 'amt', 'kind', 'r', 'c', 'e', 'desc']]
        od = orders[g('col', 3)]
        out.append(' | '.join([hd[x] for x in od]))
        for en in entries:
            vals = {'id': en['id'], 'kind': en['kind'], 'desc': en['desc'], 'amt': M(en['amount']),
                    'e': str(en['e']), 'c': str(en['c']), 'r': str(en['r'])}
            out.append(' | '.join([vals[x] for x in od]))
        out.append('')
        out.append('Note: sample selected by the revenue agent; remaining ledger detail not reviewed.')

    elif layout == 1:
        if name_first:
            p1 = name + ' is the taxpayer under examination for tax year ' + str(Y) + ' (file ' + ref + '). '
        else:
            p1 = ('This file ' + ref + ' covers tax year ' + str(Y) + ' and the taxpayer ' + name +
                  ', which reported the following on its return. ')
        p1 += 'Return profile - ' + ent_line + '; ' + inv_phrase + '; ' + meth_line + '.'
        parts = []
        for (yr, am, kd) in rows:
            s = M(am) + ' for ' + str(yr)
            if kd == 'current':
                s += ' (YTD, year not closed)'
            parts.append(s)
        if len(parts) > 1:
            rtxt = ', '.join(parts[:-1]) + ' and ' + parts[-1]
        else:
            rtxt = parts[0]
        p2 = 'Gross receipts shown on the returns and ledger were ' + rtxt + '.'
        p3 = statute
        rv = ['recorded', 'booked'][g('rv', 2)]
        sents = []
        for en in entries:
            if en['kind'] == 'income':
                a = 'earned'
                b = 'cash received'
            else:
                a = 'incurred'
                b = 'paid in cash'
            sents.append(en['id'] + ' (' + en['desc'].lower() + ', ' + M(en['amount']) + '): ' + a + ' in ' +
                         str(en['e']) + ', ' + b + ' in ' + str(en['c']) + ', ' + rv + ' in the books in ' +
                         str(en['r']) + '.')
        p4 = 'Entries sampled from the ledger: ' + ' '.join(sents)
        p5 = 'The assignment is to check the accounting method against the statute and each entry against its proper tax year.'
        out = [p1, '', p2, '', p3, '', p4, '', p5]

    else:
        if name_first:
            out.append(name + ' - taxpayer profile (from return), file ' + ref)
        else:
            out.append('DOC 1 - TAXPAYER PROFILE, file ' + ref)
            out.append(tp_label + ': ' + name)
        out.append(ent_line)
        out.append(inv_phrase + ' | Reporting period: calendar year filer')
        out.append(meth_line)
        out.append(yr_line + ' | Preparer: outside CPA firm')
        out.append('')
        out.append('---')
        out.append('')
        out.append('DOC 2 - STATUTE EXTRACT')
        out.append(statute)
        out.append('')
        out.append('---')
        out.append('')
        out.append('DOC 3 - RETURNS TRANSCRIPT')
        tv = ['TY', 'Tax year'][g('tv', 2)]
        for (yr, am, kd) in rows:
            st = 'YTD per ledger' if kd == 'current' else 'filed'
            out.append(tv + ' ' + str(yr) + ' | gross receipts ' + M(am) + ' | status: ' + st)
        out.append('')
        out.append('---')
        out.append('')
        out.append('DOC 4 - GENERAL LEDGER EXTRACT')
        for en in entries:
            ea = 'earned' if en['kind'] == 'income' else 'incurred'
            ca = 'cash in' if en['kind'] == 'income' else 'cash out'
            out.append(en['id'] + ' | ' + en['kind'] + ' - ' + en['desc'] + ' | amt ' + M(en['amount']) +
                       ' | ' + ea + ' ' + str(en['e']) + ' | ' + ca + ' ' + str(en['c']) +
                       ' | booked ' + str(en['r']))
        out.append('')
        out.append('---')
        out.append('')
        out.append('DOC 5 - ASSIGNMENT MEMO')
        out.append('Review the accounting method and the sampled entries for compliance; report findings by entry.')

    text = NL.join(out)
    facts = {
        'taxpayer': name,
        'entity_type': ent,
        'sells_inventory': inv,
        'method_used': meth,
        'exam_year': Y,
        'gross_receipts_limit': L,
        'gross_receipts': [{'year': yr, 'amount': am} for (yr, am, kd) in rows],
        'entries': [{'entry_id': en['id'], 'amount': en['amount'], 'event_year': en['e'],
                     'cash_year': en['c'], 'recorded_year': en['r']} for en in entries],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {'id': 'd-s' + str(a.seed) + '-t124-' + ('%02d' % n), 'sample_no': 124,
               'input': text, 'facts': facts}
        print(json.dumps(row))


if __name__ == '__main__':
    main()
