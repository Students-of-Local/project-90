import argparse
import hashlib
import json

# Blind cases for family s0472, sample 472. Layouts differ from a single practice template.

NL = '''
'''

MONTHS = (
    'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
    'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
)

TITLES = (
    (
        'Relay Coil Pull-In Survey',
        'Coil Energize Bench Record',
        'Pull-In Voltage Study',
    ),
    (
        'Bus Duct Temperature Study',
        'Duct Air Temperature Log',
        'Bus Temperature Traverse',
    ),
    (
        'Inverter Output Ripple Log',
        'Output Ripple Capture Sheet',
        'Inverter Ripple Survey',
    ),
    (
        'Harness Continuity Summary',
        'Cable Continuity Record',
        'Continuity Ohm Survey',
    ),
    (
        'Line Filter Attenuation Run',
        'Filter Attenuation Sheet',
        'Attenuation Sweep Record',
    ),
    (
        'Gate Driver Timing Sheet',
        'Driver Timing Capture',
        'Gate Timing Survey',
    ),
    (
        'Enclosure Leakage Notes',
        'Leakage Current Sheet',
        'Case Leakage Record',
    ),
    (
        'Clock Fanout Skew Record',
        'Fanout Skew Sheet',
        'Clock Skew Survey',
    ),
    (
        'Battery Tap Voltage Map',
        'Tap Voltage Sheet',
        'Battery Tap Survey',
    ),
    (
        'Heatsink Gradient Check',
        'Rail Gradient Sheet',
        'Heatsink Temperature Deltas',
    ),
)

LABELS = (
    ('Bench A', 'Bench B', 'Bench C', 'Bench D', 'Bench E', 'Bench F', 'Bench G', 'Bench H'),
    ('Node North', 'Node South', 'Node East', 'Node West', 'Node Near', 'Node Far'),
    ('Phase U', 'Phase V', 'Phase W', 'Phase N', 'Phase G', 'Phase H'),
    ('Coil Primary', 'Coil Secondary', 'Coil Tertiary', 'Coil Boost', 'Coil Buck', 'Coil Snub'),
    ('Bay Alpha', 'Bay Beta', 'Bay Gamma', 'Bay Delta', 'Bay Epsilon', 'Bay Zeta'),
    ('Probe Red', 'Probe Blue', 'Probe Green', 'Probe Amber', 'Probe White', 'Probe Gray'),
    ('Port Left', 'Port Right', 'Port Upper', 'Port Lower', 'Port Front', 'Port Rear'),
    ('Leg East', 'Leg West', 'Leg North', 'Leg South', 'Leg Center', 'Leg Spare'),
    ('Tap High', 'Tap Mid', 'Tap Low', 'Tap Aux', 'Tap Sense', 'Tap Return'),
    ('Rail One', 'Rail Two', 'Rail Three', 'Rail Four', 'Rail Five', 'Rail Six'),
)

COUNTS = (4, 5, 3, 6, 4, 3, 1, 5, 2, 6)

MARKS = (
    'alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot', 'golf', 'hotel',
    'india', 'juliet', 'kilo', 'lima', 'mike', 'november', 'oscar', 'papa',
    'quebec', 'romeo', 'sierra', 'tango', 'uniform', 'victor', 'whiskey',
    'xray', 'yankee', 'zulu',
)


def digest(seed, n):
    text = f'{seed}-{n}'
    return int.from_bytes(hashlib.sha256(text.encode()).digest(), 'big')


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def take(self):
        value = digest(self.seed, self.n)
        self.n += 1
        return value

    def pick(self, options):
        return options[self.take() % len(options)]

    def span(self, lo, hi):
        return lo + self.take() % (hi - lo + 1)


def with_commas(n):
    sign = ''
    if n < 0:
        sign = '-'
        n = -n
    text = str(n)
    groups = []
    while text:
        groups.append(text[-3:])
        text = text[:-3]
    return sign + ','.join(reversed(groups))


def tenth(bag, lo, hi, neg):
    whole = bag.span(lo, hi)
    frac = bag.span(0, 9)
    token = str(whole) + '.' + str(frac)
    if neg:
        token = '-' + token
    return float(token), token


def neg_int(bag):
    n = -bag.span(1, 20)
    return n, str(n)


def thou(bag):
    n = bag.span(1000, 9999)
    return n, with_commas(n)


def small_int(bag, lo, hi):
    n = bag.span(lo, hi)
    return n, str(n)


def sub_unit(bag):
    frac = bag.span(1, 9)
    token = '0.' + str(frac)
    return float(token), token


def repeat_tenth(bag, count, lo, hi, neg):
    made = []
    while len(made) < count:
        made.append(tenth(bag, lo, hi, neg))
    return made


def values_for(bag, index, count):
    if index == 0:
        return repeat_tenth(bag, count, 8, 16, False)
    if index == 1:
        made = [neg_int(bag), tenth(bag, 10, 40, False), tenth(bag, 1, 15, True)]
        while len(made) < count:
            made.append(tenth(bag, 10, 40, False))
        return made
    if index == 2:
        made = [(0, '0')]
        while len(made) < count:
            made.append(tenth(bag, 1, 25, False))
        return made
    if index == 3:
        made = []
        while len(made) < count:
            if len(made) % 2 == 0:
                made.append(thou(bag))
            else:
                made.append(small_int(bag, 120, 480))
        return made
    if index == 4:
        return repeat_tenth(bag, count, 6, 36, False)
    if index == 5:
        return repeat_tenth(bag, count, 12, 45, False)
    if index == 6:
        return [sub_unit(bag)]
    if index == 7:
        made = [(count, str(count))]
        while len(made) < count:
            n, token = small_int(bag, 80, 360)
            if n == count:
                n = 80
                token = str(n)
            made.append((n, token))
        return made
    if index == 8:
        return [tenth(bag, 11, 14, False), tenth(bag, 11, 14, False)]
    made = [tenth(bag, 18, 40, False), tenth(bag, 1, 12, True)]
    while len(made) < count:
        made.append(tenth(bag, 18, 40, False))
    return made


def backdrop(bag):
    day = bag.span(1, 28)
    month = bag.pick(MONTHS)
    year = bag.span(2024, 2027)
    drawing = bag.span(10000, 99999)
    shift = bag.pick(('A', 'B', 'C'))
    code = bag.pick(('HN', 'RD', 'QF', 'LM'))
    return {
        'day': f'{day:02d}',
        'month': month,
        'year': str(year),
        'drawing': str(drawing),
        'shift': shift,
        'code': code,
    }


def pipe(rows):
    lines = []
    for cells in rows:
        lines.append('| ' + ' | '.join(cells) + ' |')
    return NL.join(lines)


def joined(pairs, left_first):
    lines = []
    for lab, tok in pairs:
        if left_first:
            lines.append(lab + '    ' + tok)
        else:
            lines.append(tok + '    ' + lab)
    return NL.join(lines)


def render(index, title, count, pairs, meta):
    drawing = meta['drawing']
    when = meta['day'] + ' ' + meta['month'] + ' ' + meta['year']
    shift = meta['shift']
    code = meta['code']
    count_text = str(count)
    if index == 0:
        body = pipe([['Point', 'Reading']] + [[lab, tok] for lab, tok in pairs])
        lines = [
            'SHOP PACKET',
            'Electronics drafting bench',
            'Drawing DWG ' + drawing,
            'Session date ' + when,
            'Crew shift ' + shift,
            'Work code ' + code,
            '',
            'Document header',
            title,
            '',
            'Drafting writes the technical report from this shop packet and draws a chart that displays the statistics and data in the schedule.',
            'Chart form: vertical bars. Report section: measured results.',
            '',
            'Measurement schedule',
            'Quantity: coil pull-in voltage',
            'Unit: volts',
            'Entries on the schedule: ' + count_text,
            '',
            body,
            '',
            'The category axis of the chart is the point name. The plotted mark is the reading.',
            'Draftsman line ______',
            'Checker line ______',
        ]
        return NL.join(lines)
    if index == 1:
        body = pipe([['Reading', 'Station']] + [[tok, lab] for lab, tok in pairs])
        lines = [
            'CHART WORKSHEET',
            'Electrical drafting queue',
            'Sheet date ' + when,
            'Reference DWG ' + drawing,
            'Queue shift ' + shift,
            'Code ' + code,
            '',
            'Draw a chart displaying the statistics and data in the list, and write the technical report from the same list.',
            'Unit: degrees Celsius. The reading column sits left of the station column.',
            'Chart form: line chart on ledger paper. Pen: fine.',
            '',
            body,
            '',
            'Samples captured: ' + count_text,
            '',
            'Drawing title',
            title,
            'Revision C',
        ]
        return NL.join(lines)
    if index == 2:
        body = joined(pairs, True)
        lines = [
            'INSTRUMENT CAPTURE',
            'Bench log from instrument KITE',
            'Clock ' + when,
            'Trace DWG ' + drawing,
            'Capture shift ' + shift,
            'Work code ' + code,
            '',
            'From this capture, write the technical report and draw a chart of the statistics and data.',
            'Chart form: column chart. A zero ripple reading stays on the chart.',
            '',
            'Header line',
            title,
            '',
            'Stored samples: ' + count_text,
            'Unit: millivolts',
            '',
            'Channel    Ripple',
            body,
            '',
            'End of capture. Grid lines follow the channel order above.',
        ]
        return NL.join(lines)
    if index == 3:
        blocks = []
        for lab, tok in pairs:
            blocks.append('Station ' + lab + NL + 'Measured ohms ' + tok)
        body = (NL + NL).join(blocks)
        lines = [
            'WORK ORDER',
            'Harness lab request',
            'Order DWG ' + drawing,
            'Opened ' + when,
            'Desk shift ' + shift,
            'Work code ' + code,
            '',
            'Work requested: a technical report, plus a chart drawn so the statistics and data are on the figure.',
            'Chart form: bar chart of continuity. Large ohm figures use a thousands comma.',
            '',
            'Report heading',
            title,
            '',
            'Continuity is recorded in ohms.',
            'Row tally: ' + count_text,
            '',
            body,
            '',
            'File the figure with the report. Stations absent above stay off the chart.',
        ]
        return NL.join(lines)
    if index == 4:
        csv_lines = ['station, decibels']
        for lab, tok in pairs:
            csv_lines.append(lab + ', ' + tok)
        body = NL.join(csv_lines)
        lines = [
            'TRANSMITTAL TO DRAFTING',
            'Export for the documentation group',
            'File DWG ' + drawing,
            'Date ' + when,
            'Shift ' + shift,
            'Work code ' + code,
            '',
            'The export feeds the technical report. The chart has to display the statistics and data in the export.',
            'Chart form: point chart. Keep export order.',
            '',
            'Banner',
            title,
            '',
            'Lines exported: ' + count_text,
            'Unit: decibels',
            '',
            body,
            '',
            'Column guide',
            'station: bay stencil on the rack',
            'decibels: attenuation measured on the filter',
        ]
        return NL.join(lines)
    if index == 5:
        body = NL.join([lab + ' ........ ' + tok for lab, tok in pairs])
        lines = [
            'LAB NOTE',
            'Timing book copied for drafting',
            'Book DWG ' + drawing,
            'Date ' + when,
            'Shift ' + shift,
            'Work code ' + code,
            '',
            'Subject',
            title,
            '',
            'Notes for a technical report. The chart drawn with the report displays these statistics and data.',
            'Probe times are in nanoseconds. Chart form: line chart.',
            '',
            body,
            '',
            'Readings in the book: ' + count_text,
            'Plot one point for each probe in the order written.',
        ]
        return NL.join(lines)
    if index == 6:
        lab, tok = pairs[0]
        body = pipe([['Port', 'Leakage'], [lab, tok]])
        lines = [
            'ENGINEERING CHANGE SHEET',
            'Sheet DWG ' + drawing,
            'Date ' + when,
            'Shift ' + shift,
            'Work code ' + code,
            '',
            'Prepare a technical report and draw a chart that displays the statistics and data below.',
            'The sheet holds a single leakage point. The chart still goes in the report.',
            'Chart form: single-point chart. Unit: microamps.',
            '',
            'Title block',
            title,
            '',
            'Rows on this ECR: ' + count_text,
            '',
            body,
            '',
            'One-point charts are filed with the report.',
            'Checker line ______',
        ]
        return NL.join(lines)
    if index == 7:
        body = NL.join([tok + ' ps    ' + lab for lab, tok in pairs])
        lines = [
            'FANOUT MEASUREMENT CARD',
            'Card DWG ' + drawing,
            'Taken ' + when,
            'Shift ' + shift,
            'Work code ' + code,
            '',
            'Reporting job: write the technical report. Graphics job: draw a chart that displays the statistics and data.',
            'Skew is in picoseconds. The figure is listed before the leg name.',
            'Chart form: bar chart.',
            '',
            body,
            '',
            'Tally of points: ' + count_text,
            '',
            'Masthead',
            title,
        ]
        return NL.join(lines)
    if index == 8:
        names = ', '.join([lab for lab, _tok in pairs])
        nums = ', '.join([tok for _lab, tok in pairs])
        lines = [
            'PLOTTING STORYBOARD',
            'Board DWG ' + drawing,
            'Date ' + when,
            'Shift ' + shift,
            'Work code ' + code,
            '',
            'Storyboard for a chart that displays the statistics and data. The technical report uses that chart.',
            'Scale: one volt per grid line. Sheet: tabloid. Pen: fine.',
            '',
            'Stations: ' + names,
            'Volts: ' + nums,
            '',
            'Points to plot: ' + count_text,
            '',
            'Chart caption header',
            title,
        ]
        return NL.join(lines)
    names = ', '.join([lab for lab, _tok in pairs])
    nums = ', '.join([tok for _lab, tok in pairs])
    lines = [
        'GRADIENT CHECKLIST',
        'Heatsink rail survey',
        'Chit DWG ' + drawing,
        'Date ' + when,
        'Shift ' + shift,
        'Work code ' + code,
        '',
        'Checklist for drawing a chart of the statistics and data and for writing the technical report.',
        'Gradients are in degrees and may fall below zero. Chart form: line chart.',
        '',
        'Job title',
        title,
        '',
        'Rails in order: ' + names,
        'Readings: ' + nums,
        '',
        'Count of rails: ' + count_text,
        'Sign the chart and cite it in the report.',
    ]
    return NL.join(lines)


def bounded(text, phrase):
    if phrase == '':
        return False
    start = 0
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        before = text[found - 1] if found else ' '
        end = found + len(phrase)
        after = text[end] if end < len(text) else ' '
        if before.isalnum() or after.isalnum():
            start = found + 1
            continue
        return True


def ensure(text, title, count, labels, tokens):
    if not bounded(text, title):
        raise SystemExit('title missing')
    if not bounded(text, str(count)):
        raise SystemExit('count missing')
    for lab in labels:
        if not bounded(text, lab):
            raise SystemExit('label missing')
    for tok in tokens:
        if not bounded(text, tok):
            raise SystemExit('value missing')


def make_row(bag, i):
    kind = i % 10
    title = bag.pick(TITLES[kind])
    count = COUNTS[kind]
    bank = LABELS[kind]
    start = bag.take() % len(bank)
    labels = []
    for k in range(count):
        labels.append(bank[(start + k) % len(bank)])
    made = values_for(bag, kind, count)
    if len(made) != count or len(labels) != len(set(labels)):
        raise SystemExit('series shape')
    pairs = []
    series = []
    tokens = []
    for lab, item in zip(labels, made):
        value, token = item
        pairs.append((lab, token))
        tokens.append(token)
        series.append({'label': lab, 'value': value})
    meta = backdrop(bag)
    text = render(kind, title, count, pairs, meta)
    if i >= 10:
        text = text + 'Batch mark ' + MARKS[i % 26] + ' ' + MARKS[(i // 26) % 26] + NL
    ensure(text, title, count, labels, tokens)
    facts = {
        'report_title': title,
        'sample_count': count,
        'series': series,
    }
    return {
        'id': f'v-t472-{i:02d}',
        'sample_no': 472,
        'input': text,
        'facts': facts,
    }


def build(seed, n):
    bag = Bag(str(seed))
    rows = []
    for i in range(n):
        rows.append(make_row(bag, i))
    return rows


def fold_ws(text):
    return ' '.join(text.lower().split())


def digit_fold(text):
    out = []
    in_digits = False
    in_space = False
    for ch in text.lower():
        if ch.isdigit():
            if not in_digits:
                out.append('0')
            in_digits = True
            in_space = False
            continue
        in_digits = False
        if ch.isspace():
            if not in_space:
                out.append(' ')
            in_space = True
            continue
        in_space = False
        out.append(ch)
    return ''.join(out).strip()


def check_id(ident):
    if not ident.startswith('v-'):
        return False
    body = ident[2:]
    if not 1 <= len(body) <= 40:
        return False
    allowed = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-'
    for ch in body:
        if ch not in allowed:
            return False
    return True


def validate(rows, n):
    if len(rows) != n:
        raise SystemExit('row count')
    seen_id = set()
    seen_fold = set()
    norms = []
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            raise SystemExit('row keys')
        if 'expected' in row:
            raise SystemExit('expected key')
        if not check_id(row['id']):
            raise SystemExit('bad id')
        if row['id'] in seen_id:
            raise SystemExit('dup id')
        seen_id.add(row['id'])
        if type(row['sample_no']) is not int or row['sample_no'] != 472:
            raise SystemExit('sample')
        text = row['input']
        if type(text) is not str or text.strip() == '':
            raise SystemExit('input')
        folded = fold_ws(text)
        if folded in seen_fold:
            raise SystemExit('dup input')
        seen_fold.add(folded)
        norms.append(digit_fold(text))
        facts = row['facts']
        if set(facts) != {'report_title', 'sample_count', 'series'}:
            raise SystemExit('facts keys')
        title = facts['report_title']
        if type(title) is not str or title.strip() == '':
            raise SystemExit('title')
        if type(facts['sample_count']) is not int:
            raise SystemExit('count type')
        series = facts['series']
        if type(series) is not list or len(series) != facts['sample_count']:
            raise SystemExit('series')
        if not bounded(text, title) or not bounded(text, str(facts['sample_count'])):
            raise SystemExit('unstated')
        for item in series:
            if set(item) != {'label', 'value'}:
                raise SystemExit('item keys')
            label = item['label']
            value = item['value']
            if type(label) is not str or label.strip() == '':
                raise SystemExit('label')
            if type(value) is bool or not isinstance(value, (int, float)):
                raise SystemExit('value type')
            if not bounded(text, label):
                raise SystemExit('unstated label')
    if n:
        counts = {}
        for item in norms:
            counts[item] = counts.get(item, 0) + 1
        limit = n // 2
        if limit < 1:
            limit = 1
        if max(counts.values()) > limit:
            raise SystemExit('wording')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True, dest='per_task')
    args = parser.parse_args()
    if args.per_task < 0:
        raise SystemExit('negative count')
    rows = build(args.seed, args.per_task)
    validate(rows, args.per_task)
    for row in rows:
        print(json.dumps(row, allow_nan=False))


if __name__ == '__main__':
    main()
