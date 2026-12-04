#!/usr/bin/env python3
"""Blind validation cases for statistician data-prep task 8957."""

import argparse
import hashlib
import json

REGIONS = ('east', 'north', 'south', 'west')
CUES = {
    'east': ('East', 'east', 'EAST'),
    'north': ('North', 'north', 'NORTH'),
    'south': ('South', 'south', 'SOUTH'),
    'west': ('West', 'west', 'WEST'),
}
PREFIXES = (
    'BR', 'CT', 'DL', 'FN', 'GV', 'HK', 'JM', 'LQ', 'PW', 'RT',
    'SC', 'VN', 'WK', 'YX', 'MC', 'PF', 'ZB', 'KC',
)
K_FOR = (2, 3, 4, 2, 3, 4, 2, 3, 4, 3)
COMMA_FOR = (False, False, False, True, True, False, False, False, False, True)
POP_STYLE = (0, 2, 1, 0, 1, 3, 0, 2, 1, 0)
REC_STYLE = (1, 0, 2, 1, 2, 3, 2, 1, 0, 2)
META = (
    ('Harborline Commute Study', 'commute_min', 'minutes spent getting to work', 'commute_raw.txt'),
    ('Redcedar Attendance Roster', 'days_absent', 'school days missed', 'absent_raw.dat'),
    ('Kiln Hours Pilot', 'kiln_hrs', 'hours the kiln ran', 'kiln_extract.txt'),
    ('Plaza Shopper Counts', 'shop_trips', 'shopping trips in the month', 'plaza_book.xlsx'),
    ('Lantern Route Tallies', 'boardings', 'riders boarding on the surveyed run', 'board_raw.csv'),
    ('Orchard Crate Count', 'crate_n', 'crates picked on the plot', 'crates_raw.txt'),
    ('Copper Mill Overtime', 'ot_weeks', 'overtime weeks in the year', 'ot_archive.txt'),
    ('Library Door Count', 'door_n', 'entries recorded at the door', 'door_shift.txt'),
    ('Well Depth Cards', 'depth_m', 'depth readings in whole meters', 'wells.pipe'),
    ('Market Stall Register', 'stall_code', 'fee-schedule code on the stall card', 'stalls_form.txt'),
)
LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
NL = chr(10)


def next_draw(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest, 'big'), n + 1


def shuffle(seed, n, items):
    xs = list(items)
    i = len(xs) - 1
    while i > 0:
        draw, n = next_draw(seed, n)
        j = draw % (i + 1)
        xs[i], xs[j] = xs[j], xs[i]
        i -= 1
    return xs, n


def fmt(num, commas):
    if commas and abs(num) >= 1000:
        return format(num, ',')
    return str(num)


def cue_of(region, style, slot):
    if style == 3:
        return CUES[region][slot % 3]
    return CUES[region][style]


def take_valid(seed, n, vmin, vmax, missing, used):
    opts = [v for v in range(vmin, vmax + 1) if v != missing and v not in used]
    if not opts:
        for v in range(vmin, vmax + 1):
            if v != missing:
                return v, n
        return vmin, n
    draw, n = next_draw(seed, n)
    choice = opts[draw % len(opts)]
    used.add(choice)
    return choice, n


def take_ids(seed, n, prefix, count):
    ids = []
    seen = set()
    spins = 0
    while len(ids) < count:
        draw, n = next_draw(seed, n)
        serial = 100 + (draw % 800)
        spins += 1
        if serial in seen:
            if spins < 80:
                continue
            serial = 100
            while serial in seen:
                serial += 1
        seen.add(serial)
        ids.append(prefix + '-' + str(serial))
    return ids, n


def numbers_for(seed, n, template):
    draw, n = next_draw(seed, n)
    if template == 0:
        vmin = 0
        vmax = 24 + (draw % 32)
        draw, n = next_draw(seed, n)
        missing = -(2 + (draw % 14))
        draw, n = next_draw(seed, n)
        fill = 1 + (draw % (vmax - 1))
        high = vmax + 1
    elif template == 1:
        vmin = draw % 6
        draw, n = next_draw(seed, n)
        vmax = 20 + (draw % 21)
        missing = 999
        draw, n = next_draw(seed, n)
        fill = vmin + (draw % (vmax - vmin + 1))
        draw, n = next_draw(seed, n)
        high = vmax + 7 + (draw % 20)
    elif template == 2:
        vmin = draw % 11
        draw, n = next_draw(seed, n)
        vmax = vmin + 20 + (draw % 21)
        draw, n = next_draw(seed, n)
        fill = vmin + (draw % (vmax - vmin + 1))
        candidates = [v for v in range(vmin + 1, vmax) if v != fill]
        draw, n = next_draw(seed, n)
        missing = candidates[draw % len(candidates)]
        draw, n = next_draw(seed, n)
        high = vmax + 7 + (draw % 20)
    elif template == 3:
        vmin = 1 + (draw % 8)
        draw, n = next_draw(seed, n)
        vmax = vmin + 18 + (draw % 19)
        missing = vmin
        fill = vmax
        high = vmax + 1
    elif template == 4:
        vmin = draw % 7
        draw, n = next_draw(seed, n)
        vmax = vmin + 18 + (draw % 19)
        missing = vmax
        fill = vmin
        high = vmax + 1
    elif template == 5:
        vmin = draw % 9
        draw, n = next_draw(seed, n)
        vmax = vmin + 16 + (draw % 25)
        draw, n = next_draw(seed, n)
        missing = -(3 + (draw % 16))
        draw, n = next_draw(seed, n)
        fill = vmin + (draw % (vmax - vmin + 1))
        draw, n = next_draw(seed, n)
        high = vmax + 7 + (draw % 20)
    elif template == 6:
        vmin = draw % 5
        draw, n = next_draw(seed, n)
        vmax = vmin + 25 + (draw % 21)
        missing = 99
        draw, n = next_draw(seed, n)
        fill = (vmin + 1) + (draw % (vmax - vmin - 1))
        high = vmax + 1
    elif template == 7:
        vmin = 1 + (draw % 9)
        draw, n = next_draw(seed, n)
        vmax = vmin + 15 + (draw % 16)
        draw, n = next_draw(seed, n)
        missing = (vmin + 1) + (draw % (vmax - vmin - 1))
        fill = vmax
        draw, n = next_draw(seed, n)
        high = vmax + 7 + (draw % 20)
    elif template == 8:
        vmin = draw % 6
        draw, n = next_draw(seed, n)
        vmax = vmin + 20 + (draw % 21)
        draw, n = next_draw(seed, n)
        missing = -(6 + (draw % 14))
        draw, n = next_draw(seed, n)
        fill = vmin + (draw % (vmax - vmin + 1))
        high = vmax + 1
    else:
        vmin = draw % 4
        draw, n = next_draw(seed, n)
        vmax = vmin + 30 + (draw % 21)
        draw, n = next_draw(seed, n)
        missing = -(1 + (draw % 9))
        draw, n = next_draw(seed, n)
        fill = vmin + (draw % (vmax - vmin + 1))
        draw, n = next_draw(seed, n)
        high = vmax + 7 + (draw % 20)
    low = vmin - 1
    if low == missing:
        low = vmin - 2
    if high == missing:
        high = high + 3
    return n, vmin, vmax, missing, fill, high, low


def pop_line(template, cue, pop, commas):
    shown = fmt(pop, commas)
    if template == 1 or template == 7:
        return cue + ' = ' + shown
    if template == 2:
        return shown + '  ' + cue
    if template == 5:
        return shown + '  ' + cue
    if template == 8:
        return 'area ' + cue + '    headcount ' + shown
    if template == 9:
        return shown + '  ' + cue
    if template == 3 or template == 4:
        return cue + '    ' + shown
    return cue + '  ' + shown


def rec_line(template, cue, val, rid):
    shown = fmt(val, False)
    if template == 0:
        return cue + '  ' + shown + '  ' + rid
    if template == 1:
        return shown + ' :: ' + cue + ' :: ' + rid
    if template == 2:
        return shown + '  ' + rid + '  ' + cue
    if template == 3:
        return shown + ', ' + rid + ', ' + cue
    if template == 4:
        return cue + ' | ' + rid + ' | ' + shown
    if template == 5:
        return rid + ', ' + shown + ', ' + cue
    if template == 6:
        return rid + ' ~ ' + cue + ' ~ ' + shown
    if template == 7:
        return rid + ' / ' + shown + ' / ' + cue
    if template == 8:
        return cue + ' | ' + shown + ' | ' + rid
    return shown + '    ' + rid + '    ' + cue


def render(template, d):
    if template == 0:
        parts = [
            'Processing jacket',
            'Office copy for ' + d['study'],
            'Raw file ' + d['fname'] + ' is still in the order the forms were keyed. Repeated case identifiers are a second entry of the same form. Desk tag ' + d['batch'] + '.',
            '',
            'Edit specifications for ' + d['variable'],
            'The measure is ' + d['label'] + '.',
            'Accepted codes start at ' + d['vmin'],
            'Accepted codes stop at ' + d['vmax'],
            'Key used when the item was left blank: ' + d['miss'],
            'During adjustment, overwrite that key with ' + d['fill'],
            '',
            'Sampling frame totals for weighting',
            d['pops'],
            '',
            'Receipt listing',
            'area  reading  case',
            d['recs'],
        ]
    elif template == 1:
        parts = [
            'Transmittal',
            'Packet ' + d['batch'],
            'Subject line: raw ' + d['variable'] + ' extract for ' + d['study'],
            'The extract below was pulled straight from the entry system. A second pass re-keyed some cases, so the same case id can show up more than once. Nothing in the extract has been screened.',
            '',
            'Begin extract',
            'reading :: stratum :: case',
            d['recs'],
            'End extract',
            '',
            'Codebook slip stapled behind the extract',
            'Variable name ' + d['variable'],
            'It records ' + d['label'] + '.',
            'Highest code still treated as a real answer: ' + d['vmax'],
            'Lowest code still treated as a real answer: ' + d['vmin'],
            'Stand-in used when a no-answer code is adjusted: ' + d['fill'],
            'No-answer code printed in the instrument: ' + d['miss'],
            '',
            'Population counts the weighting step uses',
            d['pops'],
            'Source file name on the slip: ' + d['fname'],
        ]
    elif template == 2:
        parts = [
            'File layout card',
            'Project ' + d['study'],
            'Dataset ' + d['fname'],
            'Card set ' + d['batch'],
            'Each line image is one keyed case. The card order is the order of receipt, not case-id order.',
            '',
            'Field A is the reading.',
            'Field B is the case identifier.',
            'Field C is the stratum word copied off the frame.',
            'The reading belongs to ' + d['variable'] + ' (' + d['label'] + ').',
            '',
            'Line image',
            d['recs'],
            '',
            'Range check for ' + d['variable'] + ' uses a floor of ' + d['vmin'] + ' and a ceiling of ' + d['vmax'] + '.',
            'Skipped answers carry the code ' + d['miss'] + ', and that code is classified before the range check.',
            'The adjustment value that replaces a skip is ' + d['fill'] + '.',
            '',
            'Populations the weight is built from, printed on the back of the card',
            d['pops'],
        ]
    elif template == 3:
        parts = [
            'Workbook dump, three blocks',
            'File ' + d['fname'],
            'Study ' + d['study'],
            'Export tag ' + d['batch'],
            'Block order follows the workbook tabs. The raw tab is an export, still unsorted, with repeat case ids left in place.',
            '',
            'Block frame',
            'People counts used when weighting',
            'area    people',
            d['pops'],
            '',
            'Block raw',
            'answer, case, area',
            d['recs'],
            '',
            'Block notes',
            'Item ' + d['variable'] + ' (' + d['label'] + ')',
            'Upper valid code ' + d['vmax'],
            'Lower valid code ' + d['vmin'],
            'Code stored for a blank item ' + d['miss'],
            'Code substituted for a blank item ' + d['fill'],
        ]
    elif template == 4:
        parts = [
            'Interviewer batch cover sheet',
            'Batch ' + d['batch'],
            'Study name ' + d['study'],
            'Question ' + d['variable'] + ' records ' + d['label'] + '.',
            'The listing file is ' + d['fname'] + '. Rows sit in batch order, and a case that was keyed twice was left on two lines.',
            '',
            'Blank items on this batch were coded ' + d['miss'] + '.',
            'The shop manual says to put ' + d['fill'] + ' in for each of those when the file is adjusted.',
            'Answers below ' + d['vmin'] + ' or above ' + d['vmax'] + ' sit outside the printed scale.',
            '',
            'Batch lines, stratum first',
            'stratum | case | answer',
            d['recs'],
            '',
            'Weighting frame printed on the cover',
            d['pops'],
        ]
    elif template == 5:
        parts = [
            'Notebook page',
            d['study'],
            'Variable under the grid: ' + d['variable'],
            'Page tag ' + d['batch'],
            'The variable counts ' + d['label'] + '. The grid was copied from the unedited file ' + d['fname'] + ', duplicates and all, before any cleaning.',
            '',
            'Design-report headcounts that feed the weights',
            d['pops'],
            '',
            'Unedited grid',
            'case, reading, stratum',
            d['recs'],
            '',
            'Scale note at the foot of the page',
            'Floor ' + d['vmin'],
            'Cap ' + d['vmax'],
            'Reserved no-answer code ' + d['miss'],
            'Figure used to fill a reserved code ' + d['fill'],
        ]
    elif template == 6:
        parts = [
            'Archive folder note',
            'Folder ' + d['fname'],
            'Lot ' + d['batch'],
            'Contents are the unedited microdata for ' + d['study'] + ' plus the one-page codebook. Case ids are not unique in the file; a repeat means the form was entered again.',
            '',
            'Codebook',
            'Measure ' + d['variable'],
            'Label ' + d['label'],
            'Minimum valid ' + d['vmin'],
            'Maximum valid ' + d['vmax'],
            'Missing-data code ' + d['miss'],
            'Replacement under the adjustment rule ' + d['fill'],
            '',
            'Frame totals for the weights',
            d['pops'],
            '',
            'Microdata, receipt order',
            'case ~ stratum ~ reading',
            d['recs'],
        ]
    elif template == 7:
        parts = [
            'Shift log, coding unit',
            'Shift tag ' + d['batch'],
            'Job ' + d['study'],
            'Tray file ' + d['fname'],
            'The coder left the cases in tray order and flagged nothing. Item ' + d['variable'] + ' counts ' + d['label'] + '.',
            '',
            'Tray grid',
            'case / reading / stratum',
            d['recs'],
            '',
            'Manual page',
            'A blank is punched as ' + d['miss'] + '.',
            'The adjustment clerk later punches ' + d['fill'] + ' over each blank.',
            'Valid punches run from ' + d['vmin'] + ' up to ' + d['vmax'] + '.',
            '',
            'Population totals the weights are built from',
            d['pops'],
        ]
    elif template == 8:
        parts = [
            'Data dictionary excerpt',
            'Project ' + d['study'],
            'File ' + d['fname'] + ' uses a pipe between fields.',
            'Dictionary id ' + d['batch'],
            'Field order in the file is stratum, then the raw ' + d['variable'] + ' reading, then the case id. ' + d['variable'] + ' is ' + d['label'] + '.',
            '',
            'Valid readings run from ' + d['vmin'] + ' through ' + d['vmax'] + '.',
            'The token ' + d['miss'] + ' means the respondent gave no answer, and it is read before the range is applied.',
            'Adjustment inserts ' + d['fill'] + ' where that token stands.',
            '',
            'Frame headcounts used for weights',
            d['pops'],
            '',
            'Pipe file',
            d['recs'],
        ]
    else:
        parts = [
            'Paper form transcription',
            'Form header ' + d['study'],
            'Control ' + d['batch'],
            'Item boxed on the form: ' + d['variable'] + ' (' + d['label'] + ').',
            'The grid was typed from the paper stack in stack order. File name written on the folder is ' + d['fname'] + '. Some forms were typed twice.',
            '',
            'Right margin of the form, printed rather than keyed',
            'Smallest bubble ' + d['vmin'],
            'Largest bubble ' + d['vmax'],
            'Bubble for no answer ' + d['miss'],
            'Office adjustment writes ' + d['fill'] + ' over a no-answer bubble.',
            '',
            'Left margin stamp, the headcount the weight refers to',
            d['pops'],
            '',
            'Body grid',
            'raw    case    stratum',
            d['recs'],
        ]
    return NL.join(parts)


def build(seed, n, template):
    k = K_FOR[template]
    regions, n = shuffle(seed, n, REGIONS)
    regions = regions[:k]
    draw, n = next_draw(seed, n)
    prefix = PREFIXES[draw % len(PREFIXES)]
    batch_chars = []
    for _ in range(2):
        draw, n = next_draw(seed, n)
        batch_chars.append(LETTERS[draw % len(LETTERS)])
    batch = ''.join(batch_chars)
    n, vmin, vmax, missing, fill, high, low = numbers_for(seed, n, template)
    used = set()
    ok1, n = take_valid(seed, n, vmin, vmax, missing, used)
    ok2, n = take_valid(seed, n, vmin, vmax, missing, used)
    alt, n = take_valid(seed, n, vmin, vmax, missing, used)
    bound = None
    for edge in (vmax, vmin):
        if edge != missing and edge not in used:
            bound = edge
            used.add(edge)
            break
    if bound is None:
        bound, n = take_valid(seed, n, vmin, vmax, missing, used)
    ids, n = take_ids(seed, n, prefix, 8)
    r0 = regions[0]
    r1 = regions[1]
    r2 = regions[2 % k]
    r3 = regions[3 % k]
    if template == 0:
        recs = [
            (ids[0], r0, ok1),
            (ids[1], r1, missing),
            (ids[2], r0, high),
            (ids[3], r1, bound),
            (ids[0], r0, ok1),
            (ids[4], r1, ok2),
            (ids[5], r0, low),
        ]
    elif template == 1:
        recs = [
            (ids[0], r0, ok1),
            (ids[2], r1, high),
            (ids[0], r0, alt),
            (ids[1], r2, missing),
            (ids[3], r1, bound),
            (ids[4], r2, ok2),
            (ids[5], r0, low),
        ]
    elif template == 2:
        recs = [
            (ids[0], r0, ok1),
            (ids[1], r1, high),
            (ids[0], r0, missing),
            (ids[2], r2, bound),
            (ids[0], r0, ok1),
            (ids[3], r3, ok2),
            (ids[4], r1, low),
        ]
    elif template == 3:
        recs = [
            (ids[0], r0, ok1),
            (ids[1], r1, high),
            (ids[2], r0, ok2),
            (ids[0], r0, alt),
            (ids[3], r1, missing),
            (ids[4], r0, bound),
            (ids[5], r1, low),
        ]
    elif template == 4:
        recs = [
            (ids[0], r1, ok1),
            (ids[1], r0, missing),
            (ids[2], r2, low),
            (ids[0], r1, ok1),
            (ids[3], r2, bound),
            (ids[4], r0, ok2),
            (ids[5], r1, high),
        ]
    elif template == 5:
        recs = [
            (ids[0], r0, missing),
            (ids[1], r1, ok1),
            (ids[2], r2, high),
            (ids[0], r0, ok2),
            (ids[3], r3, bound),
            (ids[4], r1, low),
        ]
    elif template == 6:
        recs = [
            (ids[0], r0, ok1),
            (ids[1], r1, missing),
            (ids[0], r1, ok1),
            (ids[2], r0, high),
            (ids[3], r1, low),
            (ids[4], r0, bound),
        ]
    elif template == 7:
        recs = [
            (ids[0], r0, missing),
            (ids[1], r1, ok1),
            (ids[2], r2, missing),
            (ids[1], r1, alt),
            (ids[3], r0, high),
            (ids[4], r2, bound),
            (ids[5], r1, low),
        ]
    elif template == 8:
        recs = [
            (ids[0], r2, fill),
            (ids[1], r0, missing),
            (ids[2], r1, high),
            (ids[0], r2, fill),
            (ids[3], r3, bound),
            (ids[4], r0, low),
            (ids[5], r1, ok2),
        ]
    else:
        recs = [
            (ids[0], r0, ok1),
            (ids[0], r0, alt),
            (ids[0], r0, missing),
            (ids[1], r1, high),
            (ids[2], r2, low),
            (ids[3], r1, bound),
            (ids[4], r2, ok2),
        ]
    present = {val for _, _, val in recs if vmin <= val <= vmax and val != missing}
    extra = 6
    if vmin != missing and vmin not in present:
        recs.append((ids[extra], regions[0], vmin))
        present.add(vmin)
        extra += 1
    if vmax != missing and vmax not in present:
        recs.append((ids[extra], regions[-1], vmax))
    pops = []
    seen_pop = set()
    guard = 0
    while len(pops) < len(regions):
        draw, n = next_draw(seed, n)
        pop = 5000 + (draw % 240000)
        guard += 1
        if pop in seen_pop:
            if guard < 40:
                continue
            pop = 5000 + len(pops)
            while pop in seen_pop:
                pop += 1
        seen_pop.add(pop)
        pops.append(pop)
    study, variable, label, fname = META[template]
    commas = COMMA_FOR[template]
    pop_lines = []
    for i, (reg, pop) in enumerate(zip(regions, pops)):
        cue = cue_of(reg, POP_STYLE[template], i)
        pop_lines.append(pop_line(template, cue, pop, commas))
    rec_lines = []
    for i, (rid, reg, val) in enumerate(recs):
        cue = cue_of(reg, REC_STYLE[template], i)
        rec_lines.append(rec_line(template, cue, val, rid))
    packet = {
        'study': study,
        'variable': variable,
        'label': label,
        'fname': fname,
        'batch': batch,
        'vmin': fmt(vmin, False),
        'vmax': fmt(vmax, False),
        'miss': fmt(missing, False),
        'fill': fmt(fill, False),
        'pops': NL.join(pop_lines),
        'recs': NL.join(rec_lines),
    }
    text = render(template, packet)
    facts = {
        'valid_min': vmin,
        'valid_max': vmax,
        'missing_code': missing,
        'fill_value': fill,
        'populations': [
            {'region': reg, 'population': pop}
            for reg, pop in zip(regions, pops)
        ],
        'records': [
            {'record_id': rid, 'region': reg, 'value': val}
            for rid, reg, val in recs
        ],
    }
    return text, facts, n


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    seed = args.seed
    n = 0
    order, n = shuffle(seed, n, range(10))
    for i in range(args.per_task):
        text, facts, n = build(seed, n, order[i % 10])
        row = {
            'id': 'v-t274-' + str(i).zfill(2),
            'sample_no': 274,
            'input': text,
            'facts': facts,
        }
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
