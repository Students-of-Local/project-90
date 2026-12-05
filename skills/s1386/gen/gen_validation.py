import argparse
import decimal
import hashlib
import json

NL = chr(10)

CUES = {
    'match': ('matches', 'agrees', 'conforms'),
    'mismatch': ('does not match', 'differs', 'out of tolerance'),
    'missing': ('not programmed', 'absent', 'no command'),
}

MM = (
    '4.5', '6', '8.5', '12.5', '14', '15', '16', '18', '22', '24', '25', '28',
    '32', '35', '36', '45', '48', '55', '56', '63', '64', '72', '75', '85', '96',
    '110', '125', '140', '160', '200', '225', '250', '280', '315',
)
INCH = (
    '0.125', '0.25', '0.375', '0.5', '0.625', '0.75', '0.875', '1.25', '1.5',
    '1.75', '2.25', '2.5', '2.75', '3.25', '3.5', '4.25', '4.5', '5.5', '6.5', '7.5',
)
NEG = (
    '-0.5', '-1.5', '-2.5', '-3.5', '-4.5', '-6.5', '-7.5', '-8.5', '-12.5',
    '-14', '-16', '-18', '-22', '-24', '-28', '-32',
)
LARGE = (
    '110', '125', '140', '160', '175', '190', '200', '225', '240', '250', '280', '315',
)

PREFIXES = ('PN', 'HT', 'BP', 'CX', 'MD', 'JL', 'RK', 'QF', 'VN', 'AS')
KINDS = (
    'tape', 'printout', 'tape', 'printout', 'tape', 'printout', 'both', 'printout', 'tape', 'printout',
)
GENRE = ('table', 'prose', 'slip', 'table', 'mixed', 'prose', 'mixed', 'slip', 'table', 'prose')
SPEC_ORDER = (0, 1, 2, 3, 0, 1, 2, 3, 1, 2)
PROG_ORDER = (1, 2, 3, 0, 2, 3, 0, 1, 3, 1)
SENT = (0, 1, 2, 3, 1, 2, 3, 0, 2, 3)

PLAN = (
    ('mm', (
        ('Bore A diameter', 'match', 'std'),
        ('Slot width', 'mismatch', 'std'),
        ('Groove width', 'missing', 'std'),
    )),
    ('in', (
        ('Flange thickness', 'mismatch', 'std'),
        ('Keyway width', 'match', 'std'),
    )),
    ('mm', (
        ('Boss height', 'missing', 'zero'),
    )),
    ('in', (
        ('Chamfer leg', 'match', 'std'),
        ('Counterbore depth', 'match', 'std'),
        ('Spotface diameter', 'mismatch', 'std'),
        ('Face mill allowance', 'missing', 'std'),
    )),
    ('mm', (
        ('Step height', 'mismatch', 'neg'),
        ('Pocket floor depth', 'mismatch', 'neg'),
    )),
    ('in', (
        ('Thread relief length', 'match', 'std'),
        ('Dowel spacing', 'missing', 'std'),
        ('Window length', 'mismatch', 'std'),
    )),
    ('mm', (
        ('Pad height', 'missing', 'std'),
        ('Rail width', 'match', 'std'),
    )),
    ('in', (
        ('Rib thickness', 'mismatch', 'sign'),
    )),
    ('mm', (
        ('Pad height', 'match', 'neg'),
        ('Neck diameter', 'mismatch', 'std'),
        ('Hole circle diameter', 'match', 'large'),
    )),
    ('in', (
        ('Slot width', 'missing', 'std'),
        ('Flange thickness', 'mismatch', 'std'),
    )),
)

TITLES = (
    'TAPE CRIB PROOF',
    'CONTROLLER DUMP AUDIT',
    'UNPUNCHED REEL SLIP',
    'FIRST ARTICLE BUYOFF',
    'DATUM SIDE TAPE READ',
    'SPEC BOOK NOTE',
    'REEL AND DUMP CROSS READ',
    'AXIS DIRECTION AUDIT',
    'LONG PLATE TAPE PROOF',
    'FLOOR RELEASE MEMO',
)
CONTEXTS = (
    'The reader sits in the crib beside the surface plate. Soft jaws hold the blank. This proof goes back to planning before any chip is cut.',
    'Memory was dumped after the post. The listing is the one the mill will run. Flood coolant and a collet chuck are noted on the setup card, which is separate from the dimension check.',
    'Hold the reel in the crib. Planning will repunch after this slip is signed.',
    'This buyoff covers the finish pass on a vise setup. The roughing pass was proved earlier.',
    'The top face is the datum. Travel below that face carries a minus sign. The facing tool is a shell mill.',
    'Please file this note with the job jacket. The spec book was the revision on the table during the read.',
    'The reel and the dump were read minutes apart. Both stay in the jacket until planning signs.',
    'The axis direction on the dump was the item planning asked us to read twice.',
    'The part is a long plate. Travel covers the full vise opening. Parallels sit under the plate.',
    'Do not release the job to the floor until planning initials the jacket.',
)
READ_LINES = (
    'The reel was read against the drawing.',
    'The dump was read against the drawing.',
    'The reel was read against the one drawing line.',
    'The dump was read against the buyoff drawing.',
    'The reel was read against the datum drawing.',
    'The dump was read against the spec book and the drawing.',
    'The reel and the dump were read against the drawing.',
    'The dump was read against the axis callout.',
    'The reel was read against the plate drawing.',
    'The dump was read against the release drawing.',
)
SPEC_LABELS = (
    'Blueprint register copied from the drawing',
    'Callouts taken from the drawing',
    'Single drawing line',
    'Buyoff drawing register',
    'Datum callouts from the drawing',
    'Lines copied from the spec book',
    'Drawing callouts for the cross read',
    'Axis callout from the drawing',
    'Plate callouts from the drawing',
    'Release drawing lines',
)
SPEC_SOURCE = (
    'Controlling sizes in this packet are the original part specifications printed on the blueprints.',
    'Sizes in this packet are taken from the original part specifications on the blueprints.',
    'The single controlling size is the original part specifications value printed on the blueprints.',
    'Buyoff sizes are the original part specifications printed on the blueprints.',
    'Datum sizes are the original part specifications printed on the blueprints.',
    'Spec book sizes are the original part specifications printed on the blueprints.',
    'Cross-read sizes are the original part specifications printed on the blueprints.',
    'The axis size is the original part specifications value printed on the blueprints.',
    'Plate sizes are the original part specifications printed on the blueprints.',
    'Release sizes are the original part specifications printed on the blueprints.',
)
PROG_LABELS = (
    'Decoded reel lines',
    'Dump coordinate lines',
    'Reel line on the slip',
    'Buyoff listing lines',
    'Datum reel lines',
    'Dump lines from the post',
    'Reel lines and dump lines',
    'Dump axis lines',
    'Long travel reel lines',
    'Release dump lines',
)
REVIEW_LABELS = (
    'Tape proof marks',
    'Dump proof marks',
    'Slip marks',
    'Buyoff marks',
    'Datum read marks',
    'Spec book marks',
    'Cross read marks',
    'Axis read marks',
    'Plate proof marks',
    'Release marks',
)
CLOSES = (
    'Return the reel to the crib when the proof is signed.',
    'Leave the dump with the setup card.',
    'Keep this slip on the reel.',
    'File the buyoff with the router.',
    'Keep the datum note on the drawing.',
    'File this note with the spec book.',
    'Keep the reel read and the dump read together.',
    'Keep the axis note on the dump.',
    'Keep the travel note with the plate router.',
    'Hold the floor copy until the jacket is initialed.',
)
NOTES = (
    'Vise jaws were indicated before the read.',
    'The setup card stays in the jacket with this proof.',
    'Flood coolant will run once the job is released.',
    'Soft jaws face the finished end on this job.',
    'The operator holds the media until this proof is signed.',
    'Tooling is a collet held end mill for the contour.',
    'The blank sits on parallels in the vise.',
    'Bench deburr is outside this proof.',
    'The control is a Fanuc mill control.',
    'This proof covers the finish pass only.',
)
SPEC_HEADERS = (
    'line | callout | blueprint figure | unit',
    'line | blueprint figure | unit | callout',
    'line | unit | blueprint figure | callout',
    'line | callout | unit | blueprint figure',
)
PROG_HEADERS = (
    'line | callout | listed figure | unit | reader mark',
    'line | listed figure | unit | callout | reader mark',
    'line | unit | listed figure | callout | reader mark',
    'line | callout | unit | listed figure | reader mark',
)


def jacket_word(i):
    letters = 'abcdefghijklmnopqrstuvwxyz'
    return 'lot' + letters[i % 26] + letters[(i // 26) % 26]


def next_int(seed, counter):
    n = counter[0]
    counter[0] = n + 1
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest, 'big')


def to_num(text):
    number = decimal.Decimal(text)
    if number == number.to_integral_value():
        whole = int(number)
        if json.dumps(whole) != text:
            raise SystemExit('bad number ' + text)
        return whole
    floated = float(number)
    if json.dumps(floated) != text:
        raise SystemExit('bad number ' + text)
    return floated


def clashes(left, right):
    return left == right or left in right or right in left


def fallback_values(pool, banned):
    negative = False
    for item in pool:
        if item.startswith('-'):
            negative = True
            break
    prefix = '-' if negative else ''
    found = []
    k = 1
    while k < 250 and len(found) < 12:
        candidate = prefix + str(k) + '.5'
        k += 1
        if any(clashes(candidate, prior) for prior in banned):
            continue
        found.append(candidate)
    return found


def take(seed, counter, pool, banned):
    available = [item for item in pool if not any(clashes(item, prior) for prior in banned)]
    if not available:
        available = fallback_values(pool, banned)
    if not available:
        raise SystemExit('exhausted pool')
    chosen = available[next_int(seed, counter) % len(available)]
    banned.append(chosen)
    return to_num(chosen)


def pick_pair(seed, counter, status, mode, pool, banned):
    if mode == 'zero':
        banned.append('0')
        spec = take(seed, counter, pool, banned)
        return spec, 0
    if mode == 'large':
        value = take(seed, counter, LARGE, banned)
        return value, value
    if mode == 'neg':
        if status == 'match':
            value = take(seed, counter, NEG, banned)
            return value, value
        spec = take(seed, counter, NEG, banned)
        program = take(seed, counter, NEG, banned)
        return spec, program
    if mode == 'sign':
        spec = take(seed, counter, pool, banned)
        program = take(seed, counter, NEG, banned)
        return spec, program
    if status == 'match':
        value = take(seed, counter, pool, banned)
        return value, value
    spec = take(seed, counter, pool, banned)
    program = take(seed, counter, pool, banned)
    return spec, program


def build_row(seed, i):
    counter = [i * 10000]
    idx = i % 10
    note = NOTES[next_int(seed, counter) % len(NOTES)]
    digits = []
    for _ in range(4):
        digits.append(str(1 + next_int(seed, counter) % 9))
    serial = ''.join(digits)
    part = PREFIXES[idx] + '-' + serial
    unit, steps = PLAN[idx]
    pool = MM if unit == 'mm' else INCH
    banned = [part, serial]
    feats = []
    for name, status, mode in steps:
        cue = CUES[status][next_int(seed, counter) % 3]
        spec, program = pick_pair(seed, counter, status, mode, pool, banned)
        feats.append({
            'feature_name': name,
            'spec_value': spec,
            'program_value': program,
            'unit': unit,
            'status': status,
            'cue': cue,
        })
    return part, feats, note


def tok(value):
    return json.dumps(value)


def review(name, cue):
    if cue == 'matches':
        return f'Review note: {name} matches the blueprint figure.'
    if cue == 'agrees':
        return f'Review note: {name} agrees with the blueprint figure.'
    if cue == 'conforms':
        return f'Review note: {name} conforms to the blueprint figure.'
    if cue == 'does not match':
        return f'Review note: {name} does not match the blueprint figure.'
    if cue == 'differs':
        return f'Review note: {name} differs from the blueprint figure.'
    if cue == 'out of tolerance':
        return f'Review note: {name} is out of tolerance.'
    if cue == 'not programmed':
        return f'Review note: {name} is not programmed.'
    if cue == 'absent':
        return f'Review note: {name} is absent from the listing.'
    if cue == 'no command':
        return f'Review note: {name} has no command.'
    raise SystemExit('bad cue')


def value_columns(feat, order_id, kind):
    name = feat['feature_name']
    if kind == 'spec':
        fig = tok(feat['spec_value'])
    else:
        fig = tok(feat['program_value'])
    unit = feat['unit']
    if order_id == 0:
        return [name, fig, unit]
    if order_id == 1:
        return [fig, unit, name]
    if order_id == 2:
        return [unit, fig, name]
    return [name, unit, fig]


def join_cells(cells):
    return ' | '.join(cells)


def spec_record(feat, order_id):
    return join_cells(['Entry'] + value_columns(feat, order_id, 'spec'))


def prog_record(feat, order_id, source):
    if source == 'both':
        media = 'encoded tape listing and the computer printout listing'
    else:
        media = source
    if feat['status'] == 'missing':
        tail = 'left off the ' + media
    else:
        tail = 'entered on the ' + media
    cols = value_columns(feat, order_id, 'prog')
    return join_cells(['Entry'] + cols + [tail])


def spec_sentence(feat):
    name = feat['feature_name']
    shown = tok(feat['spec_value']) + ' ' + feat['unit']
    return f'On the drawing, {name} is called out at {shown}.'


def spec_sentence_alt(feat):
    name = feat['feature_name']
    shown = tok(feat['spec_value']) + ' ' + feat['unit']
    return f'Stated {shown} is the drawing callout for {name}.'


def prog_parts(feat, source, alt):
    name = feat['feature_name']
    shown = tok(feat['program_value']) + ' ' + feat['unit']
    missing = feat['status'] == 'missing'
    if source == 'both':
        if missing and alt:
            return f'Margin worksheet {shown} remains for {name} after the encoded tape listing and the computer printout listing left {name} off the listing.'
        if missing:
            return f'The encoded tape listing and the computer printout listing left {name} off the listing, and the margin worksheet shows {shown}.'
        if alt:
            return f'Listed {shown} is what the encoded tape listing and the computer printout listing give for {name}.'
        return f'The encoded tape listing and the computer printout listing give {name} as {shown}.'
    if missing and alt:
        return f'Margin worksheet {shown} remains for {name} after the {source} left {name} off the listing.'
    if missing:
        return f'The {source} left {name} off the listing, and the margin worksheet shows {shown}.'
    if alt:
        return f'Listed {shown} is what the {source} gives for {name}.'
    return f'The {source} gives {name} as {shown}.'


def prose_block(feat, source, sent_order):
    alt = sent_order % 2 == 1
    if alt:
        spec = spec_sentence_alt(feat)
    else:
        spec = spec_sentence(feat)
    prog = prog_parts(feat, source, alt)
    note = review(feat['feature_name'], feat['cue'])
    seq = sent_order % 4
    if seq == 0:
        parts = (spec, prog, note)
    elif seq == 1:
        parts = (prog, spec, note)
    elif seq == 2:
        parts = (note, spec, prog)
    else:
        parts = (spec, note, prog)
    return ' '.join(parts)


def purpose_for(kind):
    tape = 'Compare encoded tapes with original part specifications and blueprints to verify accuracy of instructions.'
    dump = 'Compare computer printouts with original part specifications and blueprints to verify accuracy of instructions.'
    if kind == 'tape':
        return tape
    if kind == 'printout':
        return dump
    return tape + ' ' + dump


def place_purpose(chunks, purpose, idx):
    slot = idx % 3
    if slot == 0:
        body = [purpose]
        body.extend(chunks)
        return body
    if slot == 1:
        mid = len(chunks) // 2
        body = []
        body.extend(chunks[:mid])
        body.append(purpose)
        body.extend(chunks[mid:])
        return body
    body = []
    body.extend(chunks)
    body.append(purpose)
    return body


def render(i, part, feats, note):
    idx = i % 10
    kind = KINDS[idx]
    if kind == 'tape':
        source = 'encoded tape listing'
    elif kind == 'printout':
        source = 'computer printout listing'
    else:
        source = 'both'
    chunks = [
        TITLES[idx],
        f'Jacket {jacket_word(i)}. Title block part {part}. {note}',
        CONTEXTS[idx],
        READ_LINES[idx],
        SPEC_SOURCE[idx],
        SPEC_LABELS[idx],
    ]
    genre = GENRE[idx]
    if genre == 'table':
        chunks.append(SPEC_HEADERS[SPEC_ORDER[idx]])
        for feat in feats:
            chunks.append(spec_record(feat, SPEC_ORDER[idx]))
        chunks.append(PROG_LABELS[idx])
        chunks.append(PROG_HEADERS[PROG_ORDER[idx]])
        for feat in feats:
            chunks.append(prog_record(feat, PROG_ORDER[idx], source))
        chunks.append(REVIEW_LABELS[idx])
        for feat in feats:
            chunks.append(review(feat['feature_name'], feat['cue']))
    elif genre == 'mixed':
        chunks.append(SPEC_HEADERS[SPEC_ORDER[idx]])
        for feat in feats:
            chunks.append(spec_record(feat, SPEC_ORDER[idx]))
        chunks.append(PROG_LABELS[idx])
        number = 0
        for feat in feats:
            chunks.append(prog_parts(feat, source, number % 2 == 1))
            number += 1
        chunks.append(REVIEW_LABELS[idx])
        for feat in feats:
            chunks.append(review(feat['feature_name'], feat['cue']))
    else:
        number = 0
        for feat in feats:
            chunks.append(prose_block(feat, source, SENT[idx] + number))
            number += 1
    body = place_purpose(chunks, purpose_for(kind), idx)
    body.append(CLOSES[idx])
    return NL.join(body)


def public_feature(feat):
    return {
        'feature_name': feat['feature_name'],
        'spec_value': feat['spec_value'],
        'program_value': feat['program_value'],
        'unit': feat['unit'],
        'status': feat['status'],
    }


def generate(seed, per_task):
    rows = []
    index = 0
    while index < per_task:
        part, feats, note = build_row(seed, index)
        text = render(index, part, feats, note)
        features = []
        for feat in feats:
            features.append(public_feature(feat))
        rows.append({
            'id': f'v-t1386-{index:02d}',
            'sample_no': 1386,
            'input': text,
            'facts': {
                'part_number': part,
                'features': features,
            },
        })
        index += 1
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for row in generate(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
