import argparse
import hashlib
import json
import sys

# Blind validation cases for detailed audit findings reports, sample 221.

SAMPLE_NO = 221

AREAS = (
    'revenue',
    'receivables',
    'inventory',
    'payables',
    'payroll',
    'fixed_assets',
    'cash',
)

CUES = {
    'revenue': ('Revenue', 'Sales'),
    'receivables': ('Accounts receivable', 'A/R'),
    'inventory': ('Inventory', 'Stock count'),
    'payables': ('Accounts payable', 'A/P'),
    'payroll': ('Payroll', 'Wages'),
    'fixed_assets': ('Fixed assets', 'Property and equipment'),
    'cash': ('Cash', 'Bank'),
}

ENTITIES = (
    'Harbor Supply Co',
    'Quillon Tools Ltd',
    'Bramble Freight Co',
    'Northline Mills Ltd',
    'Cedar Post Hardware Co',
    'Vesper Grain Co',
    'Oakridge Lumber Ltd',
    'Pellam Glass Co',
    'Sable Marine Supply Ltd',
    'Redcliff Aggregates Co',
    'Harrow Textiles Ltd',
    'Kiln Cooper Co',
    'Westmarch Paper Ltd',
    'Fallow Field Seed Co',
    'Ironwharf Castings Ltd',
    'Mossglen Ceramics Co',
    'Dunwick Rope Co',
    'Calder Valve Ltd',
    'Pineholt Feed Co',
    'Rookery Tin Ltd',
    'Ashlan Pumps Co',
    'Bellweather Canvas Ltd',
    'Cinder Lane Brick Co',
    'Driftwood Netting Ltd',
    'Elm Street Foundry Co',
    'Foxhollow Malt Ltd',
    'Greyslate Tile Co',
    'Highwater Cordage Ltd',
    'Ivybridge Joinery Co',
    'Jasper Hill Quarry Ltd',
    'Kestrel Bindery Co',
    'Lowmere Dairies Ltd',
    'Marrowgate Steel Co',
    'Ninth Ward Storage Ltd',
    'Orchard Bend Oils Co',
    'Plover Creek Mills Ltd',
    'Quarry Lane Lime Co',
    'Rushwick Hides Ltd',
    'Stoneferry Boats Co',
    'Thornfield Wire Ltd',
    'Upland Malt Co',
    'Vale and Rowan Ltd',
    'Whitlow Gears Co',
    'Yarrow Glass Ltd',
    'Zephyr Cartage Co',
    'Amberline Textiles Ltd',
    'Brightwater Pipe Co',
    'Copperbeech Tools Ltd',
)

PERIODS = (
    '2023-06-30',
    '2023-12-31',
    '2024-03-31',
    '2024-06-30',
    '2024-09-30',
    '2024-12-31',
    '2025-01-31',
    '2025-03-31',
    '2025-06-30',
    '2025-09-30',
    '2025-12-31',
    '2026-02-28',
    '2026-04-30',
    '2026-06-30',
    '2026-08-31',
    '2026-12-31',
)

PREFIXES = (
    'T-',
    'B-',
    'WP-',
    'AA-',
    'S-',
    'L-',
    'R-',
    'K-',
    'M-',
    'D-',
)

COUNTS = (4, 5, 3, 6, 4, 8, 3, 7, 10, 5)

PRESETS = {
    0: ('material_over', 'immaterial_over', 'immaterial_under', 'tie'),
    1: ('just_over_trivial', 'immaterial_under', 'boundary_trivial', 'tie'),
    2: ('exact_material', 'immaterial_under', 'tie'),
    3: ('material_over', 'material_under', 'immaterial_over', 'tie'),
    4: ('negative_ledger', 'immaterial_under', 'tie', 'trivial_small'),
    5: ('material_over', 'immaterial_under', 'tie', 'just_over_trivial'),
    6: ('zero_verified', 'immaterial_under', 'tie'),
    7: ('immaterial_over', 'material_under', 'boundary_trivial', 'tie', 'trivial_small'),
    8: ('material_over', 'immaterial_over', 'immaterial_under', 'tie', 'trivial_small'),
    9: ('material_under', 'exact_material', 'tie', 'boundary_trivial'),
}

FILLER = ('material_over', 'tie', 'trivial_small', 'immaterial_over')

UNDER = ('immaterial_under', 'material_under')

WORDS = (
    'alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot',
    'golf', 'hotel', 'india', 'juliet', 'kilo', 'lima',
    'mike', 'november', 'oscar', 'papa', 'quebec', 'romeo',
    'sierra', 'tango', 'uniform', 'victor', 'whiskey', 'xray',
    'yankee', 'zulu',
)

BLANK = chr(10)

PATTERNS = (
    '{ref}  {cue}  {rec}  {ver}',
    '{cue} | {ref} | {ver} | {rec}',
    'Sheet {ref}' + BLANK + 'Section name' + BLANK + '{cue}' + BLANK + 'Book amount' + BLANK + '{rec}' + BLANK + 'Supported amount' + BLANK + '{ver}',
    '{ref} :: {rec} :: {ver} :: {cue}',
    'Reference {ref}' + BLANK + 'Section {cue}' + BLANK + 'Books {rec}' + BLANK + 'Evidence {ver}',
    '{cue} ~ {ver} ~ {rec} ~ {ref}',
    '({ref}) [{cue}] supported {ver} books {rec}',
    '{ver} || {rec} || {cue} || {ref}',
    '{ref}; {cue}; ledger {rec}; support {ver}',
    '{cue} -- {ref} -- {rec} -- {ver}',
)

SEPS = (
    BLANK,
    BLANK,
    BLANK + BLANK,
    BLANK,
    BLANK + BLANK,
    BLANK,
    BLANK,
    BLANK,
    BLANK,
    BLANK,
)

TEMPLATES = (
'''ENGAGEMENT WORKPAPER
Folio {folio}

Client name
{entity}

Period end
{period_end}

Scoping
Overall materiality
{mat}
Clearly trivial threshold
{triv}

Nature of work
The lines below were selected from the general ledger during fieldwork and agreed to invoices, replies, recount sheets, or recomputations held in this section. Figures stay in the order the sample was tested. This sheet is the source for the detailed findings report.

Tickmark legend
V agreed to a reply or an invoice
R agreed to a recount sheet
C recomputed from source documents

Testing grid
Columns run reference, section, per ledger, per support.
{grid}

Prepared by Nora Pell
Reviewed by Edith Marsh
''',
'''SAMPLE REGISTER
Folio {folio}

The register lists every selection tested for the period. Evidence was read before the book amount was copied into the last column. Reviewers draft the detailed findings report from this register and the scoping amounts that follow it.

Columns run section, reference, supported amount, book amount.
{grid}

Engagement
Reporting entity
{entity}
Period closed
{period_end}

Planning amounts copied from the scoping memorandum
Overall materiality
{mat}
Clearly trivial threshold
{triv}

Prepared by Caleb Frost
Reviewed by Mina Holt
''',
'''BINDER DETAIL SHEETS
Folio {folio}

Entity
{entity}

Close date
{period_end}

Each detail sheet below is one tested selection, kept in test order. The book amount is the client figure and the supported amount is the figure agreed to evidence. Planning amounts sit at the back of the packet for the detailed findings report.

{grid}

Planning box
Overall materiality
{mat}
Clearly trivial threshold
{triv}

Prepared by Ruth Calder
Reviewed by Owen Briggs
''',
'''LEAD TIE OUT
Folio {folio}

Name
{entity}
As of
{period_end}

Clearly trivial threshold
{triv}
Overall materiality
{mat}

This lead lists the sample in test order so it can be tied to the evidence file. The findings report is drafted only after the tie out is reviewed. Scoping amounts are stated above the grid.

Columns run reference, book amount, supported amount, section.
{grid}

Prepared by Lila Crowe
Reviewed by Seth Adler
''',
'''FIELDWORK LOG
Folio {folio}

Procedure
Selections were vouched or recomputed and both amounts were written next to the section name. No report text has been drafted on this log. Scope and the client identification sit below the selections.

{grid}

Scope carried forward
Overall materiality
{mat}
Clearly trivial threshold
{triv}

Client
{entity}
Period end date
{period_end}

Prepared by June Parr
Reviewed by Hugo Kent
''',
'''SENIOR REVIEW COPY
Folio {folio}

Client under review
{entity}

The senior copied the tested sample into the grid for the findings report. Differences are not computed in this copy. Scoping and the period sit around the grid so each line can be classified while the report is prepared.

Overall materiality
{mat}

Period end
{period_end}

Clearly trivial threshold
{triv}

Grid headers run section, evidence, books, reference.
{grid}

Prepared by Ada Quinn
Reviewed by Neil Frost
''',
'''SECTION INDEX
Folio {folio}

How to read a row
A row gives the reference, the section, the supported amount, and the amount on the books. The index is the sampling record used to prepare the detailed findings report. Cover data for the engagement is printed under the rows.

{grid}

File cover data
Legal name
{entity}
Balance date
{period_end}
Overall materiality
{mat}
Clearly trivial threshold
{triv}

Prepared by Bess Adler
Reviewed by Carl Hogan
''',
'''SCOPING AND TEST GRID
Folio {folio}

Planning
Clearly trivial threshold
{triv}
Overall materiality
{mat}
Reporting entity
{entity}
Period end
{period_end}

Work done
The team agreed each supported figure to a reply, an invoice, a recount sheet, or a recomputation. The grid stays in testing order. It is the basis for the detailed findings report.

Order of columns: per support, per ledger, section, reference.
{grid}

Prepared by Dora Lang
Reviewed by Felix Moore
''',
'''TRANSMITTAL SCHEDULE
Folio {folio}

Attached is the tested sample for the findings report. The schedule is the attachment. Scoping amounts are typed under the schedule. The detailed findings report has not been written yet.

{grid}

Engagement name
{entity}
Period end
{period_end}
Overall materiality
{mat}
Clearly trivial threshold
{triv}

Prepared by Greta Snow
Reviewed by Hugh Palmer
''',
'''PERMANENT FILE EXTRACT
Folio {folio}

Source note
Copied from the fieldwork binder for preparation of the detailed findings report. Amounts were not adjusted when they were copied. The sample remains in test order.

Client
{entity}

Columns are section, reference, per ledger, per support.
{grid}

Period end
{period_end}

Overall materiality
{mat}

Clearly trivial threshold
{triv}

Prepared by Inez Ward
Reviewed by Joel Trent
''',
)


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def randint(self, lo, hi):
        if lo > hi:
            raise RuntimeError('bad range')
        span = hi - lo + 1
        n = self.n
        seed = self.seed
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n += 1
        return lo + int.from_bytes(digest, 'big') % span

    def choice(self, seq):
        return seq[self.randint(0, len(seq) - 1)]


def shuffled(draw, seq):
    items = list(seq)
    i = len(items) - 1
    while i > 0:
        j = draw.randint(0, i)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def cents_to_text(cents):
    if cents < 0:
        return '-' + cents_to_text(-cents)
    whole, rem = divmod(cents, 100)
    if rem == 0:
        return str(whole)
    if rem == 25:
        return str(whole) + '.25'
    if rem == 50:
        return str(whole) + '.5'
    if rem == 75:
        return str(whole) + '.75'
    raise RuntimeError('cents')


def text_to_number(text):
    if '.' in text:
        return float(text)
    return int(text)


def ok_amount(cents, used, banned, allow_zero=False):
    if cents == 0 and not allow_zero:
        return False
    text = cents_to_text(cents)
    if text in used:
        return False
    bare = text[1:] if text.startswith('-') else text
    if '.' not in bare and abs(int(text)) in banned:
        return False
    return True


def rand_amount(draw, lo, hi, want_cents, negative):
    dollars = draw.randint(lo, hi)
    if want_cents:
        rem = draw.choice((25, 50, 75))
    else:
        rem = 0
    cents = dollars * 100 + rem
    if negative:
        cents = -cents
    return cents


def scan_amount(lo, hi, want_cents, negative, pred):
    rems = (25, 50, 75) if want_cents else (0,)
    dollars = lo
    while dollars <= hi:
        for rem in rems:
            cents = dollars * 100 + rem
            if negative:
                cents = -cents
            if pred(cents):
                return cents
        dollars += 1
    return None


def search(draw, lo, hi, want_cents, negative, pred):
    for _ in range(2500):
        cents = rand_amount(draw, lo, hi, want_cents, negative)
        if pred(cents):
            return cents
    found = scan_amount(lo, hi, want_cents, negative, pred)
    if found is None:
        raise RuntimeError('amount search failed')
    return found


def diff_abs_for(draw, role, trivial_c, mat_c, want_cents):
    step = 25 if want_cents else 100
    if role == 'boundary_trivial':
        return trivial_c
    if role == 'just_over_trivial':
        return trivial_c + step
    if role == 'trivial_small':
        upper = trivial_c - step
        if upper < step:
            raise RuntimeError('trivial window')
        k = draw.randint(1, upper // step)
        return k * step
    if role == 'exact_material':
        return mat_c
    if role in ('material_over', 'material_under'):
        k = draw.randint(1, 20)
        return mat_c + k * step
    if role in ('immaterial_over', 'immaterial_under'):
        low = trivial_c + step
        high = mat_c - step
        if high < low:
            raise RuntimeError('immaterial window')
        k = draw.randint(0, (high - low) // step)
        return low + k * step
    raise RuntimeError('role')


def pick_trivial(draw, want_cents, banned):
    def pred(cents):
        return cents > 0 and ok_amount(cents, set(), banned)

    return search(draw, 40, 320, want_cents, False, pred)


def pick_materiality(draw, triv_c, want_cents, banned):
    used = {cents_to_text(triv_c)}
    base = triv_c // 100

    def pred(cents):
        return cents > triv_c and ok_amount(cents, used, banned)

    return search(draw, base + 900, base + 7000, want_cents, False, pred)


def pick_pair(draw, role, trivial_c, mat_c, used, banned, want_cents):
    step = 25 if want_cents else 100

    def accept(rec, ver):
        if rec == ver and role != 'tie':
            return False
        if role != 'tie' and ver == 0 and role != 'zero_verified':
            return False
        if role == 'tie':
            return ok_amount(rec, used, banned)
        allow0 = role == 'zero_verified'
        return ok_amount(rec, used, banned) and ok_amount(ver, used, banned, allow_zero=allow0)

    def commit(rec, ver):
        used.add(cents_to_text(rec))
        if role != 'tie':
            used.add(cents_to_text(ver))
        return rec, ver

    if role == 'tie':
        rec = search(draw, 20000, 90000, want_cents, False, lambda c: accept(c, c))
        return commit(rec, rec)

    if role == 'zero_verified':
        lo = mat_c // 100 + 800
        hi = lo + 6000

        def pred(cents):
            return cents > mat_c and accept(cents, 0)

        rec = search(draw, lo, hi, False, False, pred)
        return commit(rec, 0)

    if role == 'negative_ledger':
        diff = mat_c + step

        def pred(cents):
            ver = cents - diff
            return cents < 0 and ver < 0 and accept(cents, ver)

        rec = search(draw, 1500, 12000, want_cents, True, pred)
        return commit(rec, rec - diff)

    mag = diff_abs_for(draw, role, trivial_c, mat_c, want_cents)
    diff = -mag if role in UNDER else mag

    def pred(cents):
        return accept(cents, cents - diff)

    rec = search(draw, 20000, 90000, want_cents, False, pred)
    return commit(rec, rec - diff)


def pick_areas(draw, n, slot):
    must = AREAS[slot % len(AREAS)]
    rest = shuffled(draw, [area for area in AREAS if area != must])
    chosen = [must] + rest
    if n < len(chosen):
        chosen = chosen[:n]
    while len(chosen) < n:
        chosen.append(draw.choice(AREAS))
    return shuffled(draw, chosen)


def roles_for(draw, slot, n):
    roles = list(PRESETS[slot])
    k = 0
    while len(roles) < n:
        roles.append(FILLER[k % len(FILLER)])
        k += 1
    return shuffled(draw, roles[:n])


def make_refs(draw, n, slot, banned):
    prefix = PREFIXES[slot]
    seen = []
    refs = []
    guard = 0
    while len(refs) < n:
        guard += 1
        if guard > 5000:
            raise RuntimeError('refs')
        suffix = draw.randint(11, 89)
        if suffix in seen:
            continue
        seen.append(suffix)
        banned.add(suffix)
        refs.append(prefix + str(suffix))
    return refs


def date_banned(iso):
    year, month, day = iso.split('-')
    return {int(year), int(month), int(day)}


def folio_for(index):
    return WORDS[index % 26] + ' ' + WORDS[(index * 5 + 3) % 26]


def render(slot, ctx):
    blocks = []
    for item in ctx['items']:
        blocks.append(PATTERNS[slot].format(
            ref=item['ref'],
            cue=item['cue'],
            rec=item['rec'],
            ver=item['ver'],
        ))
    grid = SEPS[slot].join(blocks)
    return TEMPLATES[slot].format(
        folio=ctx['folio'],
        entity=ctx['entity'],
        period_end=ctx['period_end'],
        mat=ctx['mat'],
        triv=ctx['triv'],
        grid=grid,
    )


def make_id(index):
    if index < 100:
        body = '221-' + format(index, '02d')
    else:
        body = '221-' + str(index)
    if not 1 <= len(body) <= 40:
        raise RuntimeError('id length')
    for ch in body:
        if not (ch.isalnum() or ch == '-'):
            raise RuntimeError('id char')
    return 'v-' + body


def stated(text, phrase):
    start = 0
    plen = len(phrase)
    if plen == 0:
        return False
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ' '
        after = text[i + plen] if i + plen < len(text) else ' '
        if (not before.isalnum()) and (not after.isalnum()):
            return True
        start = i + 1


def stated_number(text, token):
    start = 0
    n = len(token)
    if n == 0:
        return False
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ' '
        after = text[i + n] if i + n < len(text) else ' '
        if after.isdigit():
            start = i + 1
            continue
        if token.startswith('-'):
            if before.isalnum():
                start = i + 1
                continue
            return True
        if before.isdigit() or before == '-':
            start = i + 1
            continue
        return True


def wording_key(text):
    parts = []
    in_digits = False
    in_space = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                parts.append('0')
                in_digits = True
            in_space = False
        elif ch.isspace():
            in_digits = False
            if not in_space:
                parts.append(' ')
                in_space = True
        else:
            in_digits = False
            in_space = False
            parts.append(ch)
    return ''.join(parts).strip()


def fold_input(text):
    return ' '.join(text.lower().split())


def check_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, int):
        return True
    scaled = value * 100
    return abs(scaled - round(scaled)) < 1e-6


def check_row(row, mat_text, triv_text, shown):
    if set(row.keys()) != {'id', 'sample_no', 'input', 'facts'}:
        raise RuntimeError('row keys')
    if 'expected' in row:
        raise RuntimeError('expected')
    text = row['input']
    facts = row['facts']
    if tuple(facts.keys()) != (
        'entity',
        'period_end',
        'materiality',
        'trivial_threshold',
        'items',
    ):
        raise RuntimeError('fact keys')
    if not isinstance(facts['entity'], str) or facts['entity'].strip() == '':
        raise RuntimeError('entity')
    if not isinstance(facts['period_end'], str) or facts['period_end'].strip() == '':
        raise RuntimeError('period')
    if not stated(text, facts['entity']):
        raise RuntimeError('entity not stated')
    if not stated(text, facts['period_end']):
        raise RuntimeError('period not stated')
    if ',' in mat_text or '$' in mat_text or ',' in triv_text or '$' in triv_text:
        raise RuntimeError('threshold text')
    if not stated_number(text, mat_text):
        raise RuntimeError('mat not stated')
    if not stated_number(text, triv_text):
        raise RuntimeError('triv not stated')
    if text_to_number(mat_text) != facts['materiality']:
        raise RuntimeError('mat mismatch')
    if text_to_number(triv_text) != facts['trivial_threshold']:
        raise RuntimeError('triv mismatch')
    if not check_number(facts['materiality']) or not check_number(facts['trivial_threshold']):
        raise RuntimeError('threshold type')
    if facts['materiality'] <= facts['trivial_threshold']:
        raise RuntimeError('threshold order')
    items = facts['items']
    if not isinstance(items, list) or not (3 <= len(items) <= 10):
        raise RuntimeError('item count')
    if len(items) != len(shown):
        raise RuntimeError('shown count')
    refs = []
    for fact, item in zip(items, shown):
        if tuple(fact.keys()) != ('ref', 'area', 'recorded', 'verified'):
            raise RuntimeError('item keys')
        if not isinstance(fact['ref'], str) or fact['ref'].strip() == '':
            raise RuntimeError('ref')
        if fact['area'] not in AREAS:
            raise RuntimeError('area')
        if item['cue'] not in CUES[fact['area']]:
            raise RuntimeError('cue')
        if not check_number(fact['recorded']) or not check_number(fact['verified']):
            raise RuntimeError('amount type')
        if text_to_number(item['rec']) != fact['recorded']:
            raise RuntimeError('recorded mismatch')
        if text_to_number(item['ver']) != fact['verified']:
            raise RuntimeError('verified mismatch')
        if not stated(text, fact['ref']):
            raise RuntimeError('ref not stated')
        if not stated(text, item['cue']):
            raise RuntimeError('cue not stated')
        if not stated_number(text, item['rec']):
            raise RuntimeError('recorded not stated')
        if not stated_number(text, item['ver']):
            raise RuntimeError('verified not stated')
        refs.append(fact['ref'])
    if len(set(refs)) != len(refs):
        raise RuntimeError('duplicate ref')
    if row['sample_no'] != SAMPLE_NO:
        raise RuntimeError('sample')
    ident = row['id']
    if not isinstance(ident, str) or not ident.startswith('v-'):
        raise RuntimeError('id')
    body = ident[2:]
    if not (1 <= len(body) <= 40):
        raise RuntimeError('id length')
    for ch in body:
        if not (ch.isalnum() or ch == '-'):
            raise RuntimeError('id char')


def check_set(rows, per_task):
    if len(rows) != per_task:
        raise RuntimeError('count')
    folds = []
    words = []
    ids = []
    seen_areas = set()
    for row in rows:
        if row['sample_no'] != SAMPLE_NO:
            raise RuntimeError('sample')
        folds.append(fold_input(row['input']))
        words.append(wording_key(row['input']))
        ids.append(row['id'])
        for item in row['facts']['items']:
            seen_areas.add(item['area'])
    if len(set(folds)) != len(folds):
        raise RuntimeError('duplicate input')
    if len(set(ids)) != len(ids):
        raise RuntimeError('duplicate id')
    if rows and len(seen_areas) < 2:
        raise RuntimeError('enum variety')
    if per_task >= 2:
        counts = {}
        for key in words:
            counts[key] = counts.get(key, 0) + 1
        if max(counts.values()) * 2 > per_task:
            raise RuntimeError('wording variety')


def generate(seed, per_task):
    if per_task <= 0:
        return []
    draw = Draw(str(seed))
    entities = shuffled(draw, ENTITIES)
    rows = []
    for index in range(per_task):
        slot = index % 10
        entity = entities[index % len(entities)]
        period = draw.choice(PERIODS)
        n_items = COUNTS[slot]
        areas = pick_areas(draw, n_items, slot)
        roles = roles_for(draw, slot, n_items)
        banned = date_banned(period)
        refs = make_refs(draw, n_items, slot, banned)
        want_cents = slot in (5, 7)
        triv_c = pick_trivial(draw, want_cents, banned)
        mat_c = pick_materiality(draw, triv_c, want_cents, banned)
        used = {cents_to_text(triv_c), cents_to_text(mat_c)}
        shown = []
        fact_items = []
        for j in range(n_items):
            rec_c, ver_c = pick_pair(
                draw,
                roles[j],
                triv_c,
                mat_c,
                used,
                banned,
                want_cents,
            )
            rec_t = cents_to_text(rec_c)
            ver_t = cents_to_text(ver_c)
            cue = draw.choice(CUES[areas[j]])
            shown.append({
                'ref': refs[j],
                'cue': cue,
                'rec': rec_t,
                'ver': ver_t,
            })
            fact_items.append({
                'ref': refs[j],
                'area': areas[j],
                'recorded': text_to_number(rec_t),
                'verified': text_to_number(ver_t),
            })
        mat_text = cents_to_text(mat_c)
        triv_text = cents_to_text(triv_c)
        ctx = {
            'entity': entity,
            'period_end': period,
            'mat': mat_text,
            'triv': triv_text,
            'folio': folio_for(index),
            'items': shown,
        }
        text = render(slot, ctx)
        row = {
            'id': make_id(index),
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': {
                'entity': entity,
                'period_end': period,
                'materiality': text_to_number(mat_text),
                'trivial_threshold': text_to_number(triv_text),
                'items': fact_items,
            },
        }
        check_row(row, mat_text, triv_text, shown)
        rows.append(row)
    check_set(rows, per_task)
    return rows


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = parser.parse_args()
    rows = generate(args.seed, args.per_task)
    nl = chr(10)
    for row in rows:
        sys.stdout.write(json.dumps(row, allow_nan=False))
        sys.stdout.write(nl)


if __name__ == '__main__':
    main()
