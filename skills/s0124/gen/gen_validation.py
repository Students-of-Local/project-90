import argparse
import hashlib
import json

SAMPLE_NO = 124

ENTITIES = ['c_corporation', 's_corporation', 'partnership', 'sole_proprietorship', 'tax_shelter']
METHODS = ['cash', 'accrual', 'hybrid']
BOOKS = ['same', 'different']
CHANGES = ['none', 'approved', 'unapproved']
INVS = ['material', 'none']

CUES = {
    'entity_type': {
        'c_corporation': ['C corporation', 'C corp'],
        's_corporation': ['S corporation', 'S corp'],
        'partnership': ['partnership'],
        'sole_proprietorship': ['sole proprietorship', 'Schedule C filer'],
        'tax_shelter': ['tax shelter'],
    },
    'inventory': {
        'material': ['carries merchandise inventory', 'inventory is an income-producing factor'],
        'none': ['no inventory', 'services only, no inventory'],
    },
    'method_used': {
        'cash': ['cash method', 'cash receipts and disbursements'],
        'accrual': ['accrual method', 'accrual basis'],
        'hybrid': ['hybrid method', 'combination method'],
    },
    'books_method': {
        'same': ['books kept on the same method as the return', 'books agree with return'],
        'different': ['books kept on a different method from the return', 'books do not agree with return'],
    },
    'method_change': {
        'none': ['no change in method', 'same method as prior year'],
        'approved': ['change filed with consent', 'Form 3115 consent granted'],
        'unapproved': ['change made without consent', 'no Form 3115 filed'],
    },
}

LIMITS = {
    2018: 25000000,
    2019: 26000000,
    2020: 26000000,
    2021: 26000000,
    2022: 27000000,
    2023: 29000000,
    2024: 30000000,
    2025: 31000000,
}
YEARS = sorted(LIMITS)

PLACES = ['Pellam', 'Ostler', 'Fairwind', 'Dunwick', 'Halcyon', 'Westmere', 'Cairn', 'Larkspur', 'Bexley', 'Tindale', 'Fremont', 'Solano']
TRADES = ['Bindery', 'Foundry', 'Bakery', 'Cartage', 'Pottery', 'Nursery', 'Timber', 'Grain', 'Provisions', 'Outfitters', 'Lumber', 'Instruments']
TAILS = [' Co', ' Inc', ' LLC', ' Company', ' LP']
CITIES = ['Millford', 'Port Selby', 'Vale Ridge', 'Camp Meridian', 'North Kester', 'Oldwick', 'Harrow Crossing', 'East Laning', 'Quinn Station', 'Braddock Falls']
SYSTEMS = ['Sage 100', 'QuickBooks Desktop', 'NetSuite', 'Dynamics GP', 'Xero', 'SAP Business One', 'a bound double-entry ledger', 'FreshBooks']
EXAMINERS = ['A. Colton', 'M. Brice', 'S. Ellery', 'J. Hart', 'R. Quinn', 'L. Peck', 'D. Morel', 'K. Ashby', 'N. Foley', 'T. Ives']

TEMPLATES = [
'''General ledger extract from the accounting system
Case {case}    Office {city}    Examiner {examiner}
System examined: {system}. Records pulled for this file: sales journal, general ledger, bank statements, and the filed {form}.
The extract supports an examination of the accounting system and the books for the method used on the return and for the statutory gross receipts test.
Taxpayer {name}.
Classification recorded for this filer: {entity}.
Overall method written on the return: {method}.
Ledger-to-return comparison: {books}.
History against the prior year: {change}.
Tour note filed with the chart of accounts: {inv}.
Sales journal, closed years
{ya}  {y1}
{yb}  {y2}
{yc}  {y3}
Footings from the sales journal and the monthly deposit summaries put the average annual gross receipts for the three prior tax years at {avg}.
The clipped inflation table for the examined year places the statutory gross receipts limit at {lim}.
Year under examination {year}, sales journal to date, reads {cur}.
Receivable control reads {ar}. Wage ledger reads {wage}. Occupancy ledger reads {rent}.
Invoices traced into the sales journal: {invoices}. Bank account ending {last4}.''',
'''Controller letter answering the records request
{name}
{city}
{form}    Year under examination {year}    Examiner {examiner}
Taxpayer {name}.
Our accounting system is {system}. We are sending the sales journal, the general ledger, and the bank statements you asked for so the accounting records can be examined for the method used and for the statutory gross receipts test.
Closed sales journal totals for {ya}, {yb}, and {yc}: {y1}, {y2}, {y3}.
The receipts register rolls those three prior tax years into one average annual gross receipts figure entered as {avg}.
Our copy of the inflation table shows the statutory gross receipts limit for the examined year entered as {lim}.
Sales journal to date for {year} reads {cur}.
How the return is classified: {entity}.
The method written on that return: {method}.
Note on goods and materials: {inv}.
What the ledgers show when set beside the return: {books}.
What changed from the year before: {change}.
Other balances on that trial balance: receivables {ar}, wages {wage}, occupancy {rent}.
Sample of invoices tied out: {invoices}. Depository account ending {last4}.
{name}
Controller''',
'''Interview memorandum, accounting method questions
Taxpayer {name}.
Interview of the representative for {name}, held at {city}, examiner {examiner}, year under examination {year}.
The accounting system open during the interview was {system}. Records on the table: sales journal, general ledger, invoices, and the filed {form}.
This memorandum records the examination of those accounting records for the method used and for the statutory gross receipts test.
Q. Any change from the prior year?
A. {change}.
Q. Do the ledgers match the return?
A. {books}.
Q. What method is on the return?
A. {method}.
Q. What about goods held for sale?
A. {inv}.
Q. How is the filer classified?
A. {entity}.
The bookkeeper then read closed sales journal totals: {ya} {y1}; {yb} {y2}; {yc} {y3}.
The average annual gross receipts for the three prior tax years, as footed on the tape, reads {avg}.
The statutory gross receipts limit for the examined year, read from the inflation card, reads {lim}.
Sales journal for {year} to date reads {cur}.
Side accounts noted in passing: receivables {ar}, wages {wage}, occupancy {rent}.
Invoices pulled for tie-out: {invoices}. Bank account ending {last4}.''',
'''Books-to-return tie-out schedule
Taxpayer {name}.
Filed {form}. Year under examination {year}. Office {city}. Examiner {examiner}.
The {system} accounting system was tied to the return. Records used: general ledger, sales journal, and bank statements.
The tie-out is the examination of the accounting method against the statutory gross receipts test.
Filer classification on the jacket: {entity}.
Operations column: {inv}.
Return column, overall method: {method}.
Closed-year sales journal
{ya} {y1}
{yb} {y2}
{yc} {y3}
Tie-out line for average annual gross receipts for the three prior tax years carries {avg}.
Ledger column beside that return: {books}.
Reference line for the statutory gross receipts limit for the examined year carries {lim}.
Rollforward from the prior year: {change}.
Open year {year} sales journal carries {cur}.
Receivables carry {ar}. Wages carry {wage}. Occupancy carries {rent}.
Invoices sampled {invoices}. Bank account ending {last4}.''',
'''Message to the group manager about the open case
From: Examiner {examiner}
Office: {city}
Case: {case}
Taxpayer {name}.
I examined the {system} accounting system and the books and records of {name} for the method used on the filed {form}, including the statutory gross receipts test.
Year under examination: {year}.
Closed sales journal figures I footed, {ya} then {yb} then {yc}: {y1}, {y2}, {y3}.
I entered the average annual gross receipts for the three prior tax years as {avg}.
Classification I wrote down: {entity}.
Method on the face of the return: {method}.
I entered the statutory gross receipts limit for the examined year as {lim}.
Whether the ledgers follow the return: {books}.
Prior-year history I found: {change}.
Operations comment: {inv}.
The open sales journal for {year} shows {cur}.
Receivables show {ar}. Wages show {wage}. Occupancy shows {rent}.
I traced {invoices} invoices. Bank account ending {last4}.''',
'''Page from the taxpayer accounting manual
Taxpayer {name}.
Entity caption inside the manual: {name}, kept at {city}.
Manual section for the {system} accounting system, copied into the exam file.
The page was copied while the agent examined the accounting records for the method in use and the statutory gross receipts test.
Return affected: {form}. Year under examination {year}. Examiner {examiner}.
Paragraph on the overall method: {method}.
Opening paragraph classifies the filer as follows: {entity}.
Paragraph on goods held for sale: {inv}.
Appendix, sales journal totals
{ya} {y1}
{yb} {y2}
{yc} {y3}
Appendix line titled statutory gross receipts limit for the examined year shows {lim}.
Appendix line titled average annual gross receipts for the three prior tax years shows {avg}.
Paragraph on whether the ledgers match the return: {books}.
Paragraph on changes from last year: {change}.
Appendix line for {year} to date shows {cur}.
Other appendix balances: receivables {ar}, wages {wage}, occupancy {rent}.
Invoices cited: {invoices}. Bank account ending {last4}.''',
'''Examination activity log
Taxpayer {name}. Case {case}. Office {city}. Examiner {examiner}.
Day 1. Opened the {system} accounting system. Listed records received: sales journal, general ledger, bank statements, invoices, and the filed {form}. Purpose of the log: examine the accounting system and records for the method used and the statutory gross receipts test. Year under examination {year}.
Day 2. Read the jacket. Classification recorded for this filer: {entity}.
Day 3. Read the method line on the return: {method}.
Day 4. Compared ledgers with the return: {books}.
Day 5. Compared the prior year: {change}.
Day 6. Walked the shop floor. Note: {inv}.
Day 7. Footed closed sales journals for {ya} {y1}, for {yb} {y2}, and for {yc} {y3}.
Day 8. Wrote the average annual gross receipts for the three prior tax years on the log as {avg}.
Day 9. Copied the statutory gross receipts limit for the examined year onto the log as {lim}.
Day 10. Noted the sales journal to date for {year} as {cur}. Receivables {ar}. Wages {wage}. Occupancy {rent}. Invoices sampled {invoices}. Bank account ending {last4}.''',
'''Chart of accounts print with review comments
Print source: {system}. Taxpayer {name}. Office {city}. Examiner {examiner}. Filed {form}. Year under examination {year}.
This print is the accounting system record examined for the method and the statutory gross receipts test.
Account 3010 equity. Comment: classification recorded for this filer: {entity}.
Account 4000 sales. Comment: overall method on the return, recorded in the file as {method}.
Account 4100 contra sales. Comment: ledger comparison result, {books}.
Account 3200 prior-year equity. Comment: {change}.
Account 1400 goods. Comment: {inv}.
Account 4000 subledger, closed years {ya} {y1}, {yb} {y2}, {yc} {y3}.
Comment under the subledger: average annual gross receipts for the three prior tax years stands at {avg}.
Comment from the reference sheet: statutory gross receipts limit for the examined year stands at {lim}.
Account 4000 for the open year, {year}, stands at {cur}.
Account 1200 stands at {ar}. Account 6100 stands at {wage}. Account 6200 stands at {rent}.
Invoices vouched to account 4000: {invoices}. Bank account ending {last4}.''',
'''Threshold table clipped beside the sales journal
Taxpayer {name}. Filed {form}. Examiner {examiner}. Office {city}.
Accounting system: {system}. Records beside the table: sales journal and general ledger.
The table was clipped into the file while those accounting records were examined for the method and the statutory gross receipts test.
Sales journal closed totals for {ya} {y1}, for {yb} {y2}, and for {yc} {y3}.
The average annual gross receipts for the three prior tax years is written on the tape as {avg}.
Classification recorded for this filer: {entity}.
Method on the return: {method}.
Examined year marked on the jacket: {year}.
Statutory gross receipts limit for the examined year, taken from the marked table row, is written as {lim}.
{extra}
Ledgers beside the return: {books}.
Shop-floor note: {inv}.
Prior-year note: {change}.
Year under examination sales journal to date is written as {cur}.
Receivables written as {ar}. Wages written as {wage}. Occupancy written as {rent}.
Invoices sampled {invoices}. Bank account ending {last4}.''',
'''Bank deposit reconciliation tied to the sales journal
Account ending {last4}. Taxpayer {name}. Office {city}.
Examiner {examiner} reconciled deposits to the {system} accounting system for the filed {form}.
Year under examination {year}. The reconciliation is one of the records examined for the accounting method and the statutory gross receipts test.
Deposits cleared for {ya}, {yb}, and {yc} were matched to sales journal totals {y1}, {y2}, and {y3}.
After the deposit tie-out, the average annual gross receipts for the three prior tax years stands at {avg}.
Copied onto the reconciliation, the statutory gross receipts limit for the examined year stands at {lim}.
Filer line: {entity}.
Method line from the return: {method}.
Ledger line: {books}.
Prior-year line: {change}.
Operations line: {inv}.
Deposits for the year under examination stand at {cur}.
Items left off the receipts tie-out: receivables {ar}, wages {wage}, occupancy {rent}.
Deposits vouched {invoices}.''',
]

FORMS = {
    'c_corporation': 'Form 1120',
    's_corporation': 'Form 1120-S',
    'partnership': 'Form 1065',
    'sole_proprietorship': 'Form 1040',
    'tax_shelter': 'Form 8271',
}


class Bag:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0
        self.data = b''
        self.i = 0

    def byte(self):
        if self.i >= len(self.data):
            self.data = hashlib.sha256(f'{self.seed}-{self.n}'.encode()).digest()
            self.n += 1
            self.i = 0
        value = self.data[self.i]
        self.i += 1
        return value

    def num(self, lo, hi):
        raw = 0
        for _ in range(4):
            raw = (raw << 8) | self.byte()
        return lo + raw % (hi - lo + 1)


def cue(bag, kind, value):
    options = CUES[kind][value]
    return options[bag.byte() % len(options)]


def show(n, style):
    if style == 0:
        return f'${n:,}'
    if style == 1:
        return str(n)
    if style == 2:
        return f'{n:,}'
    if style == 3:
        return f'{n:,} dollars'
    return f'USD {n:,}'


def fresh(n, banned):
    while n in banned:
        n += 17
    banned.add(n)
    return n


def extra_rows(year, limit, avg, trio, style):
    bits = []
    seen = set()
    for y in YEARS:
        value = LIMITS[y]
        if y == year or value == limit or value == avg or value in trio or value in seen:
            continue
        seen.add(value)
        bits.append(f'{y} row {show(value, style)}')
        if len(bits) == 2:
            break
    if not bits:
        return 'Additional table rows were not copied.'
    return 'Additional table rows, not the examined year: ' + '; '.join(bits) + '.'


def one(bag, off, i):
    entity = ENTITIES[(i + off) % 5]
    inventory = INVS[(i + off) % 2]
    method = METHODS[(i + off) % 3]
    books = BOOKS[((i // 2) + off) % 2]
    change = CHANGES[(i + off) % 3]
    place = PLACES[i % len(PLACES)]
    trade = TRADES[(i + bag.byte()) % len(TRADES)]
    tail = TAILS[bag.byte() % len(TAILS)]
    name = f'{place} {trade}{tail}'
    city = CITIES[bag.byte() % len(CITIES)]
    system = SYSTEMS[bag.byte() % len(SYSTEMS)]
    examiner = EXAMINERS[bag.byte() % len(EXAMINERS)]
    year = YEARS[bag.byte() % len(YEARS)]
    limit = LIMITS[year]
    entity_cue = cue(bag, 'entity_type', entity)
    inv_cue = cue(bag, 'inventory', inventory)
    method_cue = cue(bag, 'method_used', method)
    books_cue = cue(bag, 'books_method', books)
    change_cue = cue(bag, 'method_change', change)
    small = bag.num(40000, 2400000)
    gap = bag.num(1, 12000000)
    jraw = bag.num(0, 1000000)
    kraw = bag.num(0, 1000000)
    cur_draw = bag.num(2000, 80000)
    ar0 = bag.num(20000, 90000)
    wage0 = bag.num(30000, 120000)
    rent0 = bag.num(12000, 70000)
    invoices = bag.num(8, 40)
    last4 = bag.num(1000, 9999)
    serial = bag.num(100, 999)
    mode = i % 4
    if mode == 0:
        avg = small
    elif mode == 1:
        avg = limit - 1
    elif mode == 2:
        avg = limit
    else:
        avg = limit + gap
    cap = max(1, avg // 3)
    j = 1 + (jraw % cap)
    k = 1 + (kraw % cap)
    y1 = avg - j
    y2 = avg - k
    y3 = avg + j + k
    banned = {avg, limit, y1, y2, y3}
    current = fresh(y3 + cur_draw, banned)
    ar = fresh(ar0, banned)
    wage = fresh(wage0, banned)
    rent = fresh(rent0, banned)
    style = i % 5
    case = f'{city.split()[0][:3].upper()}-{year}-{serial}'
    ctx = {
        'name': name,
        'entity': entity_cue,
        'inv': inv_cue,
        'method': method_cue,
        'books': books_cue,
        'change': change_cue,
        'avg': show(avg, style),
        'lim': show(limit, style),
        'y1': show(y1, style),
        'y2': show(y2, style),
        'y3': show(y3, style),
        'cur': show(current, style),
        'ar': show(ar, style),
        'wage': show(wage, style),
        'rent': show(rent, style),
        'ya': str(year - 3),
        'yb': str(year - 2),
        'yc': str(year - 1),
        'year': str(year),
        'city': city,
        'system': system,
        'examiner': examiner,
        'case': case,
        'form': FORMS[entity],
        'invoices': str(invoices),
        'last4': str(last4),
        'extra': extra_rows(year, limit, avg, (y1, y2, y3), style),
    }
    text = TEMPLATES[i % 10].format(**ctx).strip()
    facts = {
        'taxpayer_name': name,
        'entity_type': entity,
        'avg_gross_receipts': avg,
        'gross_receipts_limit': limit,
        'inventory': inventory,
        'method_used': method,
        'books_method': books,
        'method_change': change,
    }
    return {
        'id': f'v-t5299-{i:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def build(seed, per_task):
    bag = Bag(seed)
    off = bag.byte()
    return [one(bag, off, i) for i in range(per_task)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        print(json.dumps(row))


if __name__ == '__main__':
    main()
