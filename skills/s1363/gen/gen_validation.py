import argparse
import hashlib
import json
import sys

# Blind validation cases for production records, sample 1363.

SAMPLE_NO = 1363
NL = chr(10)
TAB = chr(9)

TYPES = ('roasted', 'baked', 'dried')
CUES = {
    'roasted': ('roast', 'roasting'),
    'baked': ('bake', 'baking'),
    'dried': ('dry', 'drying'),
}

MACHINES = (
    'Drum Line 2',
    'Tunnel Unit B',
    'Belt Unit 4',
    'Batch Kiln 1',
    'Deck Unit 3',
    'Rotary Unit C',
    'Cylinder 7',
    'Hearth Unit A',
    'Tray Unit 5',
    'Spiral Unit 6',
    'Pan Line 8',
    'Zone Cabinet 9',
)

PRODUCTS = (
    'Almond Lot',
    'Rye Loaf',
    'Apple Ring',
    'Cocoa Nib',
    'Oat Crisp',
    'Chile Flake',
    'Barley Malt',
    'Corn Puff',
    'Sesame Stick',
    'Peach Slice',
    'Pecan Half',
    'Millet Square',
)

PLANTS = (
    'Northline Snack Plant',
    'Hillcrest Grain Works',
    'Lakeshore Mill Kitchen',
    'Ironwood Pantry Plant',
    'Brightfield Grain Hall',
    'Stonebridge Food Plant',
    'Fairmeadow Cook Hall',
    'Oakridge Provision Plant',
    'Silverbrook Food Hall',
    'Windham Grain Kitchen',
)

MARKS = (
    'amber', 'birch', 'cedar', 'cobalt', 'flint', 'garnet', 'hazel',
    'indigo', 'jasper', 'kelp', 'linen', 'maple', 'north', 'osprey',
    'pebble', 'quartz', 'ridge', 'slate', 'timber', 'umber', 'violet',
    'willow', 'yarrow', 'zephyr', 'clover', 'harbor', 'meadow', 'orchid',
    'poplar', 'summit',
)

TITLES = (
    'CLOSED LOT CARD',
    'LINELOG EXPORT',
    'SHIFT HANDOVER',
    'SCRAP PACKET',
    'SCALE AND HEAT NOTES',
    'LOT RELEASE CERTIFICATE',
    'DESK TRANSCRIPT',
    'THERMAL SHEET',
    'WINDOW NOTE',
    'RECEIVING SLIP',
)

FORMS = (
    'KAPPA', 'SIGMA', 'DELTA', 'OMEGA', 'GAMMA',
    'THETA', 'LAMBDA', 'ALPHA', 'IOTA', 'ZETA',
)

SHIFTS = (
    'dawn shift',
    'morning shift',
    'mid shift',
    'day shift',
    'swing shift',
    'late shift',
    'night shift',
    'owl shift',
    'first shift',
    'second shift',
)

COVERS = (
    'This production record stores the data from processing: product, type, weight, amount processed, time, and temperature.',
    'File the export as production data. The record lists processing results for product, type, weight, amount processed, time, and temperature.',
    'Handover grid is the production data record of processing, covering product, type, weight, amount processed, time, and temperature.',
    'These slips are the production data. The record shows processing results for product, type, weight, amount processed, time, and temperature.',
    'Logbook page is production data. Treat it as the record of processing for product, type, weight, amount processed, time, and temperature.',
    'The certificate holds production data. This record closes processing and names product, type, weight, amount processed, time, and temperature.',
    'Transcript captures production data. It is the record of processing and states product, type, weight, amount processed, time, and temperature.',
    'The sheet stores production data. Read the record of processing for product, type, weight, amount processed, time, and temperature.',
    'The note files production data. Use it as the record that processing captured product, type, weight, amount processed, time, and temperature.',
    'The slip copies production data. It is the record after processing and carries product, type, weight, amount processed, time, and temperature.',
)

CHECKS = (
    'Checklist: allergen wipe pass. Magnet pass. Seal pass.',
    'Checks: belt track pass. Color pass. Odor pass.',
    'Checks: glass intact. Guard on. Bin empty.',
    'Checks: label clear. Lid shut. Scoop clean.',
    'Checks: sieve clear. Pan cool. Floor swept.',
    'Checks: tape on. Tag on. Cage shut.',
    'Checks: lamp on. Mat flat. Hose coiled.',
    'Checks: vent open. Fan quiet. Door latched.',
    'Checks: glove on. Apron on. Hair net on.',
    'Checks: pallet set. Wrap tight. Stamp on.',
)

FOOTERS = (
    'Allergen wipe completed before charge. Magnet clean. Quality released the lot to packing.',
    'Belt tracked straight. No rework blended. Packing may pull the lot.',
    'Hold board was clear. Steam stayed even. Color even from end to end.',
    'Sanitation signed off prior to the run. Metal check passed.',
    'The tender signed at the line. Previous lot sits on a different page.',
    'Quality walked the floor and released the lot. No foreign material noted.',
    'Call ended with a clear release. Packing acknowledged the lot.',
    'Sheet stored with the shift bundle. Gauge glass was readable.',
    'Pans came off in good order. The line chief initialed the note.',
    'Receiving accepted the lot into the cage. Seals were intact.',
)

NEEDED = (
    'record', 'production', 'data', 'weight', 'amount', 'product', 'type',
    'time', 'temperature', 'processing', 'processed',
)


def die(msg):
    sys.stderr.write(msg + NL)
    raise SystemExit(1)


def good_id(value):
    if not value.startswith('v-'):
        return False
    body = value[2:]
    if not (1 <= len(body) <= 40):
        return False
    for ch in body:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def has_whole(text, phrase):
    if not phrase:
        return False
    start = 0
    while True:
        j = text.find(phrase, start)
        if j < 0:
            return False
        end = j + len(phrase)
        left = j == 0 or not text[j - 1].isalnum()
        right = end == len(text) or not text[end].isalnum()
        if left and right:
            return True
        start = j + 1


def has_token(text, token):
    if not token:
        return False
    start = 0
    while True:
        j = text.find(token, start)
        if j < 0:
            return False
        end = j + len(token)
        left = j == 0 or not text[j - 1].isdigit()
        right = end == len(text) or not text[end].isdigit()
        if left and right:
            return True
        start = j + 1


def draw(seed, n, count):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    if count * 2 > len(digest):
        die('entropy')
    vals = []
    for i in range(count):
        vals.append((digest[2 * i] << 8) | digest[2 * i + 1])
    return vals


def fit_num(whole, tenth):
    whole = int(whole)
    start = int(tenth) % 10
    for step in range(10):
        t = (start + step) % 10
        token = f'{whole}.{t}'
        val = float(token)
        if json.dumps(val) == token:
            return token, val
    die('number format')


def finish_clock(sh, sm, dur):
    sh = int(sh) % 24
    sm = max(0, min(int(sm), 59))
    dur = max(5, int(dur))
    start_m = sh * 60 + sm
    end_m = start_m + dur
    if end_m >= 24 * 60:
        end_m = 23 * 60 + 59
        if end_m - start_m < 5:
            start_m = end_m - 5
    sh2, sm2 = divmod(start_m, 60)
    eh, em = divmod(end_m, 60)
    return f'{sh2:02d}:{sm2:02d}', f'{eh:02d}:{em:02d}'


def clocks(kind, a, b, c):
    if kind == 0:
        sh, sm, dur = 0, 5 + (a % 16), 25 + (b % 35)
    elif kind == 1:
        sh, sm, dur = 20 + (a % 3), (0, 15, 30, 45)[b % 4], 35 + (c % 40)
    elif kind == 2:
        sh, sm, dur = 3 + (a % 4), 0, 160 + (b % 50)
    elif kind == 3:
        sh, sm, dur = 8 + (a % 4), 50 + (b % 8), 18 + (c % 25)
    elif kind == 4:
        sh, sm, dur = 1 + (a % 3), 5, 75 + (b % 20)
    elif kind == 5:
        sh, sm, dur = 14, (b % 50), 6 + (a % 7)
    elif kind == 6:
        sh, sm, dur = 6 + (a % 2), 30, 12 + (b % 8)
    elif kind == 7:
        sh, sm, dur = 9, 10 + (a % 20), 45 + (b % 30)
    elif kind == 8:
        sh, sm, dur = 11, 11, 80 + (a % 15)
    else:
        sh, sm, dur = 15 + (a % 4), (7, 13, 23, 37, 47)[b % 5], 22 + (c % 30)
    return finish_clock(sh, sm, dur)


def weights(kind, a, b, c, d):
    if kind == 0:
        iw = 4 + (a % 7)
    elif kind == 1:
        iw = 1600 + (a % 2200)
    elif kind == 5:
        iw = 90 + (a % 30)
    elif kind == 8:
        iw = 8 + (a % 9)
    else:
        iw = 35 + (a % 700)
    it = 0 if kind in (0, 4) else (b % 10)
    if kind == 7:
        ow = iw + 2 + (c % 15)
        ot = d % 10
    elif kind == 5:
        ow = iw - 1
        ot = it
    else:
        cut = 1 + (c % max(1, iw // 4))
        ow = max(1, iw - cut)
        ot = (d + 3) % 10
    in_s, in_v = fit_num(iw, it)
    out_s, out_v = fit_num(ow, ot)
    if in_s == out_s:
        out_s, out_v = fit_num(ow + 1, (ot + 1) % 10)
    if in_s == out_s:
        die('weights')
    return in_s, in_v, out_s, out_v


def temperature(ptype, kind, a, b):
    if ptype == 'dried' and kind in (2, 8):
        base, span = 42, 11
    elif ptype == 'roasted' and kind in (0, 6):
        base, span = 214, 18
    elif ptype == 'baked' and kind in (4, 7):
        base, span = 198, 18
    elif ptype == 'dried':
        base, span = 62, 30
    elif ptype == 'baked':
        base, span = 156, 36
    else:
        base, span = 150, 36
    tenth = 0 if kind in (0, 4) else (b % 10)
    return fit_num(base + (a % span), tenth)


def unit_count(kind, a):
    if kind == 0:
        return 1
    if kind == 1:
        return 6000 + (a % 7000)
    if kind == 6:
        return 2
    if kind == 8:
        return 4 + (a % 5)
    return 15 + (a % 420)


def mark_for(i):
    m = len(MARKS)
    if i < m:
        return MARKS[i]
    return MARKS[i % m] + ' ' + MARKS[(i // m) % m]


def join_pairs(pairs):
    lines = []
    for label, value in pairs:
        lines.append(label)
        lines.append(str(value))
    return NL.join(lines)


def body_for(kind, p):
    machine = p['machine']
    product = p['product']
    cue = p['cue']
    start = p['start']
    end = p['end']
    temp = p['temp']
    loaded = p['loaded']
    out = p['out']
    units = str(p['units'])
    if kind == 0:
        return join_pairs((
            ('Asset', machine),
            ('Item title', product),
            ('Work class', cue),
            ('Clock on', start),
            ('Clock off', end),
            ('Zone dial celsius', temp),
            ('Loaded kilograms', loaded),
            ('Tipped kilograms', out),
            ('Piece amount', units),
        ))
    if kind == 1:
        notes = (
            'Place one loaded kilograms',
            'Place two tipped kilograms',
            'Place three piece amount',
            'Place four zone dial celsius',
            'Place five clock off',
            'Place six clock on',
            'Place seven work class',
            'Place eight item title',
            'Place nine asset',
        )
        row = ' | '.join((loaded, out, units, temp, end, start, cue, product, machine))
        return NL.join((
            'LINELOG codebook. Read the live row from left to right.',
        ) + notes + (
            'Live row',
            row,
        ))
    if kind == 2:
        head = ' | '.join((
            'work class',
            'asset',
            'dial celsius',
            'item title',
            'piece amount',
            'clock on',
            'tipped kilograms',
            'clock off',
            'loaded kilograms',
        ))
        row = ' | '.join((cue, machine, temp, product, units, start, out, end, loaded))
        return head + NL + row
    if kind == 3:
        return NL.join((
            'SLIP GOLD identity',
            'Asset',
            machine,
            'Item title',
            product,
            'SLIP BLUE heat',
            'Zone dial celsius',
            temp,
            'Work class',
            cue,
            'Clock off',
            end,
            'Clock on',
            start,
            'SLIP RED scale',
            'Tipped kilograms',
            out,
            'Loaded kilograms',
            loaded,
            'Piece amount',
            units,
        ))
    if kind == 4:
        return NL.join((
            'TAPE NORTH scale',
            'Charge kilograms',
            loaded,
            'Discharge kilograms',
            out,
            'Pieces',
            units,
            'TAPE EAST goods',
            'Goods',
            product,
            'Line name',
            machine,
            'Job word',
            cue,
            'TAPE WEST panel',
            'Started',
            start,
            'Dial celsius',
            temp,
            'Stopped',
            end,
        ))
    if kind == 5:
        return NL.join((
            'SECTION HEAT',
            'Dial celsius',
            temp,
            'SECTION GOODS',
            'Goods',
            product,
            'SECTION CLOCK',
            'Stopped',
            end,
            'SECTION SCALE',
            'Charge kilograms',
            loaded,
            'SECTION JOB',
            'Job word',
            cue,
            'SECTION COUNT',
            'Pieces',
            units,
            'SECTION LINE',
            'Line name',
            machine,
            'SECTION START',
            'Started',
            start,
            'SECTION OFF',
            'Discharge kilograms',
            out,
        ))
    if kind == 6:
        return NL.join((
            'Caller is the floor tender.',
            'Stopped heard',
            end,
            'Started heard',
            start,
            'Line name heard',
            machine,
            'Discharge kilograms heard',
            out,
            'Job word heard',
            cue,
            'Pieces heard',
            units,
            'Dial celsius heard',
            temp,
            'Goods heard',
            product,
            'Charge kilograms heard',
            loaded,
        ))
    if kind == 7:
        head = TAB.join((
            'pieces',
            'goods',
            'started',
            'discharge kilograms',
            'line name',
            'dial celsius',
            'job word',
            'charge kilograms',
            'stopped',
        ))
        row = TAB.join((units, product, start, out, machine, temp, cue, loaded, end))
        return head + NL + row
    if kind == 8:
        return NL.join((
            'Clock pair',
            'Started',
            start,
            'Stopped',
            end,
            'Mass pair',
            'Charge kilograms',
            loaded,
            'Discharge kilograms',
            out,
            'Pieces',
            units,
            'Identity',
            'Line name',
            machine,
            'Goods',
            product,
            'Job word',
            cue,
            'Dial celsius',
            temp,
        ))
    if kind == 9:
        head = ' | '.join((
            'pieces',
            'discharge kilograms',
            'charge kilograms',
            'dial celsius',
            'stopped',
            'started',
            'job word',
            'goods',
            'line name',
        ))
        row = ' | '.join((units, out, loaded, temp, end, start, cue, product, machine))
        return 'Ruled row follows the header.' + NL + head + NL + row
    die('layout')


def render(kind, p):
    text = NL.join((
        TITLES[kind],
        p['plant'],
        'Form ' + FORMS[kind],
        SHIFTS[kind],
        COVERS[kind],
        CHECKS[kind],
        body_for(kind, p),
        FOOTERS[kind],
        'Clerk folio ' + p['mark'],
    ))
    return text + NL


def foreign_cue(text, ptype):
    low = text.lower()
    for other, cues in CUES.items():
        if other == ptype:
            continue
        for cue in cues:
            if cue in low:
                return cue
    return None


def stray_digits(text, parts):
    scrub = text
    ordered = sorted({str(part) for part in parts if str(part)}, key=len, reverse=True)
    for part in ordered:
        scrub = scrub.replace(part, ' ')
    for ch in scrub:
        if ch.isdigit():
            return True
    return False


def is_hhmm(value):
    if len(value) != 5 or value[2] != ':':
        return False
    if not (value[:2].isdigit() and value[3:].isdigit()):
        return False
    hh = int(value[:2])
    mm = int(value[3:])
    return 0 <= hh <= 23 and 0 <= mm <= 59


def minutes(hhmm):
    return int(hhmm[:2]) * 60 + int(hhmm[3:])


def check_row(row, cue, extras):
    if set(row) != {'id', 'sample_no', 'input', 'facts'}:
        die('row keys')
    if row['sample_no'] != SAMPLE_NO or type(row['sample_no']) is not int:
        die('sample')
    if not good_id(row['id']):
        die('id')
    if set(row['facts']) != {'run'}:
        die('facts')
    run = row['facts']['run']
    if set(run) != {
        'machine', 'product_name', 'product_type', 'input_weight_kg',
        'output_weight_kg', 'units_processed', 'start_time', 'end_time',
        'setpoint_temp_c',
    }:
        die('run keys')
    if run['product_type'] not in TYPES:
        die('type')
    if cue not in CUES[run['product_type']]:
        die('cue')
    text = row['input']
    if type(text) is not str or text.strip() == '':
        die('input')
    for key in ('machine', 'product_name', 'start_time', 'end_time'):
        if type(run[key]) is not str or run[key].strip() == '' or run[key] != run[key].strip():
            die('string')
        if not has_whole(text, run[key]):
            die('missing string')
    if not has_whole(text, cue):
        die('missing cue')
    if foreign_cue(text, run['product_type']):
        die('foreign cue')
    if not is_hhmm(run['start_time']) or not is_hhmm(run['end_time']):
        die('clock')
    if minutes(run['end_time']) <= minutes(run['start_time']):
        die('order')
    tokens = []
    for key in ('input_weight_kg', 'output_weight_kg', 'setpoint_temp_c'):
        if type(run[key]) is not float:
            die('float')
        token = json.dumps(run[key])
        tokens.append(token)
        if not has_token(text, token):
            die('missing number')
    if tokens[0] == tokens[1]:
        die('same weight')
    if type(run['units_processed']) is not int or run['units_processed'] < 1:
        die('units')
    if json.dumps(run['units_processed']) != str(run['units_processed']):
        die('unit dump')
    if not has_token(text, str(run['units_processed'])):
        die('missing units')
    low = text.lower()
    for word in NEEDED:
        if not has_whole(low, word):
            die('word')
    parts = (
        run['machine'], run['product_name'], cue, run['start_time'], run['end_time'],
        tokens[0], tokens[1], tokens[2], str(run['units_processed']),
    ) + tuple(extras)
    if stray_digits(text, parts):
        die('stray digit')


def fold_input(text):
    out = []
    in_space = False
    for ch in text.lower():
        if ch.isspace():
            if not in_space:
                out.append(' ')
                in_space = True
        else:
            out.append(ch)
            in_space = False
    return ''.join(out).strip()


def fold_wording(text):
    out = []
    in_space = False
    in_digit = False
    for ch in text.lower():
        if ch.isdigit():
            if not in_digit:
                out.append('0')
            in_digit = True
            in_space = False
        elif ch.isspace():
            if not in_space:
                out.append(' ')
            in_space = True
            in_digit = False
        else:
            out.append(ch)
            in_digit = False
            in_space = False
    return ''.join(out).strip()


def check_set(rows):
    seen_in = set()
    seen_id = set()
    seen_word = {}
    types = set()
    for row in rows:
        folded = fold_input(row['input'])
        if folded in seen_in:
            die('duplicate input')
        seen_in.add(folded)
        if row['id'] in seen_id:
            die('duplicate id')
        seen_id.add(row['id'])
        word = fold_wording(row['input'])
        seen_word[word] = seen_word.get(word, 0) + 1
        types.add(row['facts']['run']['product_type'])
    n = len(rows)
    if n >= 2:
        if len(types) < 2:
            die('enum variety')
        most = max(seen_word.values())
        if most * 2 > n:
            die('wording variety')


def build(seed, i):
    kind = i % 10
    ptype = TYPES[i % 3]
    cue = CUES[ptype][(i // 3) % 2]
    u = draw(seed, i, 12)
    machine = MACHINES[(u[0] + i) % len(MACHINES)]
    product = PRODUCTS[(u[1] + i * 3) % len(PRODUCTS)]
    start, end = clocks(kind, u[2], u[3], u[4])
    in_s, in_v, out_s, out_v = weights(kind, u[5], u[6], u[7], u[8])
    temp_s, temp_v = temperature(ptype, kind, u[9], u[10])
    units = unit_count(kind, u[11])
    mark = mark_for(i)
    plant = PLANTS[kind]
    payload = {
        'machine': machine,
        'product': product,
        'cue': cue,
        'start': start,
        'end': end,
        'temp': temp_s,
        'loaded': in_s,
        'out': out_s,
        'units': units,
        'mark': mark,
        'plant': plant,
    }
    text = render(kind, payload)
    facts = {
        'run': {
            'machine': machine,
            'product_name': product,
            'product_type': ptype,
            'input_weight_kg': in_v,
            'output_weight_kg': out_v,
            'units_processed': units,
            'start_time': start,
            'end_time': end,
            'setpoint_temp_c': temp_v,
        }
    }
    row = {
        'id': 'v-1363-' + f'{i:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }
    check_row(row, cue, (plant, mark))
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = parser.parse_args()
    if args.per_task < 0:
        die('per-task')
    rows = []
    for i in range(args.per_task):
        rows.append(build(args.seed, i))
    check_set(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == '__main__':
    main()
