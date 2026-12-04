import argparse
import hashlib
import json
import sys
from datetime import date, timedelta

SAMPLE_NO = 218
NL = chr(10)

MARKS = (
    'Alden', 'Bramley', 'Corwin', 'Dunlow', 'Elston', 'Farrow', 'Gable', 'Heston',
    'Irwin', 'Jasper', 'Kelso', 'Linden', 'Marlow', 'Nesbit', 'Orton', 'Parnell',
    'Quimby', 'Redcliff', 'Sable', 'Tindal',
)
FACILITIES = (
    'Wharf Cold Storage', 'Transit Yard', 'Clinic Records Room', 'Civic Roof',
    'Library Stacks', 'Fleet Wash', 'Trailhead Shelter', 'Boiler House',
    'Pump Station', 'Loading Dock', 'Switchgear Room', 'Annex Wing',
)
WORKS = (
    'Fit Out', 'Signal Upgrade', 'Relocation', 'Replacement', 'Renewal',
    'Controls Job', 'Expansion', 'Interior Refit', 'Modernization', 'Conversion',
)
MILESTONE_NAMES = (
    'Kickoff approved', 'Permit issued', 'Foundation inspection passed',
    'Utility shutoff scheduled', 'Owner walkthrough held',
    'Substantial completion reached', 'Notice to proceed issued',
    'Design freeze confirmed', 'Commissioning started', 'Roof dried in',
    'Steel topped out', 'Power cutover done', 'Handover meeting held',
    'Controls turned over',
)
DELIVERABLE_NAMES = (
    'Floor plan drawings', 'Site survey report', 'Network design packet',
    'Training manual', 'Procurement log', 'Safety plan binder',
    'As-built package', 'Test results binder', 'Warranty register',
    'Staging layout sheets', 'Cable schedule booklet', 'Startup procedure pack',
    'Spare parts list', 'Closeout binder', 'Room data sheets',
)
KIND_CUES = {
    'milestone': ('Milestone', 'Gate', 'Checkpoint'),
    'deliverable': ('Deliverable', 'Work product', 'Document'),
}
COMPLETE_CUES = ('Complete', 'Completed', 'Accepted', 'Delivered', 'Signed off')
OPEN_CUES = ('In progress', 'Open', 'Underway')

SCENARIOS = (
    (14, (
        ('milestone', -30, 0, 'complete', 100, ''),
        ('deliverable', -6, 10, 'open', 40, 'blocked'),
        ('milestone', 5, 0, 'open', 50, ''),
        ('deliverable', 40, 0, 'open', 0, 'not_started'),
    )),
    (0, (
        ('deliverable', -10, -2, 'complete', 100, ''),
        ('milestone', 0, 0, 'open', 90, ''),
        ('milestone', 8, 3, 'open', 15, ''),
        ('deliverable', -1, 3, 'open', 70, ''),
    )),
    (7, (
        ('milestone', -20, 8, 'complete', 100, ''),
        ('deliverable', -5, -3, 'complete', 100, ''),
        ('deliverable', 2, 7, 'open', 15, 'blocked'),
        ('milestone', 30, 0, 'open', 0, 'not_started'),
    )),
    (21, (
        ('milestone', 3, 0, 'open', 100, 'pending'),
        ('deliverable', -2, 0, 'complete', 100, ''),
        ('deliverable', 25, 3, 'open', 10, ''),
        ('milestone', 21, -3, 'open', 80, ''),
    )),
    (14, (
        ('milestone', -40, 0, 'complete', 100, ''),
        ('deliverable', -15, 5, 'open', 60, ''),
        ('milestone', 0, 0, 'open', 45, ''),
        ('deliverable', 14, 0, 'open', 20, ''),
        ('milestone', 18, 4, 'open', 5, ''),
        ('deliverable', 50, 0, 'open', 0, 'not_started'),
    )),
    (10, (
        ('milestone', -12, 0, 'complete', 100, ''),
        ('deliverable', 10, 0, 'open', 33, ''),
        ('milestone', 0, 2, 'open', 5, ''),
    )),
    (14, (
        ('deliverable', -8, 0, 'complete', 100, ''),
        ('milestone', 2, 0, 'open', 25, ''),
        ('deliverable', 9, 0, 'open', 75, ''),
        ('milestone', 35, 0, 'open', 0, 'not_started'),
    )),
    (6, (
        ('milestone', -9, 6, 'open', 20, ''),
        ('deliverable', -3, 8, 'open', 55, 'blocked'),
        ('deliverable', -20, -1, 'complete', 100, ''),
        ('milestone', 12, 0, 'open', 0, 'not_started'),
    )),
    (28, (
        ('milestone', -3, 21, 'open', 99, ''),
        ('deliverable', 7, -4, 'open', 1, ''),
        ('milestone', 28, 0, 'open', 50, ''),
        ('deliverable', -30, -6, 'complete', 100, ''),
        ('deliverable', 60, 10, 'open', 8, ''),
    )),
    (1, (
        ('milestone', -1, 0, 'open', 64, ''),
        ('deliverable', 0, 0, 'open', 12, ''),
        ('milestone', 1, -2, 'complete', 100, ''),
        ('deliverable', 4, 2, 'open', 0, 'not_started'),
    )),
)


def unit(seed, n, k):
    digest = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    step = 0
    while step <= k:
        digest = hashlib.sha256(digest).digest()
        step += 1
    return int.from_bytes(digest[:4], 'big')


def pick(seed, n, k, seq):
    return seq[unit(seed, n, k) % len(seq)]


def between(seed, n, k, lo, hi):
    return lo + unit(seed, n, k) % (hi - lo + 1)


def shuffled(seed, n, salt, seq):
    items = list(seq)
    i = len(items) - 1
    while i > 0:
        j = unit(seed, n, salt + i) % (i + 1)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def item_id(scheme, index, kind):
    n = index + 1
    milestone = kind == 'milestone'
    if scheme == 0:
        return ('M' if milestone else 'D') + str(n)
    if scheme == 1:
        return ('M-' if milestone else 'D-') + f'{n:02d}'
    if scheme == 2:
        return ('MS-' if milestone else 'DL-') + str(n)
    if scheme == 3:
        return ('G' if milestone else 'WP-') + str(n)
    if scheme == 4:
        return ('CK-' if milestone else 'DOC-') + f'{n:02d}'
    if scheme == 5:
        return ('EV-' if milestone else 'OUT-') + str(n)
    if scheme == 6:
        return ('P' if milestone else 'W') + str(n)
    if scheme == 7:
        return ('MS' if milestone else 'DV') + f'{n:02d}'
    if scheme == 8:
        return ('A-' if milestone else 'B-') + str(n)
    return ('KM-' if milestone else 'KD-') + str(n)


def cue_for(n, i, state, flavor):
    if flavor == 'not_started':
        return 'Not started'
    if flavor == 'blocked':
        return 'Blocked'
    if flavor == 'pending':
        return 'Pending'
    if state == 'complete':
        return COMPLETE_CUES[(n + i) % len(COMPLETE_CUES)]
    return OPEN_CUES[(n + i) % len(OPEN_CUES)]


def portion(pct, word):
    if word:
        return str(pct) + ' percent'
    return str(pct) + '%'


def header0(project, report, end):
    return NL.join((
        'From: Rowan Hale, PMO coordinator',
        'To: Controls distribution',
        'Subject: Schedule register for ' + project,
        '',
        'Packet prepared ' + report + '. Look-ahead window ends ' + end + '.',
        'Rows follow the tracker sequence. Compare each row with the as-of date and with the window end.',
    ))


def header1(project, report, end):
    return NL.join((
        'Coordination minutes',
        'Job title on the board: ' + project,
        'Meeting day ' + report + '. Planning horizon closes ' + end + '.',
        'Attendees reviewed the register in listed order and left the rows unchanged.',
    ))


def header2(project, report, end):
    return NL.join((
        'LOOK-AHEAD BOARD',
        'Program ' + project,
        'Printed ' + report + '. Board runs through ' + end + '.',
        'Cards are copied in tracker order from the wall schedule.',
    ))


def header3(project, report, end):
    return NL.join((
        'TRANSMITTAL REGISTER',
        'Heading ' + project,
        'Cut date ' + report,
        'Horizon ' + end,
        'Carrier: yard courier. Register lines stay in tracker order.',
    ))


def header4(project, report, end):
    return NL.join((
        'Site diary',
        'Job ' + project,
        'Entry date ' + report + '. Planning horizon ends ' + end + '.',
        'The superintendent copied the tracker rows below in the order posted.',
    ))


def header5(project, report, end):
    return NL.join((
        'Steering appendix',
        'Tracker title ' + project,
        'As of ' + report + '. Window last day ' + end + '.',
        'Appendix lists every schedule row the chair reviewed, in tracker order.',
    ))


def header6(project, report, end):
    return NL.join((
        'Night shift coordination log',
        'Works name: ' + project,
        'Log date ' + report + '. Forward window stops ' + end + '.',
        'Entries were taken from the tracker without reordering.',
    ))


def header7(project, report, end):
    return NL.join((
        'Controls packet',
        'Cover sheet for ' + project,
        'As-of day ' + report + '. Look-ahead last date ' + end + '.',
        'The schedule extract follows, one block per tracker row, original order.',
    ))


def line0(row, pct):
    f = row['facts']
    return (
        f['item_id'] + ' -- ' + f['name']
        + '. Treated as ' + row['kind_cue']
        + '. Baseline date ' + f['due_date']
        + '. Board mark ' + row['state_cue']
        + '. Date carried ' + f['finish_date']
        + '. Portion shown at ' + pct + '.'
    )


def line1(row, pct):
    f = row['facts']
    return (
        'Title ' + f['name'] + ' (' + f['item_id'] + '). '
        'Currently ' + row['state_cue'] + '. '
        'Classed as ' + row['kind_cue'] + '. '
        'Share of scope at ' + pct + '. '
        'Date carried ' + f['finish_date'] + '. '
        'Baseline date ' + f['due_date'] + '.'
    )


def line2(row, pct):
    f = row['facts']
    return (
        'Card ' + f['item_id'] + '. '
        'Marker ' + row['kind_cue'] + '. '
        'Title ' + f['name'] + '. '
        'Progress figure ' + pct + '. '
        'Baseline date ' + f['due_date'] + '. '
        'Date carried ' + f['finish_date'] + '. '
        'Board mark ' + row['state_cue'] + '.'
    )


def line3(row, pct):
    f = row['facts']
    return (
        'Line for ' + f['name']
        + ' ; baseline date ' + f['due_date']
        + ' ; date carried ' + f['finish_date']
        + ' ; scope portion ' + pct
        + ' ; board mark ' + row['state_cue']
        + ' ; treated as ' + row['kind_cue']
        + ' ; ref ' + f['item_id'] + '.'
    )


def line4(row, pct):
    f = row['facts']
    return (
        'Noted as ' + row['kind_cue'] + ', board mark ' + row['state_cue']
        + ', title ' + f['name'] + ', identifier ' + f['item_id']
        + ', date carried ' + f['finish_date'] + ', baseline date ' + f['due_date']
        + ', work finished to ' + pct + '.'
    )


def line5(row, pct):
    f = row['facts']
    return (
        'Advance reading ' + pct
        + '. Date carried ' + f['finish_date']
        + '. Baseline date ' + f['due_date']
        + '. Board mark ' + row['state_cue']
        + '. Treated as ' + row['kind_cue']
        + '. Identifier ' + f['item_id']
        + '. Title ' + f['name'] + '.'
    )


def line6(row, pct):
    f = row['facts']
    return (
        'Ref ' + f['item_id']
        + ' | board mark ' + row['state_cue']
        + ' | date carried ' + f['finish_date']
        + ' | title ' + f['name']
        + ' | baseline date ' + f['due_date']
        + ' | treated as ' + row['kind_cue']
        + ' | scope share ' + pct
    )


def line7(row, pct):
    f = row['facts']
    return (
        f['name'] + ' is recorded as ' + row['kind_cue']
        + ', finished share ' + pct
        + ', identifier ' + f['item_id']
        + ', board mark ' + row['state_cue']
        + ', baseline date ' + f['due_date']
        + ', date carried ' + f['finish_date'] + '.'
    )


HEADERS = (header0, header1, header2, header3, header4, header5, header6, header7)
LINES = (line0, line1, line2, line3, line4, line5, line6, line7)
CLOSERS = (
    'End of register. No other schedule rows were attached.',
    'Minutes closed after the register. No rows were added in the room.',
    'Board photographed after the walk. Cards above are the full set.',
    'Transmittal ends. Courier took only this register.',
    'Diary entry ends. The tracker copy above is the full set for the day.',
    'Appendix ends. The chair did not insert extra rows.',
    'Log closed. Nothing past the entries above was on the tracker.',
    'Packet ends. File room holds this extract as the current register.',
)


def render(layout, project, report, end, shown, word):
    parts = [HEADERS[layout](project, report, end), '']
    for row in shown:
        parts.append(LINES[layout](row, portion(row['facts']['percent_complete'], word)))
    parts.append(CLOSERS[layout])
    return NL.join(parts)


def build_row(seed, n):
    gap, spec = SCENARIOS[n % len(SCENARIOS)]
    report = date(2024, 2, 1) + timedelta(days=between(seed, n, 3, 0, 500))
    end = report + timedelta(days=gap)
    project = MARKS[n % len(MARKS)] + ' ' + pick(seed, n, 4, FACILITIES) + ' ' + pick(seed, n, 5, WORKS)
    ms_names = shuffled(seed, n, 20, MILESTONE_NAMES)
    dl_names = shuffled(seed, n, 80, DELIVERABLE_NAMES)
    mi = 0
    di = 0
    items = []
    shown = []
    for i, spec_row in enumerate(spec):
        kind, due_delta, finish_delta, state, pct, flavor = spec_row
        if kind == 'milestone':
            name = ms_names[mi]
            mi += 1
        else:
            name = dl_names[di]
            di += 1
        due = report + timedelta(days=due_delta)
        finish = due + timedelta(days=finish_delta)
        facts = {
            'item_id': item_id(n % 10, i, kind),
            'name': name,
            'kind': kind,
            'due_date': due.isoformat(),
            'state': state,
            'finish_date': finish.isoformat(),
            'percent_complete': pct,
        }
        shown.append({
            'facts': facts,
            'kind_cue': KIND_CUES[kind][(n + i) % 3],
            'state_cue': cue_for(n, i, state, flavor),
        })
        items.append(facts)
    text = render(n % 8, project, report.isoformat(), end.isoformat(), shown, (n % 2) == 1)
    return {
        'id': 'v-t218-' + f'{n:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {
            'project': project,
            'report_date': report.isoformat(),
            'lookahead_end': end.isoformat(),
            'items': items,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    n = 0
    while n < args.per_task:
        sys.stdout.write(json.dumps(build_row(args.seed, n), ensure_ascii=False) + NL)
        n += 1


if __name__ == '__main__':
    main()
