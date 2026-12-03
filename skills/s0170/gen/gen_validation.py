import argparse
import hashlib
import json
import sys

SAMPLE_NO = 170

PERIODS = (
    'Q1 2026',
    'Q2 2026',
    'Q3 2025',
    'Q4 2025',
    'FY2026 Q1',
    'FY2026 Q2',
    'FY2025 Q4',
    'FY2027 Q3',
    'March 2026',
    'April 2026',
    'May 2026',
    'June 2026',
    'July 2025',
    'August 2025',
    'H1 2026',
    'H2 2025',
    'Plan year 2026',
    'Plan year 2027',
    'Spring 2026',
    'Autumn 2025',
    'YTD June 2026',
    'YTD March 2025',
    'Close of 2025',
    'Opening of 2026',
)

ADJS = (
    'North', 'South', 'East', 'West', 'Upper', 'Lower',
    'Inner', 'Outer', 'Civic', 'Rural', 'Early', 'Late',
)
THINGS = (
    'warehouse failover drill',
    'seating readiness',
    'payroll bridge window',
    'radio cache refresh',
    'generator fuel reserve',
    'badge desk coverage',
    'call tree exercise',
    'records vault relocation',
    'satellite phone pool',
    'cold site seating map',
    'vendor bridge roster',
    'mail room reroute',
    'clinic backup power',
    'dock crane spare',
    'night shift roster',
    'fiber handoff test',
    'well water reserve',
    'shuttle route spare',
    'archive tape rotation',
    'lobby guard overlap',
    'cafeteria warming line',
    'pharmacy lockbox move',
    'bus yard lighting',
    'pier gate staffing',
    'roof drain inspection',
    'key cabinet audit',
    'snow route spare',
    'elevator entrapment drill',
    'aisle clearance walk',
    'customer window hours',
    'courier swap window',
    'boiler watch bill',
    'parking shuttle hold',
    'lab freezer alarm',
    'ticket booth reroute',
    'studio generator test',
)
EXTRAS = ('lane', 'desk', 'crew', 'shift', 'post', 'unit', 'cell', 'wing')

SITES = (
    'South campus',
    'River annex',
    'Hill warehouse',
    'Depot yard',
    'Civic hall',
    'Mill office',
    'Plain garage',
    'Market loft',
    'Cedar wing',
    'Stone gate',
)
OWNERS = (
    'duty officer',
    'program clerk',
    'shift lead',
    'records clerk',
    'floor warden',
    'desk captain',
)
SOURCES = {
    'operational': 'exercise log',
    'financial': 'ledger line',
    'accomplishment': 'plan tracker',
}

CUES = {
    'operational': ('uptime', 'throughput', 'cycle time', 'backlog', 'service level'),
    'financial': ('revenue', 'cost', 'margin', 'budget', 'spend'),
    'accomplishment': ('completed', 'launched', 'certified', 'delivered'),
}
LOWER = {'cycle time', 'backlog', 'cost', 'spend', 'budget'}
MONEY = {'revenue', 'cost', 'spend', 'budget', 'margin'}
CHROME = {1, 2, 3, 4, 2025, 2026, 2027}

PATTERNS = (
    (('operational', 'met'),),
    (('financial', 'exceeded'),),
    (('accomplishment', 'missed'),),
    (('operational', 'exceeded'), ('financial', 'missed')),
    (('accomplishment', 'met'), ('operational', 'missed'), ('financial', 'exceeded')),
    (('financial', 'met'), ('accomplishment', 'exceeded')),
    (('operational', 'missed'), ('accomplishment', 'met'), ('financial', 'missed'), ('operational', 'exceeded')),
    (('accomplishment', 'exceeded'), ('financial', 'met')),
    (('operational', 'met'), ('financial', 'exceeded'), ('accomplishment', 'missed')),
    (('financial', 'missed'), ('operational', 'met'), ('accomplishment', 'exceeded'), ('financial', 'met'), ('operational', 'missed')),
)
NOUNS = (
    'objectives',
    'goals',
    'plans',
    'goals',
    'plans',
    'objectives',
    'objectives, goals, and plans',
    'plans',
    'objectives',
    'goals',
)


def token_u32(seed, n):
    raw = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    return int.from_bytes(raw[:4], 'big')


def clean(n):
    if isinstance(n, bool):
        raise RuntimeError('bool is not a figure')
    if isinstance(n, int):
        return n
    n = round(float(n), 1)
    if n.is_integer():
        return int(n)
    return n


def add(n, delta):
    if isinstance(n, int) and isinstance(delta, int):
        return n + delta
    return clean(float(n) + float(delta))


def dir_ok(target, actual, status, higher):
    if status == 'met':
        return actual == target
    if status == 'exceeded':
        return actual > target if higher else actual < target
    return actual < target if higher else actual > target


def place(target, actual, status, higher, used):
    target, actual = clean(target), clean(actual)
    if status == 'met':
        actual = target
    if actual == 0 and status != 'met':
        for k in range(80):
            t = target + k if isinstance(target, int) else clean(float(target) + k)
            if t in CHROME or t in used or t == 0:
                continue
            if not dir_ok(t, 0, status, higher):
                continue
            used.add(t)
            used.add(0)
            return t, 0
        raise RuntimeError('could not place a zero figure')
    for k in range(80):
        t = target + k if isinstance(target, int) else clean(float(target) + k)
        a = actual + k if isinstance(actual, int) else clean(float(actual) + k)
        if status == 'met':
            a = t
        if t in CHROME or a in CHROME or t in used:
            continue
        if a in used and a != t:
            continue
        if not dir_ok(t, a, status, higher):
            continue
        used.add(t)
        used.add(a)
        return t, a
    raise RuntimeError('could not place figures')


def fmt(n, mode):
    neg = n < 0
    mag = -n if neg else n
    whole = isinstance(n, int) or (isinstance(n, float) and float(n).is_integer())
    if whole:
        mag_i = int(mag)
        if mode == 'usd':
            body = f'{mag_i:,}'
            return ('$-' + body) if neg else ('$' + body)
        if mode == 'comma' and mag_i >= 1000:
            body = f'{mag_i:,}'
        else:
            body = str(mag_i)
    else:
        if mode == 'usd':
            body = f'{mag:,.1f}'
            return ('$-' + body) if neg else ('$' + body)
        if mode == 'comma' and mag >= 1000:
            body = f'{mag:,.1f}'
        else:
            body = f'{mag:.1f}'
    return ('-' + body) if neg else body


def mode_for(cue, n, seed, tag):
    if not isinstance(n, int) or n < 0:
        if isinstance(n, float) and n > 1000 and cue in MONEY:
            return ('usd', 'comma', 'plain')[token_u32(seed, tag) % 3]
        if isinstance(n, float) and n > 1000:
            return ('comma', 'plain')[token_u32(seed, tag) % 2]
        return 'plain'
    mag = abs(n)
    if cue in MONEY and mag >= 1000:
        return ('usd', 'comma', 'plain')[token_u32(seed, tag) % 3]
    if mag >= 1000:
        return ('comma', 'plain')[token_u32(seed, tag) % 2]
    return 'plain'


def phrase_for(status, higher, seed, tag):
    if status == 'met':
        options = ('met target', 'on target')
    elif status == 'exceeded':
        options = ('exceeded', 'above target') if higher else ('exceeded',)
    elif higher:
        options = ('missed', 'below target', 'short of')
    else:
        options = ('missed',)
    return options[token_u32(seed, tag) % len(options)]


def make_name(k):
    span = len(ADJS) * len(THINGS)
    cycle = k // span
    slot = k % span
    name = ADJS[slot % len(ADJS)] + ' ' + THINGS[slot // len(ADJS)]
    if cycle:
        name = name + ' ' + EXTRAS[(cycle - 1) % len(EXTRAS)]
    return name


def pick_cue(seed, cat, idx, edge):
    if edge == 'neg':
        return 'margin'
    opts = CUES[cat]
    shift = token_u32(seed, 'cue-' + cat) % len(opts)
    return opts[(idx + shift) % len(opts)]


def edge_for(row_i, obj_i):
    slot = row_i % 10
    if slot == 2 and obj_i == 0:
        return 'zero'
    if slot == 9 and obj_i == 0:
        return 'neg'
    if slot == 4 and obj_i == 2:
        return 'decimal'
    return 'plain'


def base_values(seed, tag, cue, status, edge):
    higher = cue not in LOWER
    roll = token_u32(seed, tag)
    if edge == 'neg':
        target = -(2 + roll % 6)
        delta = 1 + token_u32(seed, tag + 'd') % 4
        if status == 'met':
            actual = target
        elif status == 'exceeded':
            actual = target + delta
        else:
            actual = target - delta
        return target, actual, higher
    if edge == 'zero' and ((status == 'missed' and higher) or (status == 'exceeded' and not higher)):
        return 10 + roll % 21, 0, higher
    if cue in ('uptime', 'service level'):
        halves = 180 + roll % 20
        target = halves // 2 if halves % 2 == 0 else halves // 2 + 0.5
        delta = clean((1 + token_u32(seed, tag + 'd') % 4) / 2)
    elif cue in MONEY:
        target = (20 + roll % 150) * 500
        delta = (1 + token_u32(seed, tag + 'd') % 12) * 500
        if edge == 'decimal':
            target = target + 0.5
    else:
        target = 10 + roll % 61
        delta = 1 + token_u32(seed, tag + 'd') % 8
        if edge == 'decimal':
            target = clean(float(target) + 0.5)
    if status == 'met':
        actual = target
    elif status == 'exceeded':
        actual = add(target, delta) if higher else add(target, -delta)
    else:
        actual = add(target, -delta) if higher else add(target, delta)
    return clean(target), clean(actual), higher


def purpose(cats, noun):
    labels = {
        'operational': 'operational results',
        'financial': 'financial performance',
        'accomplishment': 'accomplishments',
    }
    parts = [labels[cat] for cat in ('operational', 'financial', 'accomplishment') if cat in cats]
    if len(parts) == 1:
        body = parts[0]
    elif len(parts) == 2:
        body = parts[0] + ' and ' + parts[1]
    else:
        body = parts[0] + ', ' + parts[1] + ', and ' + parts[2]
    return (
        'Use these source papers to prepare a report summarizing '
        + body
        + ' of the specified '
        + noun
        + '.'
    )


def q(text):
    mark = chr(34)
    return mark + str(text).replace(mark, mark + mark) + mark


def render_0(period, objs, aim, folio):
    lines = [
        'HARBOR AND PINE MUTUAL',
        'Office of Business Continuity',
        'Steering docket source papers',
        'Folio ' + folio,
        '',
        aim,
        '',
        'Record header',
        'Reporting period: ' + period,
        '',
        'The register below is the source of record. Each row is unsummarized.',
        'Alternate site: none on file.',
        '',
    ]
    for ob in objs:
        lines.append(
            'Register row for '
            + ob['name']
            + ' at '
            + ob['site']
            + ' lists measure family '
            + ob['cue']
            + ', goal figure '
            + ob['goal_txt']
            + ', posted figure '
            + ob['posted_txt']
            + ', reviewer mark '
            + ob['phrase']
            + ', owner '
            + ob['owner']
            + ', source '
            + ob['source']
        )
    lines.extend([
        '',
        'Distribution: steering clerk and duty officer',
        'Classification: internal working papers',
        'Ink note: rows checked against the exercise log, not against a slide.',
    ])
    return '\n'.join(lines)


def render_1(period, objs, aim, folio):
    lines = [
        'LARCH STREET CLINICS',
        'Continuity finance workpapers',
        'Ledger extract for the close meeting',
        'Folio ' + folio,
        '',
        aim,
        '',
        'Lines below were copied from the paper ledger. No narrative rollup is included.',
        '',
    ]
    for ob in objs:
        lines.append(
            'Booked reading '
            + ob['posted_txt']
            + ' sits on the '
            + ob['site']
            + ' line titled '
            + ob['name']
            + '. Measure family '
            + ob['cue']
            + '. Reviewer mark '
            + ob['phrase']
            + '. The authorized aim on that line reads '
            + ob['goal_txt']
            + '. Owner '
            + ob['owner']
            + '. Source '
            + ob['source']
            + '.'
        )
    lines.extend([
        '',
        'Sheet foot',
        'Record header period label: ' + period,
        'Tick marks beside the binding were not transcribed.',
    ])
    return '\n'.join(lines)


def render_2(period, objs, aim, folio):
    lines = [
        'RED CLAY WAREHOUSING',
        'Continuity program plan file',
        'Folio ' + folio,
        '',
        aim,
        '',
        'Cover stamp period: ' + period,
        '',
    ]
    for ob in objs:
        lines.append('Plan block')
        lines.append('Title: ' + ob['name'])
        lines.append(
            'The measure family printed on this plan block is '
            + ob['cue']
            + '. Commitment '
            + ob['goal_txt']
            + '. Close tally '
            + ob['posted_txt']
            + '. The reviewer marked the block '
            + ob['phrase']
            + '. Location '
            + ob['site']
            + '. Owner '
            + ob['owner']
            + '. Source '
            + ob['source']
            + '.'
        )
        lines.append('')
    lines.append('End of plan file. A coffee ring covers an empty corner. Held for the program office.')
    return '\n'.join(lines)


def render_3(period, objs, aim, folio):
    lines = [
        'CEDAR MUNICIPAL UTILITY',
        'Business continuity objective export',
        'Folio ' + folio,
        '',
        aim,
        '',
        'Codebook: measure_family holds the indicator phrase, goal_figure and posted_figure hold the raw figures, reviewer_mark holds the call. This file is source material, not a finished summary.',
        'Record header: ' + period,
        '',
        'measure_family,plan_line,posted_figure,reviewer_mark,goal_figure,site,owner,source',
    ]
    for ob in objs:
        lines.append(','.join(q(part) for part in (
            ob['cue'], ob['name'], ob['posted_txt'], ob['phrase'],
            ob['goal_txt'], ob['site'], ob['owner'], ob['source'],
        )))
    lines.extend([
        '',
        'Export pulled after the nightly close.',
        'Alternate site: none on file.',
    ])
    return '\n'.join(lines)


def render_4(period, objs, aim, folio):
    lines = [
        'KILN AND COOPER CREDIT UNION',
        'Continuity work-order packet',
        'Folio ' + folio,
        '',
        aim,
        '',
        'Record header: ' + period,
        '',
        'Work orders stapled in entry order.',
        '',
    ]
    for ob in objs:
        lines.extend([
            'Work order',
            'Site ' + ob['site'],
            'Owner ' + ob['owner'],
            'Source ' + ob['source'],
            'Reviewer mark: ' + ob['phrase'],
            'Measure family: ' + ob['cue'],
            'Observed reading: ' + ob['posted_txt'],
            'Threshold: ' + ob['goal_txt'],
            'Work order title: ' + ob['name'],
            '',
        ])
    lines.append('Packet ends. Internal copy for the program clerk.')
    return '\n'.join(lines)


def render_5(period, objs, aim, folio):
    lines = [
        'MESA SCHOOL COOPERATIVE',
        'Continuity committee minutes, source appendix',
        'Folio ' + folio,
        '',
        aim,
        '',
        'The minutes record header is ' + period + '.',
        '',
    ]
    for ob in objs:
        lines.append(
            'Item title '
            + ob['name']
            + '. Clerk entered measure family '
            + ob['cue']
            + ' for '
            + ob['site']
            + '. Recorded tally '
            + ob['posted_txt']
            + ' and plan aim '
            + ob['goal_txt']
            + ' were copied from the tally sheet. The minutes record the reviewer mark as '
            + ob['phrase']
            + '. Owner '
            + ob['owner']
            + '. Source '
            + ob['source']
            + '.'
        )
    lines.extend([
        '',
        'Appendix ends. Minutes filed with figures left as entered, not rewritten.',
    ])
    return '\n'.join(lines)


def render_6(period, objs, aim, folio):
    lines = [
        'OAK BRIDGE LIBRARIES',
        'Operations log printout',
        'Folio ' + folio,
        '',
        aim,
        '',
        'RECORD HEADER ' + period,
        '',
        'Fan-fold paper, last sheet of the log.',
        '',
        'NAME / MEASURE / LOGGED / BENCH / MARK / SITE / OWNER / SOURCE',
    ]
    for ob in objs:
        lines.append(
            ob['name']
            + ' / '
            + ob['cue']
            + ' / '
            + ob['posted_txt']
            + ' / '
            + ob['goal_txt']
            + ' / '
            + ob['phrase']
            + ' / '
            + ob['site']
            + ' / '
            + ob['owner']
            + ' / '
            + ob['source']
        )
    lines.extend([
        '',
        'Printout foot: unsummarized log lines for the continuity office.',
    ])
    return '\n'.join(lines)


def render_7(period, objs, aim, folio):
    lines = [
        'FIELD AND LANTERN INSURANCE',
        'Interoffice letter',
        'Subject: source figures for the continuity report',
        'Folio ' + folio,
        '',
        aim,
        '',
        'Please work from the plan register that follows. Do not invent figures.',
        '',
    ]
    for ob in objs:
        lines.append(
            '- '
            + ob['name']
            + ' (site '
            + ob['site']
            + ', owner '
            + ob['owner']
            + ', source '
            + ob['source']
            + ') -- measure family '
            + ob['cue']
            + '; aim '
            + ob['goal_txt']
            + '; outcome '
            + ob['posted_txt']
            + '; reviewer mark '
            + ob['phrase']
        )
    lines.extend([
        '',
        'Record header: ' + period,
        'Letter copied to the program clerk only.',
    ])
    return '\n'.join(lines)


def render_8(period, objs, aim, folio):
    lines = [
        'BRIGHT HOLLOW FOODS',
        'Combined packet: program log and finance lines',
        'Folio ' + folio,
        '',
        aim,
        '',
        'Header period: ' + period,
        '',
        'Register pages clipped together with a paper fastener.',
        '',
    ]
    for ob in objs:
        lines.extend([
            'Entry',
            'A) Reviewer mark ' + ob['phrase'],
            'B) Title ' + ob['name'],
            'C) Allocation ' + ob['goal_txt'],
            'D) Measure family ' + ob['cue'],
            'E) Drawn total ' + ob['posted_txt'],
            'F) Site ' + ob['site'] + ' owner ' + ob['owner'] + ' source ' + ob['source'],
            '',
        ])
    lines.append('Packet note: entries stay in clip order for the preparer.')
    return '\n'.join(lines)


def render_9(period, objs, aim, folio):
    lines = [
        'NORTHLINE TRANSIT',
        'Recovery schedule for continuity plans',
        'Folio ' + folio,
        '',
        aim,
        '',
        'Schedule taped to the duty board and then transcribed here.',
        '',
    ]
    for ob in objs:
        lines.extend([
            'Schedule cell',
            'Window label ' + ob['name'],
            'Desk ' + ob['site'],
            'Measure family ' + ob['cue'],
            'Closing result ' + ob['posted_txt'],
            'Stated aim ' + ob['goal_txt'],
            'Call ' + ob['phrase'],
            'Watch ' + ob['owner'],
            'Source ' + ob['source'],
            '',
        ])
    lines.extend([
        'Foot of page',
        'Record header: ' + period,
        'Clerk note: cells are unsummarized.',
    ])
    return '\n'.join(lines)


RENDERERS = (
    render_0, render_1, render_2, render_3, render_4,
    render_5, render_6, render_7, render_8, render_9,
)


def build_rows(seed, count):
    cue_i = {'operational': 0, 'financial': 0, 'accomplishment': 0}
    name_i = token_u32(seed, 'names') % 300
    period_shift = token_u32(seed, 'period') % len(PERIODS)
    rows = []
    for i in range(count):
        pattern = PATTERNS[i % len(PATTERNS)]
        cats = {cat for cat, _status in pattern}
        aim = purpose(cats, NOUNS[i % len(NOUNS)])
        period = PERIODS[(i + period_shift) % len(PERIODS)]
        folio = 'ABCDEFGHJKLMNPQRSTUVWXYZ'[i % 24]
        used = set()
        objs = []
        for j, (cat, status) in enumerate(pattern):
            edge = edge_for(i, j)
            idx = cue_i[cat]
            cue = pick_cue(seed, cat, idx, edge)
            cue_i[cat] = idx + 1
            tag = f'row-{i}-obj-{j}'
            target, actual, higher = base_values(seed, tag, cue, status, edge)
            target, actual = place(target, actual, status, higher, used)
            goal_txt = fmt(target, mode_for(cue, target, seed, tag + 'mg'))
            posted_txt = fmt(actual, mode_for(cue, actual, seed, tag + 'mp'))
            objs.append({
                'name': make_name(name_i),
                'category': cat,
                'cue': cue,
                'target': target,
                'actual': actual,
                'status': status,
                'phrase': phrase_for(status, higher, seed, tag + 'ph'),
                'goal_txt': goal_txt,
                'posted_txt': posted_txt,
                'site': SITES[token_u32(seed, tag + 'site') % len(SITES)],
                'owner': OWNERS[token_u32(seed, tag + 'owner') % len(OWNERS)],
                'source': SOURCES[cat],
            })
            name_i += 1
        text = RENDERERS[i % 10](period, objs, aim, folio)
        facts = {
            'period': period,
            'objectives': [
                {
                    'name': ob['name'],
                    'category': ob['category'],
                    'target': ob['target'],
                    'actual': ob['actual'],
                    'status': ob['status'],
                }
                for ob in objs
            ],
        }
        rows.append({
            'id': f'v-t170-{i:02d}',
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for row in build_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + '\n')


if __name__ == '__main__':
    main()
