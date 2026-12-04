import argparse
import hashlib
import json
import sys


SAMPLE_NO = 274
POOL = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0)
FACTORS = (0.5, 2.5, 1.5, 1.0, 2.0, 3.0, 0.5, 4.0, 10.0, 1.5)
PREFIX = ('P-', 'Lot-', 'DW-', 'BN-', 'Q-', 'Site-', 'Row-', 'U-', 'K-', 'Case-')
CODE = {'Coastal': 'CST', 'Inland': 'INL', 'Highland': 'HLD'}
GROUP_OF = {'coastal': 'Coastal', 'inland': 'Inland', 'highland': 'Highland'}
ROLES = (
    ('ok', 'high', 'missing', 'dup', 'min', 'ok'),
    ('low', 'ok', 'missing', 'max', 'dup', 'ok'),
    ('missing', 'min', 'high', 'ok', 'low', 'max'),
    ('ok', 'low', 'missing', 'dup', 'max', 'ok'),
    ('ok', 'high', 'missing', 'dup', 'ok', 'ok'),
    ('ok', 'ok', 'dup0', 'ok', 'dup1', 'ok'),
    ('min', 'high', 'max', 'low', 'ok', 'ok'),
    ('missing', 'ok', 'missing', 'max', 'ok', 'missing'),
    ('missing', 'dup', 'ok', 'high', 'ok', 'ok'),
    ('ok', 'missing', 'ok', 'dup', 'high', 'max'),
)
GROUPS = (
    ('Coastal', 'Highland', 'Inland', 'Coastal', 'Inland', 'Highland'),
    ('Inland', 'Coastal', 'Highland', 'Inland', 'Coastal', 'Highland'),
    ('Inland', 'Coastal', 'Highland', 'Highland', 'Coastal', 'Inland'),
    ('Coastal', 'Inland', 'Highland', 'Coastal', 'Inland', 'Highland'),
    ('Coastal', 'Inland', 'Highland', 'Highland', 'Inland', 'Highland'),
    ('Coastal', 'Inland', 'Highland', 'Coastal', 'Inland', 'Highland'),
    ('Coastal', 'Highland', 'Inland', 'Coastal', 'Highland', 'Inland'),
    ('Coastal', 'Inland', 'Highland', 'Coastal', 'Highland', 'Inland'),
    ('Highland', 'Coastal', 'Inland', 'Inland', 'Coastal', 'Highland'),
    ('Inland', 'Highland', 'Coastal', 'Highland', 'Coastal', 'Highland'),
)
WEIGHT_KEYS = (
    ('coastal', 'inland', 'highland'),
    ('highland', 'inland', 'coastal'),
    ('inland', 'coastal', 'highland'),
    ('highland', 'coastal', 'inland'),
    ('coastal', 'highland', 'inland'),
    ('inland', 'highland', 'coastal'),
    ('coastal', 'inland', 'highland'),
    ('highland', 'coastal', 'inland'),
    ('inland', 'coastal', 'highland'),
    ('highland', 'inland', 'coastal'),
)
COVERS = (
    (
        'CODEBOOK CARD',
        'Cedar District housing study',
        'Item on the instrument: occupied rooms',
        'Source file CD-HOUSING',
        'The keyed rows follow the order the forms were opened.',
        'Prepare this return for the analysis file.',
    ),
    (
        'KEYED RETURN, READ THE DECK BEFORE THE CARD',
        'Milltown well survey',
        'Item on the instrument: depth in centimeters',
        'Source file MW-WELLS',
        'Do not sort the deck; key order is the audit order.',
        'This packet is the processing copy.',
    ),
    (
        'COLUMN LAYOUT FOR THE RAW DECK',
        'Red Clay moisture canvas',
        'Item on the instrument: moisture index',
        'Source file RC-MOIST',
        'The deck below runs top to bottom as the forms arrived.',
        'Hand this deck to processing as received.',
    ),
    (
        'OFFICE MEMO FOR THE PROCESSING DESK',
        'East Fork delay count',
        'Item on the instrument: delay minutes',
        'Source file EF-DELAY',
        'The roster follows the clerk stack, not the form number.',
        'Edit the roster before analysis.',
    ),
    (
        'VARIABLE DICTIONARY PAGE',
        'Pine Barrens yield round',
        'Item on the instrument: yield in kilograms',
        'Source file PB-YIELD',
        'Entry order on this page is the order to keep.',
        'The dictionary and the keyed cases travel together.',
    ),
    (
        'BATCH DELIVERY LOG',
        'Orchard Lane vacancy canvas',
        'Item on the instrument: vacant months',
        'Source file OL-VAC',
        'Log sequence is the sequence the packets were received.',
        'The log and the card are one packet.',
    ),
    (
        'EDIT WORKSHEET',
        'Glassworks output sheet',
        'Item on the instrument: pieces finished',
        'Source file GW-OUT',
        'Worksheet rows follow the batch stack.',
        'Edit the worksheet before analysis.',
    ),
    (
        'INTERVIEW COVER SHEET AND ROSTER',
        'North County visit tally',
        'Item on the instrument: visits logged',
        'Source file NC-VISIT',
        'Roster order is the order interviews were closed.',
        'The cover and the roster are one packet.',
    ),
    (
        'TRANSMITTAL FROM THE FIELD DESK',
        'River Ward bicycle count',
        'Item on the instrument: bicycles counted',
        'Source file RW-BIKE',
        'The list below was left unsorted.',
        'Processing receives this transmittal unedited.',
    ),
    (
        'INSTRUMENT APPENDIX',
        'West Bench frost probe',
        'Item on the instrument: frost centimeters',
        'Source file WB-FROST',
        'This listing keeps the order from the field.',
        'The appendix is the processing copy of the item.',
    ),
)
SPEC_TITLES = (
    'Card entries',
    'Sample card, after the deck',
    'Foot of the column layout',
    'Card copied onto the memo',
    'Dictionary entries',
    'Card taped to the log',
    'Spec block on the worksheet',
    'Cover entries',
    'Card quoted in the transmittal',
    'Definitions on the appendix',
)
SPEC_LABELS = (
    ('Unanswered mark', 'Floor of kept scores', 'Ceiling of kept scores', 'Multiplier for a kept score'),
    ('Sentinel for a blank item', 'Smallest score retained', 'Largest score retained', 'Scale applied to a retained score'),
    ('Blank item marker', 'Lower end of the kept band', 'Upper end of the kept band', 'Conversion constant'),
    ('Mark used when the item was skipped', 'Floor retained on this item', 'Ceiling retained on this item', 'Rescale constant'),
    ('Skipped-item sentinel', 'Only retained score, low end', 'Only retained score, high end', 'Rescale constant on the card'),
    ('Empty answer mark', 'Bottom of the kept band', 'Top of the kept band', 'Multiplier written on the card'),
    ('Unanswered punch', 'Floor kept on this item', 'Ceiling kept on this item', 'Constant the kept figure is scaled by'),
    ('No reply mark', 'Smallest figure kept', 'Largest figure kept', 'Scaling constant'),
    ('Blank sentinel on the card', 'Lowest figure retained', 'Highest figure retained', 'Multiplier on the card'),
    ('Item left blank is stored as', 'Bottom retained figure', 'Top retained figure', 'Scaling constant for a retained figure'),
)
WEIGHT_TITLES = (
    'Design weights',
    'Weights copied from the sample plan',
    'Design weights for the three strata',
    'Sample-plan weights',
    'Weights in the dictionary',
    'Weights noted on the log',
    'Weights for this round',
    'Weights printed on the cover',
    'Weights supplied with the transmittal',
    'Weights defined for this item',
)
WEIGHT_HEADERS = (
    'code ; name ; design weight',
    'name, code, design weight',
    'code    design weight    name',
    'name / design weight / code',
    'code -> design weight -> name',
    'design weight :: name :: code',
    'name [code] design weight',
    'code = name = design weight',
    'design weight ~ code ~ name',
    'name // design weight // code',
)
DATA_TITLES = (
    'Keyed forms',
    'Deck in key order',
    'Raw deck',
    'Clerk roster',
    'Keyed cases',
    'Receipt lines',
    'Stack listing',
    'Interview lines',
    'Opened forms',
    'Field listing',
)
DATA_HEADERS = (
    'Dwelling ; stratum ; keyed score',
    'dwelling, stratum, keyed score',
    'dwelling        stratum  keyed score',
    'Form / stratum / keyed figure',
    'Case -> stratum -> keyed figure',
    'Case :: stratum :: keyed figure',
    'Row [stratum] keyed figure',
    'Form = stratum = keyed figure',
    'Opened form, then stratum, then keyed figure',
    'Field id // stratum // keyed figure',
)
SECTION_ORDER = (
    ('S', 'W', 'D'),
    ('D', 'W', 'S'),
    ('D', 'S', 'W'),
    ('W', 'S', 'D'),
    ('W', 'D', 'S'),
    ('S', 'D', 'W'),
    ('D', 'W', 'S'),
    ('W', 'D', 'S'),
    ('S', 'D', 'W'),
    ('D', 'S', 'W'),
)
ENDS = (
    'End of codebook card.',
    'End of keyed return.',
    'End of column layout.',
    'End of office memo.',
    'End of dictionary page.',
    'End of delivery log.',
    'End of edit worksheet.',
    'End of interview packet.',
    'End of field transmittal.',
    'End of instrument appendix.',
)


def take(seed, cursor):
    n = cursor[0]
    cursor[0] = n + 1
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:8], 'big')


def whole(n):
    return str(int(n))


def one_dec(n):
    return f'{n:.1f}'


def band(kind, seed, cursor):
    if kind == 0:
        lo = 40 + take(seed, cursor) % 80
        hi = lo + 150 + take(seed, cursor) % 250
        return lo, hi, -99
    if kind == 1:
        lo = 5 + take(seed, cursor) % 30
        hi = lo + 60 + take(seed, cursor) % 140
        return lo, hi, 999
    if kind == 2:
        lo = take(seed, cursor) % 15
        hi = lo + 40 + take(seed, cursor) % 40
        miss = lo + 8 + take(seed, cursor) % 10
        return lo, hi, miss
    if kind == 3:
        lo = -70 + take(seed, cursor) % 30
        hi = 10 + take(seed, cursor) % 40
        return lo, hi, -999
    if kind == 4:
        point = 8 + take(seed, cursor) % 30
        miss = -99 if take(seed, cursor) % 2 == 0 else 999
        return point, point, miss
    if kind == 5:
        lo = 100 + take(seed, cursor) % 50
        hi = lo + 80 + take(seed, cursor) % 120
        return lo, hi, -99
    if kind == 6:
        lo = 15 + take(seed, cursor) % 40
        hi = lo + 25 + take(seed, cursor) % 60
        return lo, hi, -99
    if kind == 7:
        lo = 20 + take(seed, cursor) % 40
        hi = lo + 50 + take(seed, cursor) % 100
        return lo, hi, 999
    if kind == 8:
        lo = 30 + take(seed, cursor) % 40
        hi = lo + 70 + take(seed, cursor) % 80
        return lo, hi, -99
    lo = 12 + take(seed, cursor) % 30
    hi = lo + 40 + take(seed, cursor) % 70
    return lo, hi, -99


def three_weights(seed, cursor):
    chosen = []
    for _ in range(3):
        x = POOL[take(seed, cursor) % len(POOL)]
        for _step in range(len(POOL)):
            if x not in chosen:
                break
            x = POOL[(POOL.index(x) + 1) % len(POOL)]
        chosen.append(x)
    return {'coastal': chosen[0], 'inland': chosen[1], 'highland': chosen[2]}


def make_ids(kind, seed, cursor):
    start = 1200 + take(seed, cursor) % 4000
    step = 3 + take(seed, cursor) % 20
    seq = [f'{PREFIX[kind]}{start + i * step}' for i in range(6)]
    return [seq[j] for j in (2, 5, 0, 4, 1, 3)]


def pick_inside(lo, hi, miss, slot):
    span = hi - lo + 1
    v = lo + (slot % span)
    if v != miss:
        return v
    if lo != miss:
        return lo
    return hi


def raw_for(role, kind, lo, hi, miss, src, slot):
    if role == 'missing':
        return miss
    if role == 'min':
        return lo if lo != miss else lo + 1
    if role == 'max':
        return hi if hi != miss else hi - 1
    if role == 'low':
        v = lo - 1 - (slot % 5)
        return v if v != miss else lo - 6
    if role == 'high':
        v = hi + 1 + (slot % 5)
        return v if v != miss else hi + 6
    if role in ('dup', 'dup0', 'dup1'):
        if kind in (3, 4, 9):
            v = hi + 8 + (slot % 5)
            return v if v != miss else v + 1
        v = pick_inside(lo, hi, miss, slot)
        if v != src:
            return v
        alt = hi if src != hi and hi != miss else lo
        if alt == miss or alt == src:
            return hi + 2
        return alt
    return pick_inside(lo, hi, miss, slot)


def build_facts(seed, index, kind):
    cursor = [index * 100]
    lo, hi, miss = band(kind, seed, cursor)
    weights = three_weights(seed, cursor)
    ids = make_ids(kind, seed, cursor)
    roles = ROLES[kind]
    groups = GROUPS[kind]
    raws = []
    for role in roles:
        slot = take(seed, cursor)
        if role in ('dup', 'dup0'):
            src = raws[0]
        elif role == 'dup1':
            src = raws[1]
        else:
            src = None
        raws.append(int(raw_for(role, kind, lo, hi, miss, src, slot)))
    if 'dup' in roles:
        ids[roles.index('dup')] = ids[0]
    if 'dup0' in roles:
        ids[roles.index('dup0')] = ids[0]
    if 'dup1' in roles:
        ids[roles.index('dup1')] = ids[1]
    records = []
    for i in range(6):
        records.append({'id': ids[i], 'group': groups[i], 'raw_value': raws[i]})
    return {
        'missing_code': int(miss),
        'range_min': int(lo),
        'range_max': int(hi),
        'unit_factor': float(FACTORS[kind]),
        'weights': weights,
        'records': records,
    }


def cue_for(group, kind, index):
    if kind == 5:
        return group if index % 2 else CODE[group]
    if kind in (1, 3, 7, 9):
        return group
    return CODE[group]


def spec_line(kind, label, num):
    if kind == 0:
        return f'{label} ; {num}'
    if kind == 1:
        return f'{label}, {num}'
    if kind == 2:
        return f'{label:<48}{num:>8}'
    if kind == 3:
        return f'{label} / {num}'
    if kind == 4:
        return f'{label} -> {num}'
    if kind == 5:
        return f'{label} :: {num}'
    if kind == 6:
        return f'{label} [{num}]'
    if kind == 7:
        return f'{label} = {num}'
    if kind == 8:
        return f'{num} ~ {label}'
    return f'{label} // {num}'


def weight_line(kind, code, word, num):
    if kind == 0:
        return f'{code} ; {word} ; {num}'
    if kind == 1:
        return f'{word}, {code}, {num}'
    if kind == 2:
        return f'{code:<6}{num:>8}  {word}'
    if kind == 3:
        return f'{word} / {num} / {code}'
    if kind == 4:
        return f'{code} -> {num} -> {word}'
    if kind == 5:
        return f'{num} :: {word} :: {code}'
    if kind == 6:
        return f'{word} [{code}] {num}'
    if kind == 7:
        return f'{code} = {word} = {num}'
    if kind == 8:
        return f'{num} ~ {code} ~ {word}'
    return f'{word} // {num} // {code}'


def data_line(kind, ident, cue, num):
    if kind == 0:
        return f'{ident} ; {cue} ; {num}'
    if kind == 1:
        return f'{ident}, {cue}, {num}'
    if kind == 2:
        return f'{ident:<12}{cue:<8}{num:>7}'
    if kind == 3:
        return f'{ident} / {cue} / {num}'
    if kind == 4:
        return f'{ident} -> {cue} -> {num}'
    if kind == 5:
        return f'{ident} :: {cue} :: {num}'
    if kind == 6:
        return f'{ident} [{cue}] {num}'
    if kind == 7:
        return f'{ident} = {cue} = {num}'
    if kind == 8:
        return f'({ident}) {cue} {num}'
    return f'{ident} // {cue} // {num}'


def render(kind, facts):
    spec = [SPEC_TITLES[kind]]
    shown = (
        whole(facts['missing_code']),
        whole(facts['range_min']),
        whole(facts['range_max']),
        one_dec(facts['unit_factor']),
    )
    for label, num in zip(SPEC_LABELS[kind], shown):
        spec.append(spec_line(kind, label, num))
    weight = [WEIGHT_TITLES[kind], WEIGHT_HEADERS[kind]]
    for key in WEIGHT_KEYS[kind]:
        group = GROUP_OF[key]
        weight.append(weight_line(kind, CODE[group], group, one_dec(facts['weights'][key])))
    data = [DATA_TITLES[kind], DATA_HEADERS[kind]]
    for index, rec in enumerate(facts['records']):
        cue = cue_for(rec['group'], kind, index)
        data.append(data_line(kind, rec['id'], cue, whole(rec['raw_value'])))
    blocks = {'S': spec, 'W': weight, 'D': data}
    parts = ['\n'.join(COVERS[kind])]
    for key in SECTION_ORDER[kind]:
        parts.append('\n'.join(blocks[key]))
    parts.append(ENDS[kind])
    return '\n\n'.join(parts)


def make_row(seed, index):
    kind = index % 10
    facts = build_facts(seed, index, kind)
    return {
        'id': f'v-t274-{index:02d}',
        'sample_no': SAMPLE_NO,
        'input': render(kind, facts),
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for index in range(args.per_task):
        sys.stdout.write(json.dumps(make_row(args.seed, index), ensure_ascii=False) + '\n')


if __name__ == '__main__':
    main()
