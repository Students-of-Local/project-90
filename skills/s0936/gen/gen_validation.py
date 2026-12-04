import argparse
import hashlib
import json
import sys

SAMPLE_NO = 936

FIRST_NAMES = [
    'Mara', 'Ellis', 'Jonah', 'Priya', 'Cole', 'Nadine', 'Wesley', 'Ruth',
    'Omar', 'Lila', 'Grant', 'Helen', 'Silas', 'Nora', 'Caleb', 'June',
    'Hugo', 'Petra', 'Miles', 'Adele',
]
LAST_NAMES = [
    'Keene', 'Okonkwo', 'Varga', 'Holtz', 'Nguyen', 'Calder', 'Brooks', 'Ibarra',
    'Feldman', 'Cho', 'Duarte', 'Lang', 'Petrova', 'Shah', 'Brennan', 'Okada',
    'Meyer', 'Costa', 'Walsh', 'Abebe',
]
ITEMS = [
    'Volleyballs', 'Kickballs', 'Soccer balls', 'Basketballs', 'Dodgeballs',
    'Playground cones', 'Coach whistles', 'Life jackets', 'Pool noodles',
    'Swim goggles', 'Yoga mats', 'Jump ropes', 'Hula hoops', 'Flying discs',
    'Badminton rackets', 'Stopwatches', 'Rescue tubes', 'Kickboards',
    'Lane lines', 'Mesh pinnies', 'Softball bats', 'Batting helmets',
    'Base sets', 'Score flip cards', 'Water jugs', 'Craft boxes',
    'Relay batons', 'Parachutes', 'Beanbags', 'Scoop balls',
]
MARKS = [
    'amber', 'birch', 'cedar', 'dune', 'elm',
    'flint', 'grove', 'harbor', 'iris', 'juniper',
    'kelp', 'lark', 'moss', 'north', 'oak',
    'pine', 'quill', 'ridge', 'sage', 'tide',
]
# style, shifts, threshold, mode, items, stock pattern, half-hour shifts
PLANS = [
    (0, 5, 40, 'under', 4, 'mixed', False),
    (1, 5, 40, 'exact', 3, 'all_above', False),
    (2, 6, 40, 'over', 4, 'one_zero', False),
    (3, 3, 30, 'under', 5, 'one_equal', False),
    (4, 2, 18, 'exact', 2, 'all_below', False),
    (5, 4, 32, 'over', 3, 'mixed', False),
    (6, 1, 24, 'under', 1, 'one_below', False),
    (7, 3, 28, 'exact', 4, 'all_above', False),
    (8, 7, 20, 'over', 5, 'one_zero', False),
    (9, 4, 36, 'over', 3, 'mixed', True),
]
LABEL_SETS = [
    [
        'Monday open gym', 'Tuesday league desk', 'Wednesday craft table',
        'Thursday field setup', 'Friday front counter', 'Saturday family block',
        'Sunday cleanup round',
    ],
    [
        'Monday welcome desk', 'Tuesday membership desk', 'Wednesday pass window',
        'Thursday phone coverage', 'Friday payroll desk', 'Saturday lobby watch',
        'Sunday quiet hall',
    ],
    [
        'Monday lap swim', 'Tuesday lessons', 'Wednesday open swim',
        'Thursday fitness class', 'Friday evening swim', 'Saturday family swim',
        'Sunday lap session',
    ],
    [
        'Monday evening crew', 'Tuesday evening crew', 'Wednesday evening crew',
        'Thursday evening crew', 'Friday evening crew', 'Saturday evening crew',
        'Sunday evening crew',
    ],
    [
        'Monday party setup', 'Tuesday party host', 'Wednesday party host',
        'Thursday party teardown', 'Friday party host', 'Saturday party host',
        'Sunday party reset',
    ],
    [
        'Monday league gate', 'Tuesday league gate', 'Wednesday league table',
        'Thursday league gate', 'Friday league gate', 'Saturday tournament gate',
        'Sunday tournament gate',
    ],
    [
        'Morning program block', 'Midday program block', 'Afternoon program block',
        'Evening program block', 'Weekend program block', 'Early program block',
        'Late program block',
    ],
    [
        'Morning issue window', 'Late morning window', 'Afternoon issue window',
        'Evening issue window', 'Weekend issue window', 'Game day window',
        'Practice day window',
    ],
    [
        'Monday cabin watch', 'Tuesday cabin watch', 'Wednesday cabin watch',
        'Thursday cabin watch', 'Friday cabin watch', 'Saturday cabin watch',
        'Sunday cabin watch',
    ],
    [
        'Monday homework hall', 'Tuesday homework hall', 'Wednesday homework hall',
        'Thursday homework hall', 'Friday homework hall', 'Saturday study hall',
        'Sunday study hall',
    ],
]
SHIFT_FMTS = [
    '{label} | {h}',
    '{label} recorded as {h} hours',
    '{label} - {h} hours on the deck',
    'Correct {label} to {h} hours',
    '{label} comes to {h} hours of attendance',
    '{label} | {h}',
    '{label} - {h} hours called in',
    '{label} - {h} hours at the window',
    '{label} - {h} hours on cabin duty',
    '{label} - {h} hours in the hall',
]
ITEM_FMTS = [
    '{item} | {count} | {minimum}',
    '{item}: shelf count {count}; par minimum {minimum}',
    '{item}. Counted {count}. Stock minimum {minimum}.',
    '{item} now reads {count} on hand, minimum {minimum}',
    '{item} counted {count}, reorder minimum {minimum}',
    '{item} | {count} | {minimum}',
    '{item} physical count {count}, reorder point {minimum}',
    '{item} issued with {count} counted and minimum {minimum}',
    '{item} updated count {count}, minimum still {minimum}',
    '{item} evening count {count}, hold at least {minimum}',
]
TEMPLATES = [
    '''Lakeside Community Center
Parks and Recreation
Weekly open-gym packet

The recreation desk assembled this packet so the clerk can complete the time and attendance form and complete the inventory list for the youth open gym. After the lines are posted, maintain the time and attendance form and maintain the inventory list in the weekly binder.

Employee: {worker}
Overtime starts once weekly hours go above {th}.

Time and attendance form
Duty | Hours
{shifts}

Inventory list
Item | On hand | Reorder minimum
{items}

Binder tab {mark}.
Leave the packet with the site lead for review.
''',
    '''River Oaks Recreation Center
Payroll folder packet

Complete the time and attendance form for the front desk rotation and file it so payroll can maintain the time and attendance form. Complete the inventory list for the front closet and maintain the inventory list on this same packet.

Staff name: {worker}

Closet inventory list
{items}

The weekly overtime line on this appointment is {th} hours.
Time and attendance form
{shifts}

Payroll sleeve {mark}.
The site lead signs the folder before Friday payroll.
''',
    '''Cedar Park Pool
Deck rotation packet

Use this deck packet to complete the time and attendance form and maintain the time and attendance form for the rotation. Complete the inventory list and maintain the inventory list for the deck gear. Packets like this are how the pool keeps time and attendance forms and inventory lists.

The person on the form is {worker}.

Time and attendance form
{shifts}

Deck gear inventory list
{items}

Hours over {th} in the week are overtime on this rotation.
Guard-office mark {mark}.
Post the finished sheets on the guard board.
''',
    '''North Fieldhouse
Correction packet for the evening crew

The copy already on file is out of date. Maintain the time and attendance form by replacing the shift lines, and maintain the inventory list by replacing the stock rows. From what is printed here, complete the time and attendance form and complete the inventory list.

Inventory list
{items}

Name on the badge: {worker}

Time and attendance form
{shifts}

Straight time on this crew stops at {th} hours for the week.
Correction mark {mark}.
Pull the older copy when this one is posted.
''',
    '''Maple Street Gym
Party-coverage packet

This copy supersedes the one filed yesterday. Use it to maintain the time and attendance form and maintain the inventory list. Complete the time and attendance form and complete the inventory list before the party starts.

Weekly overtime threshold for party staff: {th} hours.
Attendance name: {worker}

Time and attendance form
{shifts}

Inventory list
{items}

Supersede mark {mark}.
The gym supervisor keeps the superseded copy in the back file.
''',
    '''Westwood Sports Barn
League-night register

The register is where the barn will maintain the time and attendance form for recreation staff and maintain the inventory list for the league closet. Complete the time and attendance form from the register rows and complete the inventory list from the closet rows. It sits with the other time and attendance forms and inventory lists from league nights.

Person named on the register: {worker}

Time and attendance form
Duty | Hours worked
{shifts}

Inventory list
Item | Units on hand | Minimum level
{items}

Any week past {th} hours goes to overtime in this register.
Register mark {mark}.
The league convener reviews the register on Monday.
''',
    '''Hillcrest Youth Center
Call-in packet for one program block

Complete the inventory list from the stock row before the program starts, and complete the time and attendance form from the call-in line. Afterward, maintain the inventory list and maintain the time and attendance form in the call-in drawer.

Inventory list
{items}

Overtime on a call-in week begins above {th} hours.
Time and attendance form
{shifts}

Call-in name: {worker}
Drawer mark {mark}.
This single block is the whole attendance record in the packet.
''',
    '''Summit Playfield Office
Sports-issue packet

The issue window uses this sheet to complete the inventory list for the sports closet and to complete the time and attendance form for the attendant. Maintain the inventory list at the window and maintain the time and attendance form in the office file.

Time and attendance form
{shifts}

Inventory list
{items}

The attendant weekly overtime cutoff is {th} hours.
Attendant: {worker}
Window mark {mark}.
Return the packet to the office when the issue window closes.
''',
    '''Pine Grove Camp
Cabin week packet

Maintain the inventory list with the new cabin counts, and maintain the time and attendance form for the cabin week. From this packet the camp office will complete the inventory list and complete the time and attendance form.

Camp overtime cutoff: {th} hours in the week.
Inventory list
{items}

Cabin staff: {worker}

Time and attendance form
{shifts}

Camp-office mark {mark}.
The camp director reads the packet at the Sunday meeting.
''',
    '''Oak After-School Room
Evening homework-hall packet

{worker} is the attendant named on this packet. Maintain the inventory list after the evening count, and maintain the time and attendance form for the homework hall. Complete the inventory list and complete the time and attendance form before the room closes.

Inventory list
{items}

Homework-hall overtime starts when the week passes {th} hours.
Time and attendance form
{shifts}

Evening mark {mark}.
Leave the packet on the director desk.
''',
]


class Draw:
    def __init__(self, seed, tag):
        self.seed = seed
        self.tag = tag
        self.n = 0

    def uint(self, mod):
        digest = hashlib.sha256(f'{self.seed}-{self.tag}-{self.n}'.encode()).digest()
        self.n += 1
        if mod <= 1:
            return 0
        return int.from_bytes(digest[:4], 'big') % mod


def fmt_num(n):
    if isinstance(n, bool) or not isinstance(n, (int, float)):
        raise RuntimeError('bad number')
    if isinstance(n, int):
        return str(n)
    value = float(n)
    if value.is_integer():
        return str(int(value))
    return f'{value:.2f}'.rstrip('0').rstrip('.')


def canon_num(token):
    neg = token.startswith('-')
    body = token[1:] if neg else token
    if '.' in body:
        whole, frac = body.split('.', 1)
        frac = frac.rstrip('0')
        if frac == '':
            body = whole if whole else '0'
        else:
            body = (whole if whole else '0') + '.' + frac
    else:
        body = str(int(body))
    return ('-' if neg else '') + body


def extract_numbers(text):
    found = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        prev = text[i - 1] if i else ''
        if ch.isdigit() or (ch == '-' and i + 1 < n and text[i + 1].isdigit() and not prev.isdigit()):
            start = i
            if ch == '-':
                i += 1
            if i >= n or not text[i].isdigit():
                i = start + 1
                continue
            while i < n and text[i].isdigit():
                i += 1
            if i < n and text[i] == '.' and i + 1 < n and text[i + 1].isdigit():
                i += 1
                while i < n and text[i].isdigit():
                    i += 1
            found.append(canon_num(text[start:i].replace(',', '')))
        else:
            i += 1
    return found


def phrase_found(text, phrase):
    if phrase is None or phrase.strip() == '':
        return False
    n = len(phrase)
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ' '
        end = i + n
        after = text[end] if end < len(text) else ' '
        if not (before.isalnum() or before == '_') and not (after.isalnum() or after == '_'):
            return True
        start = i + 1


def pick_distinct(draw, pool, k):
    if k > len(pool):
        raise RuntimeError('pool too small')
    idxs = list(range(len(pool)))
    chosen = []
    n = len(idxs)
    for _ in range(k):
        j = draw.uint(n)
        chosen.append(pool[idxs[j]])
        idxs[j] = idxs[n - 1]
        n -= 1
    return chosen


def shuffled(draw, seq):
    arr = list(seq)
    i = len(arr)
    while i > 1:
        i -= 1
        j = draw.uint(i + 1)
        arr[i], arr[j] = arr[j], arr[i]
    return arr


def split_int(draw, total, k, lo=2, hi=12):
    if total < k:
        raise RuntimeError('cannot split hours')
    if total < lo * k:
        lo = 1
    if total > hi * k:
        hi = (total + k - 1) // k
    parts = [lo] * k
    left = total - lo * k
    guard = 0
    while left > 0:
        guard += 1
        if guard > 100000:
            raise RuntimeError('split stalled')
        i = draw.uint(k)
        if parts[i] >= hi:
            if min(parts) >= hi:
                hi += 1
            continue
        parts[i] += 1
        left -= 1
    if sum(parts) != total:
        raise RuntimeError('split sum')
    return parts


def choose_total(draw, k, threshold, mode):
    hi_part = 12
    if mode == 'exact':
        total = threshold
    elif mode == 'under':
        if k == 1:
            total = 4 + draw.uint(7)
            if total >= threshold:
                total = threshold - 1
        else:
            high = threshold - 1
            prefer = min(high, max(k, 2 * k))
            if high < k:
                raise RuntimeError('under range')
            total = prefer + draw.uint(high - prefer + 1)
    elif mode == 'over':
        total = threshold + 1 + draw.uint(6)
        max_total = hi_part * k
        if total > max_total:
            total = max_total
        if total <= threshold:
            total = threshold + 1
    else:
        raise RuntimeError('mode')
    if total < k or (mode == 'exact' and total > hi_part * k):
        raise RuntimeError('infeasible total')
    return total


def apply_half(parts):
    if len(parts) < 2:
        raise RuntimeError('half needs two shifts')
    i = max(range(len(parts)), key=lambda t: (parts[t], -t))
    j = min(range(len(parts)), key=lambda t: (parts[t], t))
    if i == j:
        j = len(parts) - 1
    if i == j or parts[i] < 1:
        raise RuntimeError('half adjustment failed')
    out = []
    for t, p in enumerate(parts):
        if t == i:
            v = p - 0.5
        elif t == j:
            v = p + 0.5
        else:
            v = p
        if float(v).is_integer():
            out.append(int(v))
        else:
            out.append(float(v))
    return out


def take_free(draw, lo, hi, used):
    if lo > hi:
        hi = lo
    span = hi - lo + 1
    for _ in range(max(8, span * 2)):
        v = lo + draw.uint(span)
        if v not in used:
            used.add(v)
            return v
    v = lo
    while v in used:
        v += 1
    used.add(v)
    return v


def choose_pair(draw, used, kind):
    if kind == 'zero':
        if 0 not in used:
            used.add(0)
            minimum = take_free(draw, 4, 14, used)
            return 0, minimum
        kind = 'below'
    if kind == 'equal':
        value = take_free(draw, 4, 14, used)
        return value, value
    if kind == 'above':
        minimum = take_free(draw, 3, 10, used)
        count = take_free(draw, minimum + 1, minimum + 18, used)
        return count, minimum
    if kind == 'below':
        count = take_free(draw, 1, 7, used)
        minimum = take_free(draw, count + 1, count + 12, used)
        return count, minimum
    raise RuntimeError('kind')


def kinds_for(draw, pattern, n):
    if pattern == 'mixed':
        kinds = ['below', 'above']
        options = ['below', 'above', 'equal']
        while len(kinds) < n:
            kinds.append(options[draw.uint(len(options))])
        return shuffled(draw, kinds)[:n]
    if pattern == 'all_above':
        return ['above'] * n
    if pattern == 'all_below':
        return ['below'] * n
    if pattern == 'one_zero':
        return shuffled(draw, ['zero'] + ['above'] * (n - 1))
    if pattern == 'one_equal':
        kinds = ['equal'] + ['above'] * (n - 1)
        if n >= 3:
            kinds[1] = 'below'
        return shuffled(draw, kinds)
    if pattern == 'one_below':
        return shuffled(draw, ['below'] + ['above'] * (n - 1))
    raise RuntimeError('pattern')


def reserve_hours(used, hours):
    for h in hours:
        if isinstance(h, float) and not float(h).is_integer():
            whole = int(h)
            used.add(whole)
            used.add(whole + 1)
        else:
            used.add(int(h))


def mark_for(index):
    if index < len(MARKS):
        return MARKS[index]
    return MARKS[index % len(MARKS)] + ' ' + MARKS[(index // len(MARKS)) % len(MARKS)]


def fact_numbers(facts):
    nums = [canon_num(fmt_num(s['hours'])) for s in facts['shifts']]
    nums.append(canon_num(fmt_num(facts['overtime_threshold'])))
    for item in facts['inventory']:
        nums.append(canon_num(fmt_num(item['count'])))
        nums.append(canon_num(fmt_num(item['minimum'])))
    return sorted(nums)


def normalize_wording(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            while i < n and text[i].isdigit():
                i += 1
            out.append('0')
        elif text[i].isspace():
            while i < n and text[i].isspace():
                i += 1
            out.append(' ')
        else:
            out.append(text[i].lower())
            i += 1
    return ''.join(out).strip()


def fold_input(text):
    return ' '.join(text.lower().split())


def valid_id(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def check_row(row, mode, pattern):
    if set(row) != {'id', 'sample_no', 'input', 'facts'}:
        raise RuntimeError('row keys')
    if 'expected' in row:
        raise RuntimeError('expected')
    if row['sample_no'] != SAMPLE_NO or isinstance(row['sample_no'], bool):
        raise RuntimeError('sample')
    if not valid_id(row['id']):
        raise RuntimeError('id')
    facts = row['facts']
    if set(facts) != {'worker', 'shifts', 'overtime_threshold', 'inventory'}:
        raise RuntimeError('fact keys')
    worker = facts['worker']
    if not isinstance(worker, str) or worker.strip() == '' or worker != worker.strip():
        raise RuntimeError('worker')
    if not phrase_found(row['input'], worker):
        raise RuntimeError('worker missing')
    if not isinstance(facts['shifts'], list) or not facts['shifts']:
        raise RuntimeError('shifts')
    for shift in facts['shifts']:
        if set(shift) != {'hours'}:
            raise RuntimeError('shift keys')
        if isinstance(shift['hours'], bool) or not isinstance(shift['hours'], (int, float)):
            raise RuntimeError('hours type')
    threshold = facts['overtime_threshold']
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
        raise RuntimeError('threshold type')
    if not isinstance(facts['inventory'], list) or not facts['inventory']:
        raise RuntimeError('inventory')
    seen_items = set()
    for item in facts['inventory']:
        if set(item) != {'item', 'count', 'minimum'}:
            raise RuntimeError('item keys')
        if not isinstance(item['item'], str) or item['item'].strip() == '':
            raise RuntimeError('item name')
        if item['item'] in seen_items:
            raise RuntimeError('duplicate item')
        seen_items.add(item['item'])
        if isinstance(item['count'], bool) or not isinstance(item['count'], int):
            raise RuntimeError('count type')
        if isinstance(item['minimum'], bool) or not isinstance(item['minimum'], int):
            raise RuntimeError('minimum type')
        if not phrase_found(row['input'], item['item']):
            raise RuntimeError('item missing')
    if sorted(extract_numbers(row['input'])) != fact_numbers(facts):
        raise RuntimeError('numbers not stated exactly')
    low = row['input'].lower()
    for phrase in (
        'complete the time and attendance form',
        'maintain the time and attendance form',
        'complete the inventory list',
        'maintain the inventory list',
    ):
        if phrase not in low:
            raise RuntimeError('coverage')
    total = sum(shift['hours'] for shift in facts['shifts'])
    if mode == 'exact' and total != threshold:
        raise RuntimeError('mode exact')
    if mode == 'under' and not total < threshold:
        raise RuntimeError('mode under')
    if mode == 'over' and not total > threshold:
        raise RuntimeError('mode over')
    rels = []
    for item in facts['inventory']:
        if item['count'] < item['minimum']:
            rels.append('below')
        elif item['count'] > item['minimum']:
            rels.append('above')
        else:
            rels.append('equal')
    if pattern == 'all_above' and any(rel != 'above' for rel in rels):
        raise RuntimeError('pattern above')
    if pattern == 'all_below' and any(rel != 'below' for rel in rels):
        raise RuntimeError('pattern below')
    if pattern == 'one_zero' and not any(item['count'] == 0 for item in facts['inventory']):
        raise RuntimeError('pattern zero')
    if pattern == 'one_equal' and 'equal' not in rels:
        raise RuntimeError('pattern equal')
    if pattern == 'one_below' and 'below' not in rels:
        raise RuntimeError('pattern one below')
    if pattern == 'mixed' and len(facts['inventory']) >= 2 and ('below' not in rels or 'above' not in rels):
        raise RuntimeError('pattern mixed')


def check_set(rows):
    ids = [row['id'] for row in rows]
    if len(ids) != len(set(ids)):
        raise RuntimeError('duplicate id')
    folded = [fold_input(row['input']) for row in rows]
    if len(folded) != len(set(folded)):
        raise RuntimeError('duplicate input')
    keys = [normalize_wording(row['input']) for row in rows]
    if len(keys) != len(set(keys)):
        raise RuntimeError('wording not varied')
    n = len(rows)
    if n >= 2:
        counts = {}
        for key in keys:
            counts[key] = counts.get(key, 0) + 1
        if any(count * 2 > n for count in counts.values()):
            raise RuntimeError('wording share')


def build_row(seed, index):
    style, k, threshold, mode, n_items, pattern, half = PLANS[index % len(PLANS)]
    draw = Draw(seed, f'r{index}')
    worker = FIRST_NAMES[draw.uint(len(FIRST_NAMES))] + ' ' + LAST_NAMES[draw.uint(len(LAST_NAMES))]
    total = choose_total(draw, k, threshold, mode)
    parts = shuffled(draw, split_int(draw, total, k))
    if half:
        parts = apply_half(parts)
    hours = []
    for part in parts:
        if isinstance(part, float) and part.is_integer():
            hours.append(int(part))
        else:
            hours.append(part)
    used = set()
    reserve_hours(used, hours)
    used.add(int(threshold))
    item_names = pick_distinct(draw, ITEMS, n_items)
    kinds = kinds_for(draw, pattern, n_items)
    inventory = []
    for name, kind in zip(item_names, kinds):
        count, minimum = choose_pair(draw, used, kind)
        inventory.append({'item': name, 'count': count, 'minimum': minimum})
    labels = pick_distinct(draw, LABEL_SETS[style], k)
    nl = chr(10)
    shift_text = nl.join(
        SHIFT_FMTS[style].format(label=label, h=fmt_num(h))
        for label, h in zip(labels, hours)
    )
    item_text = nl.join(
        ITEM_FMTS[style].format(item=row['item'], count=fmt_num(row['count']), minimum=fmt_num(row['minimum']))
        for row in inventory
    )
    text = TEMPLATES[style].format(
        worker=worker,
        th=fmt_num(threshold),
        shifts=shift_text,
        items=item_text,
        mark=mark_for(index),
    )
    facts = {
        'worker': worker,
        'shifts': [{'hours': h} for h in hours],
        'overtime_threshold': threshold,
        'inventory': inventory,
    }
    row = {
        'id': f'v-936-{index:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }
    check_row(row, mode, pattern)
    return row


def generate(seed, per_task):
    if per_task < 0:
        raise RuntimeError('per-task')
    rows = [build_row(seed, index) for index in range(per_task)]
    check_set(rows)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = parser.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + chr(10))


if __name__ == '__main__':
    main()
