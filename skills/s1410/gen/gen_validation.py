import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 1410
PW = ('per wafer', 'each wafer', 'min/wafer')
BA = ('per lot', 'per batch', 'whole lot', 'batch time')
CUES = {'per_wafer': PW, 'batch': BA}
LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
K_FOR = (3, 4, 5, 6, 3, 5, 4, 6, 4, 5)
WAFER_CHOICES = (
    (25, 24, 18),
    (12, 13, 16),
    (24, 25, 20),
    (18, 15, 21),
    (1,),
    (48, 36, 42),
    (6, 8, 4),
    (13, 17, 19),
    (8, 9, 7),
    (16, 14, 22),
)
MINUTE_RANGES = {'hot': (30, 90), 'bake': (2, 20), 'dep': (4, 40), 'room': (2, 25)}
BAND_RANGES = {'hot': (760, 960), 'bake': (90, 145), 'dep': (280, 410), 'room': (18, 35)}
NAMES = (
    'HMDS Prime', 'Resist Coat', 'Softbake', 'Align Expose', 'Puddle Develop', 'Hardbake',
    'Oxide Etch', 'Ash Strip', 'Nitride Dep', 'RTP Anneal', 'Standard Clean', 'Furnace Drive',
    'Poly Dep', 'Gate Etch', 'Spacer Dep', 'Spacer Etch', 'Source Implant', 'Drain Implant',
    'Silicide Form', 'Tungsten Fill', 'CMP Planar', 'Via Open', 'Barrier Liner', 'Copper Plate',
    'Copper CMP', 'Nitride Seal', 'Pad Open', 'Final Rinse', 'Hot Plate Bake', 'Plasma Descum',
    'Wet Strip', 'ARC Apply', 'Trench Etch', 'Liner Oxide', 'Anneal Soak', 'Metal Sputter',
    'Scribe Check', 'Backgrind', 'Bond Pad', 'Solvent Clean', 'UV Cure', 'TEOS Dep',
    'Contact Open', 'Nickel Plate', 'Gold Flash', 'Probe Mark',
)
BANNED = ('per wafer', 'each wafer', 'min/wafer', 'per lot', 'per batch', 'whole lot', 'batch time')
COL_KEYS = ('name', 'after', 'minutes', 'cue', 'setpoint', 'tolerance')


def pack(banner, deck, wo_label, lot_label, qty_label, wo_note, instr_title, instr,
         formula_title, formula, chart_title, chart_note, ask, close_lines, order,
         style, sep, columns):
    return {
        'banner': banner,
        'deck': deck,
        'wo_label': wo_label,
        'lot_label': lot_label,
        'qty_label': qty_label,
        'wo_note': wo_note,
        'instr_title': instr_title,
        'instr': instr,
        'formula_title': formula_title,
        'formula': formula,
        'chart_title': chart_title,
        'chart_note': chart_note,
        'ask': ask,
        'close_lines': close_lines,
        'order': order,
        'style': style,
        'sep': sep,
        'columns': columns,
    }


CONFIGS = (
    pack(
        'CEDAR BAY TRAVELER',
        'Cedar bay traveler for a single boat. Keep this jacket with the carrier.',
        'Work order', 'Lot ticket', 'Wafer quantity',
        'Use the assigned carrier. Do not split the lot.',
        'INSTRUCTIONS',
        'Read the packet before the boat is loaded. The processing chart is filed in print order, and print order is not the order the lot must run. Build the run sequence from the prior-step column. A predecessor value of START marks the opening operation of the lot. Later operations wait until the named operation has finished. The allowance is how far above or below the target the tool may sit. Hold that window for the full clock on the row. Stop and call the shift lead if the tool cannot hold the target.',
        'FORMULA',
        'Time formula. A timing mark of {pw} is a single-wafer rate: multiply the listed minutes by the wafer quantity on the work order. A timing mark of {ba} already covers the boat: use the listed minutes once.',
        'PROCESSING CHART',
        'Rows stay in print order. Do not sort this sheet.',
        'From this work order, the instructions, the formulas, and the processing chart, determine specifications and the sequence of operations.',
        (
            'Return the signed traveler to the lot shelf when the boat leaves the bay.',
            'Run sequence, blank on this copy:',
            'Temperature specifications, blank on this copy:',
        ),
        ('wo', 'instr', 'formula', 'chart'),
        'table', ' | ',
        (('setpoint', 'Target C'), ('tolerance', 'Allowance C'), ('minutes', 'Clock'), ('cue', 'Timing mark'), ('after', 'Prior step'), ('name', 'Operation')),
    ),
    pack(
        'KESTREL MODULE ROUTE SHEET',
        'Kestrel module route sheet. This copy is the controlled packet for the boat.',
        'Dispatch sheet', 'Carrier lot', 'Pieces on boat',
        'Keep the wafers in the assigned boat.',
        'OPERATOR INSTRUCTIONS',
        'Do not run the chart from top to bottom. The prior-step column is the sequence. START in that column means the lot opens on that operation. Later operations start only after the named prior operation is finished. Allowance is the permitted swing around the target, above or below, in degrees. Call the shift lead before a tool setting is changed.',
        'CLOCK FORMULA',
        'Clock formula. Where the timing mark reads {pw}, multiply the listed minutes by the wafer quantity. Where the timing mark reads {ba}, keep the listed minutes as the boat time.',
        'MODULE PROCESSING CHART',
        'Top to bottom is filing order, not the order to run.',
        'Study the work order, the instructions, the formulas, and the chart to determine specifications and the sequence of operations.',
        (
            'Leave the route sheet on the module clipboard when the boat moves on.',
            'Sequence of operations, blank on this copy:',
            'Specifications, blank on this copy:',
        ),
        ('chart', 'wo', 'formula', 'instr'),
        'table', ' :: ',
        (('after', 'Prior step'), ('cue', 'Timing mark'), ('name', 'Operation'), ('tolerance', 'Allowance C'), ('setpoint', 'Target C'), ('minutes', 'Clock')),
    ),
    pack(
        'NORTHLINE LAUNCH PACKET',
        'Northline launch packet for the film bays. One boat and one packet.',
        'Shop paper', 'Material lot', 'Lot size',
        'The lot stays together for the full flow.',
        'RUN INSTRUCTIONS',
        'File order on the chart is the order of the rows, not the run sequence. Find the row whose prior step is START and run that operation first. Then run the operation whose prior step names the one just finished, and continue until the chart is exhausted. The allowance column is the number of degrees allowed above or below the target. If the tool leaves that band, stop the boat and call the shift lead.',
        'TIME FORMULA',
        'Time formula. Multiply listed minutes by the wafer quantity if the timing mark is {pw}. Leave the listed minutes as they stand if the timing mark is {ba}.',
        'BAY PROCESSING CHART',
        'Leave the rows in the order printed here.',
        'Use the work order, the instructions, the formulas, and the processing chart to determine specifications and the sequence of operations before the boat is run.',
        (
            'File the packet at the area desk when the lot is done.',
            'Sequence to run, blank on this copy:',
            'Specifications to hold, blank on this copy:',
        ),
        ('formula', 'instr', 'wo', 'chart'),
        'table', ' // ',
        (('minutes', 'Clock'), ('name', 'Operation'), ('setpoint', 'Target C'), ('after', 'Prior step'), ('tolerance', 'Allowance C'), ('cue', 'Timing mark')),
    ),
    pack(
        'HARBOR RELEASE PACKET',
        'Harbor release packet. The chart here is the planner copy.',
        'Run document', 'Printed lot', 'Qty',
        'Do not add a row that is absent from the chart.',
        'BAY INSTRUCTIONS',
        'The processing chart lists operations in the order the planner filed them. That filing order is not the sequence. Sequence follows the prior column, beginning at START. Temperature specification of a row is its target together with its allowance. The allowance is not a second target; it is the band around the target.',
        'FORMULA SHEET',
        'Formula. The marks {pw} mean the clock is for a single wafer, so scale the minutes by the wafer quantity. The marks {ba} mean the clock already spans the boat.',
        'PLANNER PROCESSING CHART',
        'The planner order is the row order on this chart.',
        'Determine specifications and the sequence of operations only from the work order, the instructions, the formulas, and the chart.',
        (
            'The bay keeps the jacket until the lot is logged out.',
            'Blank line for the sequence of operations:',
            'Blank line for the specifications:',
        ),
        ('instr', 'formula', 'chart', 'wo'),
        'table', ' ~ ',
        (('cue', 'Timing mark'), ('tolerance', 'Allowance C'), ('after', 'Prior step'), ('minutes', 'Clock'), ('name', 'Operation'), ('setpoint', 'Target C')),
    ),
    pack(
        'REDLINE SHIFT PACKET',
        'Redline shift packet. The oncoming crew takes the boat only with this packet.',
        'Traveler', 'Boat lot', 'Wafer count',
        'The shift lead owns holds. Crews do not rewrite the chart.',
        'PROCESS INSTRUCTIONS',
        'A predecessor cell of START identifies the opening operation. All other predecessor cells name the operation that must finish immediately before that row. Ignore the printed row order when you choose what to run next. Read the allowance as a band above or below the target in degrees.',
        'RATE FORMULA',
        'Rate formula. Treat {pw} as a wafer-by-wafer clock and multiply by the wafer quantity. Treat {ba} as a boat-level clock and do not multiply.',
        'SHIFT PROCESSING CHART',
        'Do not reorder the lines. Read the predecessor column for the sequence.',
        'Determine specifications and the sequence of operations by reading the work order, the instructions, the formulas, and the processing chart together.',
        (
            'Keep a copy in the shift book and send the original with the boat.',
            'Write the sequence of operations on the jacket, not on this copy.',
            'Write the specifications on the jacket, not on this copy.',
        ),
        ('wo', 'chart', 'instr', 'formula'),
        'table', ' * ',
        (('name', 'Operation'), ('minutes', 'Clock'), ('tolerance', 'Allowance C'), ('cue', 'Timing mark'), ('after', 'Prior step'), ('setpoint', 'Target C')),
    ),
    pack(
        'QUARRY THERMAL TRAVELER',
        'Quarry traveler for the thermal bays. The boat identity is on this sheet.',
        'Job packet', 'Lot number', 'Wafers in boat',
        'Thermal loads use the quartz boat named by this packet.',
        'HANDLING INSTRUCTIONS',
        'Load the boat only after you have walked the predecessor chain. Begin at START. Do not follow the sheet from the top line downward. Specification for temperature is the printed target and the printed allowance on the same row. The allowance reaches above the target and below it by the printed amount.',
        'FORMULA NOTE',
        'Formula note. For timing {pw}, lot minutes equal the listed minutes multiplied by the wafer quantity. For timing {ba}, lot minutes equal the listed minutes.',
        'THERMAL PROCESSING CHART',
        'Filing order runs down the page. Run order does not.',
        'Walk the work order, the instructions, the formulas, and the chart, and determine specifications and the sequence of operations.',
        (
            'Store the traveler in the cabinet when the boat is unloaded.',
            'Sequence of operations (jacket entry, blank here):',
            'Specifications (jacket entry, blank here):',
        ),
        ('formula', 'wo', 'chart', 'instr'),
        'table', ' -- ',
        (('tolerance', 'Allowance C'), ('after', 'Prior step'), ('cue', 'Timing mark'), ('name', 'Operation'), ('minutes', 'Clock'), ('setpoint', 'Target C')),
    ),
    pack(
        'MAPLE DISPATCH PACKET',
        'Maple dispatch packet. The bay will not run a boat that arrives without it.',
        'Order sheet', 'Fab lot', 'Boat count',
        'The bay will not accept a boat without this dispatch.',
        'STEP INSTRUCTIONS',
        'Predecessor START opens the lot. The next operation is the row that names the finished operation in its predecessor cell. Repeat until all rows have a place in the sequence. Degrees of allowance are the allowed rise above the target and the allowed fall below it.',
        'FORMULA CARD',
        'Formula card. Single-wafer marks ({pw}) scale with the wafer quantity. Boat-level marks ({ba}) do not scale.',
        'DISPATCH PROCESSING CHART',
        'This chart is a list, not a sequence. The predecessor column sequences the lot.',
        'Determine specifications and the sequence of operations from the work order, the instructions, the formulas, and the processing chart, not from the printed row order.',
        (
            'Put the packet back on the dispatch hook.',
            'Run sequence blank:',
            'Specifications blank:',
        ),
        ('instr', 'chart', 'wo', 'formula'),
        'table', ' >> ',
        (('setpoint', 'Target C'), ('name', 'Operation'), ('cue', 'Timing mark'), ('minutes', 'Clock'), ('after', 'Prior step'), ('tolerance', 'Allowance C')),
    ),
    pack(
        'SILVERBOW PROCESS PACKET',
        'Silverbow packet. Several bays share this single jacket.',
        'Release paper', 'Lot code', 'Wafer qty',
        'Keep the packet with the carrier.',
        'LOT INSTRUCTIONS',
        'Treat the chart as a scrambled filing list. The run sequence is the chain tied together by the predecessor column, and the chain starts at START. Record a temperature specification for an operation as its target and its allowance. Allowance means the tool may be that many degrees hotter or colder than the target.',
        'LOT TIME FORMULA',
        'Lot time formula. Multiply only when the mark is {pw}. Do not multiply when the mark is {ba}.',
        'FILED PROCESSING CHART',
        'Each line is one filed operation. Follows, Clock, Step, Target, Mark, and Window name the fields in that order.',
        'Determine specifications and the sequence of operations for the lot. Use the work order, the instructions, the formulas, and the chart.',
        (
            'File the packet with the tool log.',
            'Sequence of operations to be filled on the bay card:',
            'Specifications to be filled on the bay card:',
        ),
        ('chart', 'formula', 'instr', 'wo'),
        'inline', ' @@ ',
        (('after', 'Follows'), ('minutes', 'Clock'), ('name', 'Step'), ('setpoint', 'Target'), ('cue', 'Mark'), ('tolerance', 'Window')),
    ),
    pack(
        'WESTFORGE TRAVELER',
        'Westforge traveler. The boat stays intact from the first operation through the last.',
        'Packet id', 'Lot mark', 'Piece count',
        'The bay will refuse a lot whose packet does not match the boat.',
        'TOOL INSTRUCTIONS',
        'Do not assume the first printed row is the first operation. The first operation is the one linked from START. Walk forward by matching the predecessor name to the operation just finished. The temperature specification is the target on the row, and the allowance is the permitted departure above or below that target.',
        'BAY FORMULA',
        'Bay formula. {pw} means the minutes are for a single wafer. {ba} means the minutes already cover every wafer on the boat.',
        'TOOL PROCESSING CHART',
        'Each line is one filed operation. Basis, Recipe, Waits on, Degrees, Duration, and Band name the fields in that order.',
        'Read the work order with the instructions, the formulas, and the processing chart, then determine specifications and the sequence of operations.',
        (
            'Return the traveler to planning.',
            'Leave the sequence of operations blank on this copy.',
            'Leave the specifications blank on this copy.',
        ),
        ('wo', 'formula', 'instr', 'chart'),
        'inline', ' <> ',
        (('cue', 'Basis'), ('name', 'Recipe'), ('after', 'Waits on'), ('setpoint', 'Degrees'), ('minutes', 'Duration'), ('tolerance', 'Band')),
    ),
    pack(
        'LOWLAND PACKET',
        'Lowland packet. The closing bay will not start when the packet is missing.',
        'Work order', 'Traveler lot', 'Qty on carrier',
        'Do not start the boat when the packet is missing.',
        'SHIFT INSTRUCTIONS',
        'Night shift runs the packet the day planner released. Print order is filing order. Run order is the predecessor chain that begins at START. Take the temperature specification from the target and the allowance, not from memory of an earlier lot. The allowance is the span above the target and the same span below it.',
        'TIMING FORMULA',
        'Timing formula. Use multiplication by the wafer quantity for {pw}. Use the printed minutes alone for {ba}.',
        'CLOSING PROCESSING CHART',
        'Each line is one filed operation. Listed time, Plus minus span, Set temp, Module, After step, and Rate mark name the fields in that order.',
        'Before the tool is started, determine specifications and the sequence of operations from the work order, the instructions, the formulas, and the chart.',
        (
            'Hang the packet on the outgoing rack.',
            'Sequence of operations is not filled in here.',
            'Specifications are not filled in here.',
        ),
        ('instr', 'wo', 'formula', 'chart'),
        'inline', ' && ',
        (('minutes', 'Listed time'), ('tolerance', 'Plus minus span'), ('setpoint', 'Set temp'), ('name', 'Module'), ('after', 'After step'), ('cue', 'Rate mark')),
    ),
)


def audit_configs():
    assert len(CONFIGS) == 10
    assert len(K_FOR) == 10
    assert len(WAFER_CHOICES) == 10
    assert len(NAMES) >= 6
    seen_banner = set()
    for item in CONFIGS:
        assert item['banner'] not in seen_banner
        seen_banner.add(item['banner'])
        assert set(item['order']) == {'wo', 'instr', 'formula', 'chart'}
        assert len(item['order']) == 4
        assert item['style'] in ('table', 'inline')
        assert item['sep'].startswith(' ') and item['sep'].endswith(' ') and item['sep'].strip()
        cols = []
        for key, label in item['columns']:
            assert key in COL_KEYS
            assert label.strip()
            cols.append(key)
        assert cols == list(dict.fromkeys(cols))
        assert set(cols) == set(COL_KEYS)
        assert '{pw}' in item['formula'] and '{ba}' in item['formula']
        blobs = [
            item['banner'], item['deck'], item['wo_label'], item['lot_label'], item['qty_label'],
            item['wo_note'], item['instr_title'], item['instr'], item['formula_title'], item['formula'],
            item['chart_title'], item['chart_note'], item['ask'], item['sep'],
        ]
        blobs.extend(item['close_lines'])
        for _key, label in item['columns']:
            blobs.append(label)
        for blob in blobs:
            assert isinstance(blob, str) and blob.strip()
            for ch in blob:
                assert not ch.isdigit()
            for phrase in BANNED:
                assert phrase not in blob


def seed_digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def digest_stream(seed, n):
    block = seed_digest(seed, n)
    while True:
        for byte in block:
            yield byte
        block = hashlib.sha256(block).digest()


class Draw:
    def __init__(self, seed, n):
        self._it = digest_stream(seed, n)

    def nat(self, mod):
        value = 0
        for _ in range(4):
            value = (value << 8) | next(self._it)
        return value % mod

    def take(self, items, count):
        pool = list(items)
        out = []
        for _ in range(count):
            out.append(pool.pop(self.nat(len(pool))))
        return out

    def shuffle(self, items):
        pool = list(items)
        out = []
        while pool:
            out.append(pool.pop(self.nat(len(pool))))
        return out


class Used:
    def __init__(self):
        self.full = set()
        self.heads = set()

    def ok(self, token):
        head = token.split('.')[0]
        if token in self.full or head in self.heads:
            return False
        return True

    def add(self, token):
        self.full.add(token)
        self.heads.add(token.split('.')[0])


def choose_token(draw, preferred, used, decimals_only=False):
    opts = []
    for token in preferred:
        if decimals_only and '.' not in token:
            continue
        if used.ok(token):
            opts.append(token)
    if not opts:
        for i in range(100, 990):
            token = str(i) + '.5' if decimals_only else str(i)
            if used.ok(token):
                opts.append(token)
            if len(opts) >= 40:
                break
    assert opts
    token = opts[draw.nat(len(opts))]
    used.add(token)
    return token


def to_num(token):
    if '.' in token:
        return float(token)
    return int(token)


def name_band(name):
    if any(key in name for key in ('Furnace', 'Anneal', 'Drive', 'Soak', 'RTP')):
        return 'hot'
    if any(key in name for key in ('Softbake', 'Hardbake', 'Hot Plate', 'UV Cure')):
        return 'bake'
    if any(key in name for key in ('Dep', 'Sputter', 'Silicide', 'Tungsten', 'Nitride Seal', 'Liner Oxide', 'Barrier')):
        return 'dep'
    return 'room'


def assign_modes(names, draw):
    modes = []
    for name in names:
        band = name_band(name)
        roll = draw.nat(4)
        if band == 'hot':
            modes.append('batch' if roll else 'per_wafer')
        elif band == 'bake':
            modes.append('batch' if roll == 0 else 'per_wafer')
        else:
            modes.append('per_wafer' if roll % 2 == 0 else 'batch')
    if 'per_wafer' not in modes:
        modes[0] = 'per_wafer'
    if 'batch' not in modes:
        modes[-1] = 'batch'
    return modes


def scramble(draw, k, n):
    order = draw.shuffle(list(range(k)))
    ident = list(range(k))
    if order == ident:
        order = order[1:] + order[:1]
    if n % 2 == 0 and order[0] == 0:
        order = order[1:] + order[:1]
    if order == ident:
        order = order[1:] + order[:1]
    assert order != ident
    return order


def boundary(ch):
    return not (ch.isalnum() or ch == '_')


def has_whole(text, phrase):
    start = 0
    size = len(phrase)
    while True:
        found = text.find(phrase, start)
        if found < 0:
            return False
        before = text[found - 1] if found else ' '
        after_at = found + size
        after = text[after_at] if after_at < len(text) else ' '
        if boundary(before) and boundary(after):
            return True
        start = found + 1


def has_number(text, token):
    start = 0
    size = len(token)
    while True:
        found = text.find(token, start)
        if found < 0:
            return False
        before = text[found - 1] if found else ' '
        after_at = found + size
        after = text[after_at] if after_at < len(text) else ' '
        if before.isdigit() or before == '.' or (before == '-' and not token.startswith('-')):
            start = found + 1
            continue
        if after.isdigit() or after == '.':
            start = found + 1
            continue
        return True


def comma_between_digits(text):
    for i, ch in enumerate(text):
        if ch == ',' and i and i + 1 < len(text):
            if text[i - 1].isdigit() and text[i + 1].isdigit():
                return True
    return False


def assert_chain(ops):
    names = [op['name'] for op in ops]
    assert len(names) == len(set(names))
    starters = [op for op in ops if op['after'] == 'START']
    assert len(starters) == 1
    follower = {}
    for op in ops:
        if op['after'] == 'START':
            continue
        assert op['after'] in names and op['after'] != op['name']
        assert op['after'] not in follower
        follower[op['after']] = op['name']
    seq = [starters[0]['name']]
    while len(seq) < len(ops):
        assert seq[-1] in follower
        seq.append(follower[seq[-1]])
    assert sorted(seq) == sorted(names)
    assert seq != names


def join_marks(ops, mode):
    seen = []
    for op in ops:
        if op['mode'] == mode and op['cue'] not in seen:
            seen.append(op['cue'])
    assert seen
    if len(seen) == 1:
        return seen[0]
    return ' or '.join(seen)


def line_for(op, cfg):
    parts = []
    for key, label in cfg['columns']:
        val = op['txt'][key]
        if cfg['style'] == 'inline':
            parts.append(label + ' ' + val)
        else:
            parts.append(val)
    return cfg['sep'].join(parts)


def build_text(cfg, wo, lot, wafer_token, chart, formula):
    wo_block = NL.join((
        cfg['deck'],
        cfg['wo_label'] + ': ' + wo,
        cfg['lot_label'] + ': ' + lot,
        cfg['qty_label'] + ': ' + wafer_token,
        cfg['wo_note'],
    ))
    instr_block = cfg['instr_title'] + NL + cfg['instr']
    formula_block = cfg['formula_title'] + NL + formula
    chart_lines = [cfg['chart_title'], cfg['chart_note']]
    if cfg['style'] == 'table':
        chart_lines.append(cfg['sep'].join(label for _key, label in cfg['columns']))
    for op in chart:
        chart_lines.append(line_for(op, cfg))
    chart_block = NL.join(chart_lines)
    blocks = {
        'wo': wo_block,
        'instr': instr_block,
        'formula': formula_block,
        'chart': chart_block,
    }
    parts = [cfg['banner'], '']
    for key in cfg['order']:
        parts.append(blocks[key])
        parts.append('')
    parts.append(cfg['ask'])
    parts.append(NL.join(cfg['close_lines']))
    text = NL.join(parts).strip() + NL
    assert chart_block in text
    return text


def make_ids(draw):
    wo = 'WO-' + str(10000 + draw.nat(90000))
    lot_n = str(1000 + draw.nat(9000))
    if draw.nat(2) == 0:
        lot = 'LT-' + lot_n + '-' + LETTERS[draw.nat(len(LETTERS))]
    else:
        lot = 'LT-' + lot_n
    return wo, lot


def band_tokens(lo, hi):
    tokens = []
    for i in range(lo, hi + 1):
        tokens.append(str(i))
        tokens.append(str(i) + '.5')
    return tokens


def make_row(seed, n):
    draw = Draw(seed, n)
    cfg = CONFIGS[n % len(CONFIGS)]
    k = K_FOR[n % len(K_FOR)]
    names = draw.take(NAMES, k)
    modes = assign_modes(names, draw)
    used = Used()
    wafer_choices = [str(item) for item in WAFER_CHOICES[n % len(WAFER_CHOICES)]]
    wafer_token = choose_token(draw, wafer_choices, used)
    wafer_count = int(wafer_token)
    assert str(wafer_count) == wafer_token
    run = []
    for j, name in enumerate(names):
        mode = modes[j]
        cue = CUES[mode][draw.nat(len(CUES[mode]))]
        band = name_band(name)
        lo, hi = MINUTE_RANGES[band]
        minutes_token = choose_token(draw, [str(i) for i in range(lo, hi + 1)], used)
        slo, shi = BAND_RANGES[band]
        force_sp = (j == 0 and n % 2 == 0) or (j == 1 and n % 2 == 1)
        setpoint_token = choose_token(draw, band_tokens(slo, shi), used, decimals_only=force_sp)
        tol_preferred = [str(i) for i in (2, 3, 4, 6, 7, 8, 9, 11, 14, 16)]
        tol_preferred.extend(str(i) + '.5' for i in (1, 2, 3, 4, 6, 7, 8, 9))
        force_tol = j == k - 1 and n % 3 == 0
        tol_token = choose_token(draw, tol_preferred, used, decimals_only=force_tol)
        minutes = int(minutes_token)
        setpoint_c = to_num(setpoint_token)
        tolerance_c = to_num(tol_token)
        assert json.dumps(minutes) == minutes_token
        assert json.dumps(setpoint_c) == setpoint_token
        assert json.dumps(tolerance_c) == tol_token
        assert json.dumps(wafer_count) == wafer_token
        run.append({
            'name': name,
            'after': 'START' if j == 0 else names[j - 1],
            'mode': mode,
            'cue': cue,
            'minutes': minutes,
            'setpoint_c': setpoint_c,
            'tolerance_c': tolerance_c,
            'txt': {
                'name': name,
                'after': 'START' if j == 0 else names[j - 1],
                'minutes': minutes_token,
                'cue': cue,
                'setpoint': setpoint_token,
                'tolerance': tol_token,
            },
        })
    chart = [run[i] for i in scramble(draw, k, n)]
    assert_chain(chart)
    assert {op['mode'] for op in chart} == {'per_wafer', 'batch'}
    wo, lot = make_ids(draw)
    pw = join_marks(chart, 'per_wafer')
    ba = join_marks(chart, 'batch')
    formula = cfg['formula'].replace('{pw}', pw).replace('{ba}', ba)
    assert '{pw}' not in formula and '{ba}' not in formula
    text = build_text(cfg, wo, lot, wafer_token, chart, formula)
    if n >= len(CONFIGS):
        alpha = 'abcdefghijklmnopqrstuvwxyz'
        digest = seed_digest(seed, n)
        tag = ''.join(alpha[byte % 26] for byte in digest[:8])
        text = 'Supplement ' + tag + NL + text
    assert has_whole(text, wo)
    assert has_whole(text, lot)
    assert has_whole(text, 'START')
    assert has_number(text, wafer_token)
    for leaked in ('per_wafer', 'setpoint_c', 'tolerance_c', 'wafer_count', 'work_order_no', 'lot_id'):
        assert leaked not in text
    assert not comma_between_digits(text)
    facts_ops = []
    for op in chart:
        assert op['cue'] in CUES[op['mode']]
        assert has_whole(text, op['name'])
        assert has_whole(text, op['after'])
        assert has_whole(text, op['cue'])
        assert has_number(text, op['txt']['minutes'])
        assert has_number(text, op['txt']['setpoint'])
        assert has_number(text, op['txt']['tolerance'])
        assert op['name'].strip() and op['after'].strip()
        facts_ops.append({
            'name': op['name'],
            'after': op['after'],
            'mode': op['mode'],
            'minutes': op['minutes'],
            'setpoint_c': op['setpoint_c'],
            'tolerance_c': op['tolerance_c'],
        })
    assert 3 <= len(facts_ops) <= 6
    facts = {
        'work_order_no': wo,
        'lot_id': lot,
        'wafer_count': wafer_count,
        'operations': facts_ops,
    }
    assert wo.strip() and lot.strip()
    return {
        'id': 'v-1410-' + str(n).zfill(2),
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def id_ok(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def fold_input(text):
    return ' '.join(text.lower().split())


def norm_wording(text):
    out = []
    in_digits = False
    in_space = False
    for ch in text:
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


def main(argv=None):
    audit_configs()
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args(argv)
    if args.per_task < 1:
        sys.stderr.write('per-task must be positive' + NL)
        sys.exit(2)
    rows = [make_row(args.seed, n) for n in range(args.per_task)]
    seen_ids = set()
    seen_fold = set()
    counts = {}
    modes = set()
    for row in rows:
        assert id_ok(row['id'])
        assert row['id'] not in seen_ids
        seen_ids.add(row['id'])
        assert 'expected' not in row
        assert set(row) == {'id', 'sample_no', 'input', 'facts'}
        folded = fold_input(row['input'])
        assert folded not in seen_fold
        seen_fold.add(folded)
        norm = norm_wording(row['input'])
        counts[norm] = counts.get(norm, 0) + 1
        assert row['sample_no'] == SAMPLE_NO
        for op in row['facts']['operations']:
            modes.add(op['mode'])
    assert 'per_wafer' in modes and 'batch' in modes
    for count in counts.values():
        assert count * 2 <= len(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True, allow_nan=False) + NL)


if __name__ == '__main__':
    main()
