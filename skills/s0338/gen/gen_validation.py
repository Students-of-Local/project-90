import argparse
import hashlib
import json

SAMPLE_NO = 338

FIRST = (
    'North', 'Cedar', 'Amber', 'Copper', 'Harbor', 'Granite', 'Silver',
    'Prairie', 'Linden', 'Maple', 'Brook', 'Summit', 'Orchard', 'Pioneer',
    'Cobalt', 'Marble', 'Birch', 'Quarry', 'Lantern', 'Meadow',
)
SECOND = (
    'Backbone', 'Campus', 'Exchange', 'Fabric', 'Gateway', 'Spine', 'Ring',
    'Corridor', 'Hub', 'Mesh', 'Route', 'Tower', 'Switchyard', 'Uplink',
    'Transit', 'Portal', 'Relay', 'Segment', 'Channel', 'Annex',
)

MONEY_KEYS = (
    'planned_value',
    'earned_value',
    'actual_cost',
    'budget_at_completion',
)

PERMS = (
    (2, 1, 3, 0),
    (3, 0, 1, 2),
    (1, 3, 0, 2),
    (0, 3, 2, 1),
    (3, 2, 0, 1),
    (1, 0, 2, 3),
    (2, 3, 1, 0),
    (0, 2, 3, 1),
    (3, 1, 2, 0),
    (1, 2, 3, 0),
)

FRAMES = (
    'Memorandum. Subject {name}. Load the cost control system with these figures in the order given: {s0}; {s1}; {s2}; {s3} before noon.',
    'Network build {name} sent a status slip. It reads {s0} at the top. The next line reads {s1} underneath. A later line reads {s2} after that. The last line reads {s3} at the bottom.',
    'Desk log for {name}. Entry A cites {s0} in the margin. Entry B cites {s1} in the margin. Entry C cites {s2} in the margin. Entry D cites {s3} in the margin.',
    'While watching the schedule for {name}, the architect wrote down {s0}, then noted {s1}, then noted {s2}, then noted {s3} during the walkthrough.',
    'Finance huddle on {name} produced four confirmed measures. First came {s0} in discussion. Second came {s1} in discussion. Third came {s2} in discussion. Fourth came {s3} in discussion.',
    'Update the workbook tab for {name}. Cell note lists {s0} as entered. Margin note lists {s1} as entered. Footer note lists {s2} as entered. Cover note lists {s3} as entered.',
    'Monitoring of the control account named {name} shows {s0}, and the same sheet shows {s1}. A companion sheet shows {s2}, and the cover shows {s3} for this cycle.',
    'Field report on {name}. The superintendent stated {s0} for the record, the auditor stated {s1} for the record, the planner stated {s2} for the record, and the sponsor stated {s3} for the record.',
    'Put {name} on the watch list. Reason captured today is {s0} per the clerk. Further capture is {s1} per the clerk. Further capture is {s2} per the clerk. Further capture is {s3} per the clerk.',
    'Close of day note regarding {name}. Ledger clerk reported {s0} on the sheet. Schedule clerk reported {s1} on the sheet. Budget clerk reported {s2} on the sheet. Review clerk reported {s3} on the sheet.',
)

STYLES = (0, 3, 1, 4, 2, 3, 0, 1, 4, 2)


def draws(seed, index):
    n = f'{SAMPLE_NO}-{index}'
    blob = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    while len(blob) < 64:
        blob += hashlib.sha256(blob).digest()
    return [int.from_bytes(blob[i:i + 4], 'big') for i in range(0, 64, 4)]


def four_distinct(rnd, lo, hi):
    span = hi - lo + 1
    vals = []
    for k in range(4):
        v = lo + (rnd[k] % span)
        while v in vals:
            v += 1
        vals.append(v)
    return vals


def amounts(rnd, scenario):
    if scenario == 6:
        w, x, y, _z = sorted(four_distinct(rnd, 12, 80))
        bac = 250 + (rnd[4] % 400)
        return y, w, x, bac
    if scenario in (7, 8):
        w, x, y, z = sorted(four_distinct(rnd, 120000, 880000))
    else:
        w, x, y, z = sorted(four_distinct(rnd, 2000, 48000))
    if scenario == 0:
        return y, w, x, z
    if scenario == 1:
        return w, y, x, z
    if scenario == 2:
        return y, y, w, z
    if scenario == 3:
        return y, x, x, z
    if scenario == 4:
        return w, z, x, z
    if scenario == 5:
        return x, w, z, y
    if scenario == 7:
        return w, y, x + 0.5, z
    if scenario == 8:
        return y + 0.5, w, x, z
    ac = y + 7
    if ac == z:
        ac = y + 19
    return x, y, ac, z


def format_amount(n, style):
    if isinstance(n, float):
        twice = round(n * 2)
        if twice % 2 != 1 or abs(n * 2 - twice) > 1e-6:
            raise RuntimeError('unsupported decimal')
        whole = twice // 2
        plain = f'{whole}.5'
        grouped = f'{whole:,}.5'
    else:
        plain = str(n)
        grouped = f'{n:,}'
    if style == 0:
        return plain
    if style == 1:
        return '$' + plain
    if style == 2:
        return grouped
    if style == 3:
        return '$' + grouped
    return plain + ' dollars'


def phrase(key, shown, variant):
    if key == 'planned_value':
        options = (
            f'planned value is {shown}',
            f'the planned value equals {shown}',
            f'PV, meaning planned value, is {shown}',
            f'planned value of {shown}',
        )
    elif key == 'earned_value':
        options = (
            f'earned value is {shown}',
            f'the earned value equals {shown}',
            f'EV, meaning earned value, is {shown}',
            f'earned value of {shown}',
        )
    elif key == 'actual_cost':
        options = (
            f'actual cost is {shown}',
            f'the actual cost equals {shown}',
            f'AC, meaning actual cost, is {shown}',
            f'actual cost of {shown}',
        )
    else:
        options = (
            f'budget at completion is {shown}',
            f'the budget at completion equals {shown}',
            f'BAC, meaning budget at completion, is {shown}',
            f'budget at completion of {shown}',
        )
    return options[variant % 4]


def wording_key(text):
    out = []
    in_digits = False
    in_space = False
    for ch in text.strip():
        if ch.isdigit():
            if not in_digits:
                out.append('0')
            in_digits = True
            in_space = False
        elif ch.isspace():
            in_digits = False
            if not in_space:
                out.append(' ')
            in_space = True
        else:
            in_digits = False
            in_space = False
            out.append(ch)
    return ''.join(out).strip()


def fold_input(text):
    return ' '.join(text.lower().split())


def whole_phrase(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ''
        end = i + len(phrase)
        after = text[end] if end < len(text) else ''
        if not (before.isalnum() or before == '_') and not (after.isalnum() or after == '_'):
            return True
        start = i + 1


def build_row(seed, index):
    rnd = draws(seed, index)
    scenario = index % 10
    pv, ev, ac, bac = amounts(rnd, scenario)
    style = STYLES[index % 10]
    name = f'{FIRST[rnd[5] % len(FIRST)]} {SECOND[rnd[6] % len(SECOND)]}'
    values = {
        'planned_value': pv,
        'earned_value': ev,
        'actual_cost': ac,
        'budget_at_completion': bac,
    }
    order = PERMS[index % 10]
    segments = []
    for offset, key_i in enumerate(order):
        key = MONEY_KEYS[key_i]
        shown = format_amount(values[key], style)
        variant = rnd[8 + offset]
        segments.append(phrase(key, shown, variant))
    text = FRAMES[index % 10].format(
        name=name, s0=segments[0], s1=segments[1], s2=segments[2], s3=segments[3]
    )
    facts = {
        'project_name': name,
        'planned_value': pv,
        'earned_value': ev,
        'actual_cost': ac,
        'budget_at_completion': bac,
    }
    row = {
        'id': f'v-t338-{index:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }
    if not whole_phrase(text, name):
        raise RuntimeError('name missing')
    for key in MONEY_KEYS:
        shown = format_amount(values[key], style)
        if shown not in text:
            raise RuntimeError('amount missing')
    return row


def rows_for(seed, per_task):
    rows = [build_row(seed, i) for i in range(per_task)]
    folded = [fold_input(r['input']) for r in rows]
    if len(set(folded)) != len(rows):
        raise RuntimeError('duplicate input')
    ids = [r['id'] for r in rows]
    if len(set(ids)) != len(rows):
        raise RuntimeError('duplicate id')
    buckets = {}
    for row in rows:
        key = wording_key(row['input'])
        buckets[key] = buckets.get(key, 0) + 1
    if rows and max(buckets.values()) > len(rows) / 2:
        raise RuntimeError('wording collapsed')
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for row in rows_for(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=True, allow_nan=False))


if __name__ == '__main__':
    main()
