import argparse
import hashlib
import json
import sys

NL = chr(10)

NAMES = [
    'Harbor Supply Co', 'Mill Street Deli', 'Cedar Lane Market', 'Bright Kettle Cafe',
    'Oak Bend Outfitters', 'Pine Wharf Trading', 'Red Lantern Eatery', 'Blue Heron Bakery',
    'Quarry Road Meats', 'Elm Court Grocers', 'Sable Import House', 'Riverbend Catering',
    'Low Vale Pharmacy', 'Glasshouse Florals', 'Copper Kettle Foods', 'Lantern Row Books',
    'Summit Cold Storage', 'West Dock Provisions', 'Field Grain LLC', 'Maple Court Bakery',
    'Silver Pail Dairy', 'Brick Oven Rooms', 'Hearthside Provisions', 'Canal Street Goods',
    'Orchard Gate Farms', 'Little Brook Market', 'Iron Span Warehouse', 'Daisy Chain Gifts',
    'Round Hill Feed', 'Kindling Yard Cafe', 'Paper Boat Prints', 'Moss Glen Apothecary',
    'Two Rivers Outfitters', 'Golden Spur Market', 'Quiet Hour Books', 'Bramble Patch Kitchen',
    'Stone Arch Goods', 'Fairweather Storage', 'Linden Park Cafe', 'Northline Traders',
]
PLACES = [
    'Northbend', 'Millford', 'Cedar Falls', 'Oak Crossing', 'Red Hollow',
    'Lantern Bay', 'Quarry Hill', 'West Dock', 'Elm Court', 'Sable Point',
]
CLERKS = [
    'Mara Ellison', 'Owen Briggs', 'Celia Hart', 'Jonah Peck', 'Ruth Adler',
    'Seth Molina', 'Ivy Lang', 'Paul Okonkwo', 'Nina Voss', 'Carl Ibanez',
]
MONTHS = [
    'March', 'April', 'May', 'June', 'July',
    'August', 'September', 'October', 'January', 'February',
]
CURRENCIES = ['USD', 'CAD', 'EUR', 'GBP', 'AUD', 'NZD', 'CHF', 'SEK', 'NOK', 'MXN']
PREFIXES = ['BL', 'RG', 'EX', 'IN', 'MM', 'DQ', 'CD', 'ST', 'LG', 'EM']
BATCHES = [
    'maple', 'harbor', 'lantern', 'quarry', 'bramble',
    'linden', 'kindling', 'orchard', 'hearth', 'canal',
]
STYLES = [
    'plain', 'plain', 'plain', 'bucks', 'comma',
    'plain', 'plain', 'comma', 'bucks', 'plain',
]
PLAN = [
    [('retail', 'full')],
    [
        ('wholesale', 'partial'), ('food_service', 'unpaid'), ('retail', 'full'),
        ('other', 'over'), ('wholesale', 'unpaid'), ('food_service_h', 'partial'),
    ],
    [('food_service', 'over'), ('other', 'full')],
    [('retail', 'unpaid'), ('wholesale', 'partial'), ('other', 'full')],
    [
        ('retail', 'full'), ('wholesale', 'over'),
        ('food_service_h', 'partial'), ('other', 'unpaid'),
    ],
    [('other', 'unpaid')],
    [('food_service', 'full_cents'), ('retail', 'partial_cents'), ('wholesale', 'unpaid')],
    [
        ('wholesale', 'full'), ('other', 'partial'), ('retail', 'over'),
        ('food_service', 'unpaid'), ('other', 'full'),
    ],
    [('wholesale', 'over'), ('retail', 'partial'), ('food_service_h', 'full')],
    [
        ('food_service', 'partial'), ('retail', 'full'),
        ('wholesale', 'unpaid'), ('other', 'over'),
    ],
]


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def nxt(self):
        digest = hashlib.sha256(f'{self.seed}-{self.n}'.encode()).digest()
        self.n += 1
        return int.from_bytes(digest[:8], 'big')

    def randint(self, lo, hi):
        return lo + self.nxt() % (hi - lo + 1)


def money_number(cents):
    if cents % 100 == 0:
        return cents // 100
    return round(cents / 100, 2)


def fmt(cents, style):
    n = abs(cents)
    d, c = divmod(n, 100)
    if style == 'plain':
        return str(d) if c == 0 else f'{d}.{c:02d}'
    if style == 'comma':
        return f'{d:,}' if c == 0 else f'{d:,}.{c:02d}'
    if style == 'bucks':
        body = f'{d:,}' if c == 0 else f'{d:,}.{c:02d}'
        return '$' + body
    raise RuntimeError('style')


def kind_and_cue(code):
    if code == 'food_service':
        return 'food_service', 'food service'
    if code == 'food_service_h':
        return 'food_service', 'food-service'
    return code, code


def batch_name(i):
    word = BATCHES[i % 10]
    cycle = i // 10
    if cycle == 0:
        return word
    alphabet = 'abcdefghijklmnopqrstuvwxyz'
    return word + '-' + alphabet[(cycle - 1) % 26] + alphabet[((cycle - 1) // 26) % 26]


def alpha(i):
    return 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[i]


def take_name(draw, used):
    start = draw.nxt() % len(NAMES)
    for step in range(len(NAMES)):
        name = NAMES[(start + step) % len(NAMES)]
        if name not in used:
            used.add(name)
            return name
    raise RuntimeError('names')


def take_id(draw, prefix, used):
    n = draw.randint(10000, 99999)
    while prefix + '-' + str(n) in used:
        n = 10000 + (n - 10000 + 1) % 90000
    lid = prefix + '-' + str(n)
    used.add(lid)
    return lid


def render_blotter(meta, items):
    lines = [
        'City of ' + meta['place'] + ' licensing window',
        'Window collection sheet for license filings.',
        'Clerk on the cage: ' + meta['clerk'],
        'Batch ' + meta['batch'],
        'Month ' + meta['month'],
        'Denomination ' + meta['currency'],
        'Filings are copied below in the order the window took them.',
        '',
    ]
    for item in items:
        lines.append('File ' + item['lid'])
        lines.append('Payer ' + item['applicant'])
        lines.append('Class ' + item['cue'])
        lines.append('Schedule cell shows ' + item['fee'])
        lines.append('Cage tally shows ' + item['paid'])
        lines.append('Carbon pinned to the back of the filing.')
        lines.append('')
    lines.append('Stamp smudged. Payer signed the carbon.')
    lines.append('End of window sheet.')
    return NL.join(lines)


def render_register(meta, items):
    lines = [
        'City of ' + meta['place'] + ' treasurer',
        'Treasurer register of license fees taken at the cage.',
        'Prepared by ' + meta['clerk'],
        'Batch ' + meta['batch'],
        'Month ' + meta['month'],
        'Money unit ' + meta['currency'],
        'Rows follow in intake order.',
        'Payer | Class | File | Schedule cell | Cage tally',
    ]
    for item in items:
        lines.append(
            item['applicant'] + ' | ' + item['cue'] + ' | ' + item['lid']
            + ' | ' + item['fee'] + ' | ' + item['paid']
        )
    lines.append('Ink skipped on the left margin.')
    lines.append('Close of register. No further rows.')
    return NL.join(lines)


def render_codebook(meta, items):
    lines = [
        'City of ' + meta['place'] + ' license cage',
        'Export of the license cage tape, with the codebook above the rows.',
        'Clerk ' + meta['clerk'],
        'Batch ' + meta['batch'],
        'Month ' + meta['month'],
        'currency code ' + meta['currency'],
        'Codebook: cage tally, then schedule cell, then class, then payer, then file.',
        'Separators are semicolons.',
        'Rows follow.',
    ]
    for item in items:
        lines.append(
            item['paid'] + ' ; ' + item['fee'] + ' ; ' + item['cue']
            + ' ; ' + item['applicant'] + ' ; ' + item['lid']
        )
    lines.append('Tape header clipped. Rows above are the body.')
    lines.append('End of tape.')
    return NL.join(lines)


def render_checklist(meta, items):
    lines = [
        'City of ' + meta['place'] + ' evening window',
        'Evening intake covers for license fees brought to the window.',
        'Officer ' + meta['clerk'],
        'Batch ' + meta['batch'],
        'Month ' + meta['month'],
        'Books kept in ' + meta['currency'],
        'Covers follow.',
    ]
    for i, item in enumerate(items):
        lines.append('Cover ' + alpha(i))
        lines.append('Payer copied as ' + item['applicant'])
        lines.append('File copied as ' + item['lid'])
        lines.append('Class copied as ' + item['cue'])
        lines.append('Schedule cell copied as ' + item['fee'])
        lines.append('Cage tally copied as ' + item['paid'])
        lines.append('Clerk initial on the cover.')
    lines.append('Phone line left blank.')
    lines.append('End of covers.')
    return NL.join(lines)


def render_memo(meta, items):
    lines = [
        'MEMORANDUM',
        'City of ' + meta['place'] + ' license board',
        'Board packet listing license fees the cashier entered.',
        'From ' + meta['clerk'],
        'Batch ' + meta['batch'],
        'Month ' + meta['month'],
        'Unit ' + meta['currency'],
        'Filings follow.',
    ]
    for i, item in enumerate(items):
        lines.append('Filing ' + alpha(i))
        lines.append('Cage tally ' + item['paid'])
        lines.append('Schedule cell ' + item['fee'])
        lines.append('Class ' + item['cue'])
        lines.append('Payer ' + item['applicant'])
        lines.append('File ' + item['lid'])
        lines.append('')
    lines.append('Chair signed the packet after the reading.')
    lines.append('End of memorandum.')
    return NL.join(lines)


def render_notice(meta, items):
    lines = [
        'City of ' + meta['place'] + ' collections desk',
        'Collection notices for license fees still open or closed this month.',
        'Collector ' + meta['clerk'],
        'Batch ' + meta['batch'],
        'Month ' + meta['month'],
        'Notices written in ' + meta['currency'],
        'Notices follow.',
    ]
    for i, item in enumerate(items):
        lines.append('Notice ' + alpha(i))
        lines.append('File ' + item['lid'])
        lines.append('Addressed to ' + item['applicant'])
        lines.append('Class ' + item['cue'])
        lines.append('Schedule cell ' + item['fee'])
        lines.append('Cage tally ' + item['paid'])
        lines.append('Posted on the cage board.')
    lines.append('Second pass across the open files.')
    lines.append('End of notices.')
    return NL.join(lines)


def render_legend(meta, items):
    lines = [
        'City of ' + meta['place'] + ' cage book',
        'Cage book used when license fees are taken.',
        'Keeper ' + meta['clerk'],
        'Batch ' + meta['batch'],
        'Month ' + meta['month'],
        'Figures in ' + meta['currency'],
        'Legend: column S is the schedule cell and column C is the cage tally.',
        'Read each row as payer, file, class, column S, column C.',
        'Rows follow.',
        'Payer | File | Class | S | C',
    ]
    for item in items:
        lines.append(
            item['applicant'] + ' | ' + item['lid'] + ' | ' + item['cue']
            + ' | ' + item['fee'] + ' | ' + item['paid']
        )
    lines.append('Pencil note from the prior shift says the drawer was counted twice.')
    lines.append('Book closed.')
    return NL.join(lines)


def render_stubs(meta, items):
    lines = [
        'City of ' + meta['place'] + ' receipt book',
        'Carbon receipt stubs for license fees handed to the cashier.',
        'Cashier ' + meta['clerk'],
        'Batch ' + meta['batch'],
        'Month ' + meta['month'],
        'Stub currency ' + meta['currency'],
        'Stubs follow.',
    ]
    for i, item in enumerate(items):
        lines.append('Stub ' + alpha(i))
        lines.append('Drawer ' + item['paid'])
        lines.append('Quoted ' + item['fee'])
        lines.append('Class ' + item['cue'])
        lines.append('Named ' + item['applicant'])
        lines.append('File ' + item['lid'])
        lines.append('Cashier mark on the carbon.')
    lines.append('Carbon faint on the last stub.')
    lines.append('End of book.')
    return NL.join(lines)


def render_workbook(meta, items):
    lines = [
        'City of ' + meta['place'] + ' clerk workbook',
        'Workbook of license fees banked for the clerk.',
        'Entered by ' + meta['clerk'],
        'Batch ' + meta['batch'],
        'Month ' + meta['month'],
        'Register currency ' + meta['currency'],
        'Columns are payer, schedule cell, cage tally, class, file.',
        'Rows follow.',
    ]
    for item in items:
        lines.append(
            item['applicant'] + '    ' + item['fee'] + '    ' + item['paid']
            + '    ' + item['cue'] + '    ' + item['lid']
        )
    lines.append('Sheet torn at the corner and taped.')
    lines.append('Workbook saved.')
    return NL.join(lines)


def render_email(meta, items):
    host = meta['place'].split()[0].lower()
    lines = [
        'From: cage.desk@' + host + '.example',
        'To: compliance.reviews@city-hall.example',
        'City of ' + meta['place'],
        'Transmittal of license fees the cage took this morning.',
        'Sender ' + meta['clerk'],
        'Batch ' + meta['batch'],
        'Month ' + meta['month'],
        'currency ' + meta['currency'],
        'Lines follow.',
    ]
    for item in items:
        lines.append(
            item['applicant'] + ' / file ' + item['lid'] + ' / class ' + item['cue']
            + ' / quoted ' + item['fee'] + ' / drawer ' + item['paid']
        )
    lines.append('Desk copy. Do not post to the public board.')
    lines.append('Sent from the cage desk.')
    return NL.join(lines)


RENDERERS = [
    render_blotter, render_register, render_codebook, render_checklist, render_memo,
    render_notice, render_legend, render_stubs, render_workbook, render_email,
]


def build_row(draw, i):
    meta = {
        'place': PLACES[i % 10],
        'clerk': CLERKS[i % 10],
        'month': MONTHS[i % 10],
        'currency': CURRENCIES[i % 10],
        'batch': batch_name(i),
    }
    style = STYLES[i % 10]
    prefix = PREFIXES[i % 10]
    plan = PLAN[i % 10]
    lo, hi = (1500, 8600) if style in ('comma', 'bucks') else (45, 980)
    items = []
    licenses = []
    used_names = set()
    used_ids = set()
    for code, scenario in plan:
        ltype, cue = kind_and_cue(code)
        due_base = draw.randint(lo, hi)
        extra = draw.randint(1, due_base - 1)
        bump = draw.randint(30, 750)
        if scenario == 'full':
            due_c = paid_c = due_base * 100
        elif scenario == 'unpaid':
            due_c = due_base * 100
            paid_c = 0
        elif scenario == 'partial':
            due_c = due_base * 100
            paid_c = extra * 100
        elif scenario == 'over':
            due_c = due_base * 100
            paid_c = (due_base + bump) * 100
        elif scenario == 'full_cents':
            due_c = due_base * 100 + 50
            paid_c = due_c
        elif scenario == 'partial_cents':
            due_c = due_base * 100 + 50
            paid_c = extra * 100 + 25
        else:
            raise RuntimeError('scenario')
        applicant = take_name(draw, used_names)
        lid = take_id(draw, prefix, used_ids)
        items.append({
            'lid': lid,
            'applicant': applicant,
            'cue': cue,
            'fee': fmt(due_c, style),
            'paid': fmt(paid_c, style),
        })
        licenses.append({
            'license_id': lid,
            'applicant': applicant,
            'license_type': ltype,
            'fee_due': money_number(due_c),
            'amount_paid': money_number(paid_c),
        })
    text = RENDERERS[i % 10](meta, items)
    return {
        'id': f'v-t215-{i:02d}',
        'sample_no': 215,
        'input': text,
        'facts': {'schedule_currency': meta['currency'], 'licenses': licenses},
    }


def bounded(text, phrase):
    if not phrase or phrase.strip() == '':
        return False
    start = 0
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before_ok = at == 0 or not (text[at - 1].isalnum() or text[at - 1] == '_')
        after = at + len(phrase)
        after_ok = after == len(text) or not (text[after].isalnum() or text[after] == '_')
        if before_ok and after_ok:
            return True
        start = at + 1


def number_shown(text, value):
    if type(value) is int:
        cents = value * 100
    elif type(value) is float:
        cents = int(round(value * 100))
    else:
        return False
    if cents < 0:
        return False
    d, c = divmod(cents, 100)
    plain = str(d) if c == 0 else str(d) + '.' + f'{c:02d}'
    grouped = f'{d:,}' if c == 0 else f'{d:,}.{c:02d}'
    options = [plain, f'{d}.{c:02d}', grouped, '$' + grouped]
    return any(bounded(text, opt) for opt in options)


def cue_shown(text, ltype):
    if ltype == 'food_service':
        return bounded(text, 'food service') or bounded(text, 'food-service')
    return bounded(text, ltype)


def mask(text):
    out = []
    digit = False
    for ch in text:
        if ch.isdigit():
            if not digit:
                out.append('0')
            digit = True
        else:
            digit = False
            out.append(ch)
    return ' '.join(''.join(out).split())


def id_ok(value):
    if not isinstance(value, str) or not value.startswith('v-'):
        return False
    body = value[2:]
    if not 1 <= len(body) <= 40:
        return False
    for ch in body:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def validate(rows):
    seen_id = set()
    seen_norm = set()
    masks = {}
    kinds = set()
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            return 'row keys'
        if not id_ok(row['id']) or row['id'] in seen_id:
            return 'id'
        seen_id.add(row['id'])
        if type(row['sample_no']) is not int or row['sample_no'] != 215:
            return 'sample'
        text = row['input']
        if not isinstance(text, str) or text.strip() == '':
            return 'input'
        folded = ' '.join(text.split()).lower()
        if folded in seen_norm:
            return 'dup input'
        seen_norm.add(folded)
        templ = mask(text)
        masks[templ] = masks.get(templ, 0) + 1
        lower = text.lower()
        if 'fee due' in lower or 'amount paid' in lower or 'category:' in lower:
            return 'dev layout'
        facts = row['facts']
        if set(facts) != {'schedule_currency', 'licenses'}:
            return 'facts keys'
        if not bounded(text, facts['schedule_currency']):
            return 'currency'
        licenses = facts['licenses']
        if not isinstance(licenses, list) or not licenses:
            return 'licenses'
        for lic in licenses:
            if set(lic) != {'license_id', 'applicant', 'license_type', 'fee_due', 'amount_paid'}:
                return 'license keys'
            if lic['license_type'] not in ('retail', 'wholesale', 'food_service', 'other'):
                return 'type'
            if lic['applicant'].strip() == '' or lic['license_id'].strip() == '':
                return 'blank'
            kinds.add(lic['license_type'])
            if not bounded(text, lic['license_id']) or not bounded(text, lic['applicant']):
                return 'string fact'
            if not cue_shown(text, lic['license_type']):
                return 'cue'
            if not number_shown(text, lic['fee_due']) or not number_shown(text, lic['amount_paid']):
                return 'number'
    if len(rows) >= 2 and len(kinds) < 2:
        return 'enum variety'
    if rows and max(masks.values()) > len(rows) // 2:
        return 'template variety'
    return ''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        sys.stderr.write('per-task must be >= 0' + NL)
        sys.exit(2)
    draw = Draw(str(args.seed))
    rows = [build_row(draw, i) for i in range(args.per_task)]
    problem = validate(rows)
    if problem:
        sys.stderr.write(problem + NL)
        sys.exit(1)
    for row in rows:
        sys.stdout.write(json.dumps(row) + NL)


if __name__ == '__main__':
    main()
