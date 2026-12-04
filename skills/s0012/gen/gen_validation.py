#!/usr/bin/env python3
import argparse
import hashlib
import json

CATS = ['food', 'beverage', 'paper_goods', 'cleaning', 'repairs', 'utilities', 'equipment', 'marketing']

CUES = {
    'food': ['Food Purchases', 'Food Cost'],
    'beverage': ['Beverage Purchases', 'Bar and Beverage'],
    'paper_goods': ['Paper Goods', 'Disposables'],
    'cleaning': ['Cleaning Supplies', 'Janitorial'],
    'repairs': ['Repairs & Maintenance', 'Repair Service'],
    'utilities': ['Utilities', 'Gas and Electric'],
    'equipment': ['Smallwares and Equipment', 'New Equipment'],
    'marketing': ['Marketing', 'Advertising'],
}

FIRST = ['Ana', 'Ben', 'Cara', 'Dev', 'Elena', 'Farid', 'Gina', 'Hugo', 'Iris', 'Jonas', 'Kira', 'Liam', 'Mona', 'Nils', 'Omar', 'Priya', 'Quinn', 'Rosa', 'Samir', 'Tessa', 'Umar', 'Vera', 'Wes', 'Xenia', 'Yara', 'Zane']
LAST = ['Torres', 'Okafor', 'Ruiz', 'Chao', 'Novak', 'Haddad', 'Bianchi', 'Kowalski', 'Duarte', 'Fischer', 'Ibrahim', 'Jensen', 'Kaur', 'Lindqvist', 'Moreau', 'Nakamura', 'Oyelaran', 'Petrov', 'Quintero', 'Rossi', 'Sato', 'Tanaka', 'Ueda', 'Varga', 'Weber', 'Yilmaz']
PLACES = ['Pier 9 Kitchen', 'Larkspur Grill', 'Cobalt Room', 'Marrow and Rye', 'Tidewater Cafe', 'Juniper Hall', 'Copper Kettle', 'Sable Court', 'Orchard Line', 'Blue Heron']
DATES = ['14 March', '2 April', '19 May', '6 June', '23 July', '11 August', '3 September', '27 October', '8 November', '15 December']

ALLNAMES = []
for _i in range(len(FIRST)):
    for _j in range(len(LAST)):
        ALLNAMES.append(FIRST[_i] + ' ' + LAST[_j])


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.i = 0

    def next(self):
        self.i += 1
        return hashlib.sha256(('%s-%d-%d' % (self.seed, self.n, self.i)).encode()).digest()

    def int(self, a, b):
        d = self.next()
        return a + int.from_bytes(d[:4], 'big') % (b - a + 1)

    def pick(self, seq):
        d = self.next()
        return seq[int.from_bytes(d[:4], 'big') % len(seq)]

    def shuffle(self, seq):
        s = list(seq)
        for i in range(len(s) - 1, 0, -1):
            d = self.next()
            j = int.from_bytes(d[:4], 'big') % (i + 1)
            s[i], s[j] = s[j], s[i]
        return s


def num(x):
    if isinstance(x, float):
        if x == int(x):
            x = int(x)
        else:
            s = ('%s' % ('{:,.2f}'.format(x))).rstrip('0').rstrip('.')
            return s
    if abs(x) >= 1000:
        return '{:,}'.format(x)
    return str(x)


def gross(h, rate, after, mult):
    if h <= after:
        g = h * rate
    else:
        g = after * rate + (h - after) * rate * mult
    g = round(g, 2)
    if g == int(g):
        return int(g)
    return g


def cue(c, cat):
    return c['cue'][cat]


def t1(c):
    f = c['f']
    L = ['MEMORANDUM - WEEKLY CONTROL PACKET',
         'Property: %s    Week ending %s    Packet %s' % (c['place'], c['date'], c['pkt']),
         '',
         'A. BUDGET SCHEDULE, CURRENT PERIOD']
    for b in f['budget_lines']:
        L.append('%s: budget %s, spent to date %s' % (cue(c, b['category']), num(b['budget']), num(b['spent_before'])))
    L.append('')
    L.append('B. APPROVAL AUTHORITY')
    for a in f['approvers']:
        L.append('%s - may approve a single invoice up to %s' % (a['name'], num(a['limit'])))
    L.append('')
    L.append('C. INVOICE LOG')
    for t in f['transactions']:
        L.append('%s  %s  %s  approved by %s' % (t['ref'], cue(c, t['category']), num(t['amount']), t['approver']))
    L.append('')
    L.append('D. PAYROLL')
    L.append('Payroll budget for the period: %s' % num(f['payroll_budget']))
    L.append('Overtime applies after %s hours in a week at %sx.' % (num(f['overtime_after_hours']), num(f['overtime_multiplier'])))
    for p in f['payroll']:
        L.append('%s: %s hours at %s per hour, gross %s' % (p['employee'], num(p['hours']), num(p['rate']), num(p['paid'])))
    return '\n'.join(L)


def t2(c):
    f = c['f']
    L = ['PURCHASING REGISTER - %s - %s' % (c['place'], c['date']),
         'ref | category | amount | approved_by']
    for t in f['transactions']:
        L.append('%s | %s | %s | %s' % (t['ref'], cue(c, t['category']), num(t['amount']), t['approver']))
    L.append('')
    L.append('APPROVAL LIMITS')
    for a in f['approvers']:
        L.append('%s | %s' % (a['name'], num(a['limit'])))
    L.append('')
    L.append('BUDGET APPROPRIATION')
    for b in f['budget_lines']:
        L.append('%s | %s | %s' % (cue(c, b['category']), num(b['budget']), num(b['spent_before'])))
    L.append('')
    L.append('PAYROLL REGISTER')
    for p in f['payroll']:
        L.append('%s | %s | %s | %s' % (p['employee'], num(p['hours']), num(p['rate']), num(p['paid'])))
    L.append('payroll budget %s' % num(f['payroll_budget']))
    L.append('overtime after %s h at %sx' % (num(f['overtime_after_hours']), num(f['overtime_multiplier'])))
    return '\n'.join(L)


def t3(c):
    f = c['f']
    L = ['VENDOR INVOICE PACKET - COVER SHEET',
         '%s / %s' % (c['place'], c['date']),
         'Prepared for the weekly expenditure review. Packet %s.' % c['pkt'],
         '',
         'Invoices enclosed (reference, expense category, amount, approving manager):']
    for t in f['transactions']:
        L.append('- %s: %s, %s, approved by %s' % (t['ref'], cue(c, t['category']), num(t['amount']), t['approver']))
    L.append('')
    L.append('Approval authority on file:')
    for a in f['approvers']:
        L.append('%s up to %s' % (a['name'], num(a['limit'])))
    L.append('')
    L.append('Budget lines carried in the current appropriation:')
    for b in f['budget_lines']:
        L.append('%s - %s appropriated, %s already spent' % (cue(c, b['category']), num(b['budget']), num(b['spent_before'])))
    L.append('')
    L.append('Payroll: budget %s; overtime after %s hours at %sx' % (num(f['payroll_budget']), num(f['overtime_after_hours']), num(f['overtime_multiplier'])))
    for p in f['payroll']:
        L.append('%s %s h @ %s = %s' % (p['employee'], num(p['hours']), num(p['rate']), num(p['paid'])))
    return '\n'.join(L)


def t4(c):
    f = c['f']
    L = ['PAYROLL REGISTER - WEEK %s' % c['date'],
         c['place'],
         'Employee | Hours | Rate | Gross']
    for p in f['payroll']:
        L.append('%s | %s | %s | %s' % (p['employee'], num(p['hours']), num(p['rate']), num(p['paid'])))
    L.append('Payroll budget %s. Overtime rate %sx after %s hours.' % (num(f['payroll_budget']), num(f['overtime_multiplier']), num(f['overtime_after_hours'])))
    L.append('')
    L.append('PURCHASING ACTIVITY')
    for t in f['transactions']:
        L.append('%s %s %s approver %s' % (t['ref'], cue(c, t['category']), num(t['amount']), t['approver']))
    L.append('')
    L.append('APPROVAL AUTHORITY')
    for a in f['approvers']:
        L.append('%s ceiling %s' % (a['name'], num(a['limit'])))
    L.append('')
    L.append('BUDGET SCHEDULE')
    for b in f['budget_lines']:
        L.append('%s %s spent %s' % (cue(c, b['category']), num(b['budget']), num(b['spent_before'])))
    return '\n'.join(L)


def t5(c):
    f = c['f']
    L = ['CONTROL SHEET %s' % c['pkt'],
         'Site: %s' % c['place'],
         'Period ending: %s' % c['date'],
         '',
         'Section 1 - Appropriation']
    for b in f['budget_lines']:
        L.append('%s: %s budgeted, %s spent before this batch' % (cue(c, b['category']), num(b['budget']), num(b['spent_before'])))
    L.append('')
    L.append('Section 2 - Signatories')
    for a in f['approvers']:
        L.append('%s, single invoice limit %s' % (a['name'], num(a['limit'])))
    L.append('')
    L.append('Section 3 - Expenditure log')
    for t in f['transactions']:
        L.append('%s, %s, %s, sign-off %s' % (t['ref'], cue(c, t['category']), num(t['amount']), t['approver']))
    L.append('')
    L.append('Section 4 - Payroll')
    L.append('Budget %s for the period; overtime %sx beyond %s hours.' % (num(f['payroll_budget']), num(f['overtime_multiplier']), num(f['overtime_after_hours'])))
    for p in f['payroll']:
        L.append('%s, %s hours, %s hourly, %s gross' % (p['employee'], num(p['hours']), num(p['rate']), num(p['paid'])))
    return '\n'.join(L)


def t6(c):
    f = c['f']
    L = ['Handover note from the closing manager, %s, %s.' % (c['place'], c['date']),
         '']
    parts = []
    for b in f['budget_lines']:
        parts.append('%s %s with %s already spent' % (cue(c, b['category']), num(b['budget']), num(b['spent_before'])))
    L.append('The appropriation for the period runs: ' + '; '.join(parts) + '.')
    L.append('')
    parts = []
    for a in f['approvers']:
        parts.append('%s to %s' % (a['name'], num(a['limit'])))
    L.append('Sign-off authority: ' + '; '.join(parts) + '.')
    L.append('')
    parts = []
    for t in f['transactions']:
        parts.append('%s, %s, %s, approved by %s' % (t['ref'], cue(c, t['category']), num(t['amount']), t['approver']))
    L.append('Invoices that came through this week: ' + '; '.join(parts) + '.')
    L.append('')
    L.append('Payroll is budgeted at %s for the period. Overtime kicks in past %s hours at %sx.' % (num(f['payroll_budget']), num(f['overtime_after_hours']), num(f['overtime_multiplier'])))
    parts = []
    for p in f['payroll']:
        parts.append('%s put in %s hours at %s, gross %s' % (p['employee'], num(p['hours']), num(p['rate']), num(p['paid'])))
    L.append(' '.join(parts) + '.')
    return '\n'.join(L)


def t7(c):
    f = c['f']
    L = ['LEDGER EXPORT - %s - %s' % (c['place'], c['date']),
         '[APPROPRIATION]']
    for b in f['budget_lines']:
        L.append('%s | %s | %s' % (cue(c, b['category']), num(b['budget']), num(b['spent_before'])))
    L.append('[SIGNATORIES]')
    for a in f['approvers']:
        L.append('%s | %s' % (a['name'], num(a['limit'])))
    L.append('[EXPENDITURES]')
    for t in f['transactions']:
        L.append('%s | %s | %s | %s' % (t['ref'], cue(c, t['category']), num(t['amount']), t['approver']))
    L.append('[PAYROLL]')
    for p in f['payroll']:
        L.append('%s | %s | %s | %s' % (p['employee'], num(p['hours']), num(p['rate']), num(p['paid'])))
    L.append('payroll_budget %s' % num(f['payroll_budget']))
    L.append('overtime_after %s multiplier %s' % (num(f['overtime_after_hours']), num(f['overtime_multiplier'])))
    return '\n'.join(L)


def t8(c):
    f = c['f']
    L = ['MINUTES - WEEKLY EXPENDITURE REVIEW',
         'Venue: %s. Date: %s. Ref %s.' % (c['place'], c['date'], c['pkt']),
         '']
    L.append('1. Appropriation carried forward:')
    for b in f['budget_lines']:
        L.append('   %s, budget %s, prior spend %s' % (cue(c, b['category']), num(b['budget']), num(b['spent_before'])))
    L.append('2. Signing authority confirmed:')
    for a in f['approvers']:
        L.append('   %s, limit %s' % (a['name'], num(a['limit'])))
    L.append('3. Invoices reviewed:')
    for t in f['transactions']:
        L.append('   %s, %s, %s, approved by %s' % (t['ref'], cue(c, t['category']), num(t['amount']), t['approver']))
    L.append('4. Payroll: budget %s; overtime after %s hours at %sx' % (num(f['payroll_budget']), num(f['overtime_after_hours']), num(f['overtime_multiplier'])))
    for p in f['payroll']:
        L.append('   %s, %s hours, %s rate, %s paid' % (p['employee'], num(p['hours']), num(p['rate']), num(p['paid'])))
    return '\n'.join(L)


def t9(c):
    f = c['f']
    L = ['RECONCILIATION WORKSHEET %s' % c['pkt'],
         'Location %s; period ending %s' % (c['place'], c['date']),
         'Step 1 - budget categories with appropriation and prior spend:']
    for b in f['budget_lines']:
        L.append('   %s: %s / %s' % (cue(c, b['category']), num(b['budget']), num(b['spent_before'])))
    L.append('Step 2 - approvers and single-invoice ceilings:')
    for a in f['approvers']:
        L.append('   %s: %s' % (a['name'], num(a['limit'])))
    L.append('Step 3 - transactions to test:')
    for t in f['transactions']:
        L.append('   %s %s %s approver %s' % (t['ref'], cue(c, t['category']), num(t['amount']), t['approver']))
    L.append('Step 4 - payroll register:')
    for p in f['payroll']:
        L.append('   %s %s %s %s' % (p['employee'], num(p['hours']), num(p['rate']), num(p['paid'])))
    L.append('   budget %s; overtime %s h at %sx' % (num(f['payroll_budget']), num(f['overtime_after_hours']), num(f['overtime_multiplier'])))
    return '\n'.join(L)


def t10(c):
    f = c['f']
    L = ['SHIFT LOG - %s - %s' % (c['place'], c['date'])]
    parts = []
    for b in f['budget_lines']:
        parts.append('%s %s (spent %s)' % (cue(c, b['category']), num(b['budget']), num(b['spent_before'])))
    L.append('* Budget lines: ' + '; '.join(parts))
    parts = []
    for a in f['approvers']:
        parts.append('%s %s' % (a['name'], num(a['limit'])))
    L.append('* Who may sign: ' + '; '.join(parts))
    parts = []
    for t in f['transactions']:
        parts.append('%s %s %s %s' % (t['ref'], cue(c, t['category']), num(t['amount']), t['approver']))
    L.append('* Invoices: ' + '; '.join(parts))
    L.append('* Payroll budget %s; overtime after %s h at %sx' % (num(f['payroll_budget']), num(f['overtime_after_hours']), num(f['overtime_multiplier'])))
    for p in f['payroll']:
        L.append('* %s: %s h, %s/h, paid %s' % (p['employee'], num(p['hours']), num(p['rate']), num(p['paid'])))
    return '\n'.join(L)


def build(seed, n):
    r = R(seed, n)
    k = r.int(3, 5)
    cats = r.shuffle(CATS)[:k]
    bl = []
    for cat in cats:
        budget = r.int(6, 120) * 100
        spent = r.int(0, budget - 1)
        bl.append({'category': cat, 'budget': budget, 'spent_before': spent})
    names = r.shuffle(ALLNAMES)
    na = r.int(2, 3)
    approvers = [{'name': names[i], 'limit': r.pick([500, 750, 1000, 1500, 2500, 3000])} for i in range(na)]
    used = set()
    ntx = r.int(4, 6)
    tx = []
    for i in range(ntx):
        while True:
            ref = r.pick(['INV', 'CHK', 'PO', 'RCT', 'BOL']) + '-' + str(r.int(100, 999))
            if ref not in used:
                used.add(ref)
                break
        cat = r.pick(cats)
        amt = r.int(8, 400) * 10
        appr = 'None' if r.int(0, 3) == 0 else r.pick(approvers)['name']
        tx.append({'ref': ref, 'category': cat, 'amount': amt, 'approver': appr})
    after = r.pick([40, 40, 38, 35])
    mult = r.pick([1.5, 1.5, 2, 1.75])
    pb = r.int(15, 60) * 100
    usednames = set(a['name'] for a in approvers)
    pool = [x for x in names if x not in usednames]
    np_ = r.int(2, 4)
    payroll = []
    for i in range(np_):
        emp = pool[i]
        hours = r.int(30, 50)
        rate = r.pick([12, 12.5, 13, 14, 14.5, 15, 16, 17, 18, 19.5, 20, 22])
        g = gross(hours, rate, after, mult)
        payroll.append({'employee': emp, 'hours': hours, 'rate': rate, 'paid': g})
    facts = {'budget_lines': bl, 'approvers': approvers, 'transactions': tx,
             'overtime_after_hours': after, 'overtime_multiplier': mult,
             'payroll_budget': pb, 'payroll': payroll}
    ctx = {'f': facts, 'place': r.pick(PLACES), 'date': r.pick(DATES),
           'pkt': '%02d/%d' % (n, 10),
           'cue': {c: r.pick(CUES[c]) for c in CATS}}
    return facts, ctx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    a = ap.parse_args()
    T = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]
    for n in range(1, a.per_task + 1):
        facts, ctx = build(a.seed, n)
        d = hashlib.sha256(('%s-%d-tpl' % (a.seed, n)).encode()).digest()
        text = T[int.from_bytes(d[:4], 'big') % len(T)](ctx)
        rid = 'v-' + hashlib.sha256(a.seed.encode()).hexdigest()[:6] + '-%02d' % n
        print(json.dumps({'id': rid, 'sample_no': 12, 'input': text, 'facts': facts}))


if __name__ == '__main__':
    main()
