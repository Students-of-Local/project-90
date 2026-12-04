import argparse
import hashlib
import json
import sys

SAMPLE_NO = 383

PROJECTS = [
    'Cedar Ridge Pump Station',
    'Northvale Clinic Annex',
    'Millrace Data Hall',
    'Quarry Road Water Plant',
    'Easton Cold Storage',
    'Pine Hollow School Addition',
    'Redcliff Transit Garage',
    'Sable Point Marina Shop',
    'Westford Grain Elevator',
    'Ironworks Fabrication Hall',
    'Brighton Kiln Line',
    'Oak Wharf Cold Room',
    'Summit Tank Farm',
    'Willow Creek Filter Building',
    'Orchard Street Library Wing',
    'Lowland Treatment Train',
]

IDS = [
    'Gear East', 'Gear West', 'Dock Panel', 'Chiller Two', 'Air House', 'Crane Rail',
    'Boiler Hall', 'Lighting East', 'Lighting West', 'SWBD-2A', 'SWBD-4C', 'SWBD-6E',
    'SWBD-8G', 'LP-18', 'LP-24', 'LP-36', 'LP-42', 'XFMR-4', 'XFMR-7', 'UPS-Beta',
    'UPS-Delta', 'CHLR-1', 'CHLR-3', 'CRN-9', 'DK-5', 'PNL-6K', 'MDP-8', 'AHU-11',
    'VFD-15', 'GEN-20', 'ATS-30', 'PDB-12', 'EML-16', 'NL-21', 'OL-27', 'RDP-14',
]

POOL = [100, 125, 150, 200, 225, 250, 300, 400, 450, 600, 800]
COUNTS = [3, 2, 8, 4, 5, 6, 3, 7, 3, 4]

COLS = [
    [('Feeder', 'id'), ('19:00', 'e'), ('13:00', 'a'), ('06:00', 'm'), ('Rating', 'r'), ('New load', 'n')],
    [('Feeder', 'id'), ('Rating', 'r'), ('06:00', 'm'), ('19:00', 'e'), ('13:00', 'a'), ('New load', 'n')],
    [('Feeder', 'id'), ('New load', 'n'), ('Rating', 'r'), ('06:00', 'm'), ('19:00', 'e'), ('13:00', 'a')],
    None,
    [('Feeder', 'id'), ('13:00', 'a'), ('06:00', 'm'), ('19:00', 'e'), ('New load', 'n'), ('Rating', 'r')],
    [('Feeder', 'id'), ('06:00', 'm'), ('New load', 'n'), ('Rating', 'r'), ('19:00', 'e'), ('13:00', 'a')],
    None,
    [('Feeder', 'id'), ('19:00', 'e'), ('New load', 'n'), ('13:00', 'a'), ('06:00', 'm'), ('Rating', 'r')],
    [('Feeder', 'id'), ('Rating', 'r'), ('19:00', 'e'), ('06:00', 'm'), ('13:00', 'a'), ('New load', 'n')],
    [('Feeder', 'id'), ('06:00', 'm'), ('13:00', 'a'), ('New load', 'n'), ('19:00', 'e'), ('Rating', 'r')],
]

SEPS = [' | ', ' ; ', '  ', '', ' :: ', ' / ', '', ' ~ ', ', ', ' # ']

CARD3 = [('Feeder', 'id'), ('19:00', 'e'), ('Rating', 'r'), ('06:00', 'm'), ('New load', 'n'), ('13:00', 'a')]
CARD6 = [('Feeder', 'id'), ('New load', 'n'), ('06:00', 'm'), ('19:00', 'e'), ('13:00', 'a'), ('Rating', 'r')]


class Bag:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.data = b''
        self.i = 0
        self.block = 0

    def _fill(self):
        while self.i + 4 > len(self.data):
            if self.block == 0:
                chunk = hashlib.sha256(f'{self.seed}-{self.n}'.encode()).digest()
            else:
                chunk = hashlib.sha256(f'{self.seed}-{self.n}-{self.block}'.encode()).digest()
            self.data += chunk
            self.block += 1

    def uint(self):
        self._fill()
        value = int.from_bytes(self.data[self.i:self.i + 4], 'big')
        self.i += 4
        return value

    def shuffle(self, seq):
        items = list(seq)
        for i in range(len(items) - 1, 0, -1):
            j = self.uint() % (i + 1)
            items[i], items[j] = items[j], items[i]
        return items


def tenths(p, rated):
    return (p * 2000 + rated) // (2 * rated)


def amps_at_most(max_t, rated):
    best = 0
    for p in range(0, rated * 5 + 1):
        if tenths(p, rated) <= max_t:
            best = p
        else:
            break
    return best


def band_peak(rated, low, high):
    found = None
    for p in range(0, rated * 5 + 1):
        if tenths(p, rated) >= low:
            found = p
            break
    if found is None or tenths(found, rated) > high:
        return amps_at_most(high, rated)
    return found


def spread(peak, slot, bag, tie=False):
    vals = [0, 0, 0]
    if peak <= 0:
        return vals
    chosen = {slot}
    if tie:
        chosen.add((slot + 1) % 3)
    for s in chosen:
        vals[s] = peak
    for i in range(3):
        if i not in chosen:
            vals[i] = bag.uint() % peak
    return vals


def with_added(projected, bag, mode):
    if mode == 'zero' or projected <= 0:
        return max(projected, 0), 0
    cap = max(1, projected // 3)
    add = 1 + bag.uint() % cap
    if add >= projected:
        add = projected - 1
    if add < 1:
        return projected, 0
    return projected - add, add


def fmt(n, commas):
    n = int(n)
    if commas and n >= 1000:
        return f'{n:,}'
    return str(n)


def cell(feeder, key, commas):
    if key == 'id':
        return feeder['feeder_id']
    if key == 'm':
        return fmt(feeder['morning_a'], commas)
    if key == 'a':
        return fmt(feeder['afternoon_a'], commas)
    if key == 'e':
        return fmt(feeder['evening_a'], commas)
    if key == 'r':
        return fmt(feeder['rated_a'], commas)
    return fmt(feeder['added_load_a'], commas)


def make_feeders(kind, bag, ids):
    out = []

    def rate():
        return POOL[bag.uint() % len(POOL)]

    def add(fid, rated, peak, slot, added, tie=False):
        morning, afternoon, evening = spread(peak, slot, bag, tie)
        out.append({
            'feeder_id': fid,
            'rated_a': int(rated),
            'morning_a': int(morning),
            'afternoon_a': int(afternoon),
            'evening_a': int(evening),
            'added_load_a': int(added),
        })

    if kind == 0:
        r0, r1, r2 = rate(), rate(), rate()
        add(ids[0], r0, amps_at_most(550, r0), 0, 0, False)
        add(ids[1], r1, band_peak(r1, 820, 980), 1, 0, False)
        add(ids[2], r2, r2 + 1 + bag.uint() % 12, 2, 0, False)
    elif kind == 1:
        r0, r1 = rate(), rate()
        peak0, add0 = with_added(band_peak(r0, 800, 899), bag, 'some')
        add(ids[0], r0, peak0, 1, add0, False)
        peak1, add1 = with_added(r1, bag, 'some')
        add(ids[1], r1, peak1, 0, add1, False)
    elif kind == 2:
        for i in range(8):
            rated = rate()
            if i == 3:
                add(ids[i], rated, 0, 0, 0, False)
            else:
                add(ids[i], rated, amps_at_most(500, rated), i % 3, 0, False)
    elif kind == 3:
        rated = [rate() for _ in range(4)]
        add(ids[0], rated[0], band_peak(rated[0], 860, 970), 2, 0, False)
        peak, added = with_added(rated[1] + 1 + bag.uint() % 20, bag, 'some')
        add(ids[1], rated[1], peak, 0, added, False)
        peak, added = with_added(amps_at_most(600, rated[2]), bag, 'some')
        add(ids[2], rated[2], peak, 1, added, False)
        add(ids[3], rated[3], amps_at_most(450, rated[3]), 0, 0, False)
    elif kind == 4:
        for i in range(5):
            rated = rate()
            if i == 0:
                add(ids[i], rated, band_peak(rated, 850, 990), 1, 1 + bag.uint() % 40, False)
            elif i == 1:
                add(ids[i], rated, rated, 2, 1 + bag.uint() % 25, False)
            else:
                peak = amps_at_most(600, rated)
                add(ids[i], rated, peak, 0, max(1, rated + 1 - peak), False)
    elif kind == 5:
        for i in range(6):
            rated = rate()
            mode = 'zero' if i % 2 == 0 else 'some'
            peak, added = with_added(amps_at_most(620, rated), bag, mode)
            add(ids[i], rated, peak, i % 3, added, False)
    elif kind == 6:
        r0, r1, r2 = rate(), rate(), rate()
        add(ids[0], r0, band_peak(r0, 800, 899), 0, 0, True)
        add(ids[1], r1, r1, 2, 0, False)
        add(ids[2], r2, amps_at_most(500, r2), 1, 0, False)
    elif kind == 7:
        for i in range(7):
            rated = rate()
            if i == 0:
                peak, added = with_added(rated + 1 + bag.uint() % 30, bag, 'some')
                add(ids[i], rated, peak, 0, added, False)
            elif i == 1:
                peak, added = with_added(band_peak(rated, 800, 900), bag, 'some')
                add(ids[i], rated, peak, 2, added, False)
            elif i == 2:
                add(ids[i], rated, amps_at_most(700, rated), 1, 0, False)
            else:
                peak, added = with_added(amps_at_most(550, rated), bag, 'some')
                add(ids[i], rated, peak, i % 3, added, False)
    elif kind == 8:
        add(ids[0], 1200, 1200, 1, 0, False)
        add(ids[1], 1600, 1601, 2, 0, False)
        add(ids[2], 1000, amps_at_most(500, 1000), 0, 0, False)
    else:
        rated = [rate() for _ in range(4)]
        add(ids[0], rated[0], rated[0] + 2, 2, 0, False)
        peak, added = with_added(rated[1], bag, 'some')
        add(ids[1], rated[1], peak, 0, added, False)
        peak, added = with_added(band_peak(rated[2], 800, 880), bag, 'some')
        add(ids[2], rated[2], peak, 1, added, False)
        peak, added = with_added(amps_at_most(480, rated[3]), bag, 'some')
        add(ids[3], rated[3], peak, 2, added, False)
    return out


def prologue(kind, project):
    blocks = [
        [
            'COMMISSIONING SHEET',
            'Study header',
            project,
            'Field crew left this as-built clamp sheet. Figures are amperes.',
            'Compile these readings and write the electrical engineering study report.',
            'A motor was restarted before the last pass; keep the grid, not the scratch pad.',
        ],
        [
            'TRANSMITTAL',
            'Job title',
            project,
            'The attached schedule is the proposed expansion. Readings are in amperes.',
            'Write the electrical engineering study report after you compile every circuit in order.',
            'Vendor cover note: the night shift ran late and the cards arrived in one envelope.',
        ],
        [
            'SCADA EXPORT',
            'Station name',
            project,
            'Code book follows the column order of the raw lines.',
            'Scope line: current system',
            'Compile the raw export into the electrical engineering study and write the report.',
            'The logger dropped a minute of chatter; the rows below are the kept record.',
        ],
        [
            'METER CARDS',
            'Header line',
            project,
            'Clamp log for the potential project named above. Units are amperes.',
            'Compile every card in the order below and write the electrical engineering study report.',
            'One card was smudged; the transcript repeats the figures the tech read aloud.',
        ],
        [
            'WORK ORDER PACKET',
            'Site name',
            project,
            'Scope of work covers the existing system. Ampere figures sit in the register.',
            'Compile the register and write the electrical engineering study report.',
            'The planner filled every new-load cell before the walk-down.',
        ],
        [
            'DELIVERY LOG',
            'Study header',
            project,
            'Planner note: proposed project. Cards below are amperes.',
            'Compile the log and write the electrical engineering study report.',
            'The courier stacked the cards out of time order; the lines below are corrected.',
        ],
        [
            'HAND LOG',
            'Plant name',
            project,
            'The gear on this sheet is existing. Ink readings are amperes.',
            'Compile the hand log and write the electrical engineering study report.',
            'A page was torn; the blocks below are the intact ones.',
        ],
        [
            'ONE-LINE NOTES',
            'Header line',
            project,
            'Treat the schedule as potential. Loads are amperes.',
            'Compile the notes and write the electrical engineering study report.',
            'The drafter circled a spare breaker; only the rows below are in service.',
        ],
        [
            'AMPACITY REGISTER',
            'Register title',
            project,
            'Archive copy of the as-built ampere register, transcribed from meter cards.',
            'Compile the register and write the electrical engineering study report.',
            'Thousands marks are written with a comma.',
        ],
        [
            'MEETING MINUTES',
            'Meeting subject',
            project,
            'Minutes record a proposed expansion of service. Figures copied from the board are amperes.',
            'Compile the appendix and write the electrical engineering study report.',
            'Two speakers disagreed about a spare; the chair kept the table below.',
        ],
    ]
    return '\n'.join(blocks[kind])


def render_cards(feeders, commas, order):
    blocks = []
    for feeder in feeders:
        lines = []
        for label, key in order:
            lines.append(label)
            lines.append(cell(feeder, key, commas))
        blocks.append('\n'.join(lines))
    return '\n\n'.join(blocks)


def render(kind, project, feeders, commas):
    parts = [prologue(kind, project), '']
    if kind == 3:
        parts.append(render_cards(feeders, commas, CARD3))
    elif kind == 6:
        parts.append(render_cards(feeders, commas, CARD6))
    else:
        cols = COLS[kind]
        sep = SEPS[kind]
        if kind == 2:
            book = []
            for letter, (name, _key) in zip('ABCDEF', cols):
                book.append(letter + ' ' + name)
            parts.append('\n'.join(book))
            parts.append('')
        parts.append(sep.join(name for name, _key in cols))
        for feeder in feeders:
            parts.append(sep.join(cell(feeder, key, commas) for _name, key in cols))
    return '\n'.join(parts)


def pick_name(bag, used):
    start = bag.uint() % len(PROJECTS)
    for k in range(len(PROJECTS)):
        cand = PROJECTS[(start + k) % len(PROJECTS)]
        if cand not in used:
            used.add(cand)
            return cand
    return PROJECTS[start] + ' File Copy'


def build(seed, i, used):
    kind = i % 10
    bag = Bag(seed, i)
    project = pick_name(bag, used)
    ids = bag.shuffle(IDS)[:COUNTS[kind]]
    feeders = make_feeders(kind, bag, ids)
    text = render(kind, project, feeders, kind == 8)
    if i >= 10:
        text += '\nFile rider ' + PROJECTS[i % len(PROJECTS)].split()[0]
    return {
        'id': f'v-1363-{i:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {
            'project_name': project,
            'study_type': 'existing' if kind % 2 == 0 else 'potential',
            'feeders': feeders,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    used = set()
    for i in range(args.per_task):
        sys.stdout.write(json.dumps(build(args.seed, i, used)) + '\n')


if __name__ == '__main__':
    main()
