#!/usr/bin/env python3
# Blind validation cases for family s0218, sample 218.

import argparse
import datetime
import hashlib
import json
import sys

SAMPLE_NO = 218
NL = '\n'

PROJECTS = [
    'Cedar Annex Fit Out',
    'Northline Depot Retrofit',
    'Larkspur Records Conversion',
    'Westmill Pump Station',
    'Orchard Lane Clinic Wing',
    'Redcedar Archive Digitization',
    'Brookfield Yard Expansion',
    'Hillcrest Transit Shelter',
    'Pinebarrow Warehouse Lights',
    'Sable Creek Intake Repair',
    'Copperline Switchyard Build',
    'Meadow Route Sign Upgrade',
]

MILESTONES = [
    'Site survey close',
    'Design freeze',
    'Permit package',
    'Long lead release',
    'Foundation pour',
    'Rough in inspection',
    'Equipment set',
    'Commissioning start',
    'Owner training',
    'Final handover',
    'Utility locate',
    'Roof dry in',
]

DELIVERABLES = [
    'Survey book',
    'Drawing issue',
    'Permit folio',
    'Buy log',
    'Pour card',
    'Inspection slip',
    'Placement certificate',
    'Startup sheet',
    'Training roster',
    'Handover binder',
    'Locate sketch',
    'Dry in photos',
]

# Fixed slip patterns so every seed still covers the monitoring edges.
# Deltas are days from the report date. None means the gate has no finish.
PROFILES = [
    [('complete', -14, -14, 'accepted')],
    [
        ('complete', -30, -6, 'completed'),
        ('not_started', 21, None, 'queued'),
    ],
    [
        ('complete', -8, -18, 'delivered'),
        ('in_progress', -12, None, 'underway'),
        ('not_started', 27, None, 'not started'),
    ],
    [
        ('complete', -40, -36, 'complete'),
        ('in_progress', 0, None, 'in progress'),
        ('not_started', -3, None, 'pending'),
        ('complete', -6, -16, 'delivered'),
    ],
    [('not_started', -9, None, 'pending')],
    [
        ('in_progress', -16, None, 'underway'),
        ('in_progress', 12, None, 'ongoing'),
    ],
    [
        ('complete', -45, -45, 'complete'),
        ('in_progress', -7, None, 'ongoing'),
        ('not_started', 18, None, 'queued'),
        ('complete', -22, -15, 'completed'),
        ('not_started', -1, None, 'not started'),
    ],
    [
        ('complete', -11, -11, 'accepted'),
        ('complete', -25, -20, 'completed'),
        ('complete', -6, -17, 'delivered'),
    ],
    [
        ('not_started', 33, None, 'queued'),
        ('in_progress', -4, None, 'in progress'),
    ],
    [
        ('complete', -2, 0, 'accepted'),
        ('not_started', 8, None, 'pending'),
        ('in_progress', -19, None, 'underway'),
    ],
]

EXTRAS = [
    'An extra copy is held at the west hall desk.',
    'A spare copy is held for the field clerk.',
    'A reading copy stays in the job trailer.',
    'The file copy remains with program controls.',
]


def shake(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def shuffled(seed, start_n, seq):
    items = list(seq)
    n = start_n
    for i in range(len(items) - 1, 0, -1):
        digest = shake(seed, n)
        n += 1
        j = int.from_bytes(digest[:4], 'big') % (i + 1)
        items[i], items[j] = items[j], items[i]
    return items


def as_of_date(seed, row):
    digest = shake(seed, 3000 + row)
    year = 2025 + (digest[0] % 2)
    month = 1 + (digest[1] % 12)
    day = 8 + (digest[2] % 14)
    return datetime.date(year, month, day)


def folio_code(seed, row):
    digest = shake(seed, 4000 + row)
    alpha = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    return alpha[digest[3] % 26] + alpha[digest[4] % 26] + alpha[digest[5] % 26]


def project_for(projects, row):
    base = projects[row % len(projects)]
    cycle = row // len(projects)
    if cycle == 0:
        return base
    alpha = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    return base + ' ' + alpha[(cycle - 1) % len(alpha)]


def build_rows(seed, row, profile, milestones, deliverables):
    as_of = as_of_date(seed, row)
    rows = []
    for index, (status, planned_delta, actual_delta, cue) in enumerate(profile):
        planned = as_of + datetime.timedelta(days=planned_delta)
        if actual_delta is None:
            actual = 'none'
        else:
            actual = (as_of + datetime.timedelta(days=actual_delta)).isoformat()
        rows.append({
            'milestone': milestones[index],
            'deliverable': deliverables[index],
            'planned': planned.isoformat(),
            'actual': actual,
            'cue': cue,
            'status': status,
        })
    return as_of.isoformat(), rows


def render_memo(project, as_of, rows, folio):
    lines = [
        'MEMORANDUM',
        'From the program controls desk',
        'To the steering huddle',
        'West hall, facilities group',
        'Folio ' + folio,
        '',
        'Job ' + project,
        'Memorandum date ' + as_of,
        '',
        'Use this memorandum to monitor project milestones and deliverables.',
        'Entries follow the baseline order from the schedule file and the package log.',
        'The specialist reads the recorded finish against the baseline finish.',
        'Sources are the approved baseline and the package log. No other job is on this sheet.',
        '',
    ]
    for row in rows:
        lines.append('Milestone ' + row['milestone'])
        lines.append('Planned completion ' + row['planned'])
        lines.append('Actual completion ' + row['actual'])
        lines.append('Deliverable ' + row['deliverable'])
        lines.append('Standing ' + row['cue'])
        lines.append('')
    lines.append('End of memorandum.')
    return lines


def render_register(project, as_of, rows, folio):
    lines = [
        'PROJECT CONTROLS REGISTER',
        'Office of program controls',
        'Kept with the resident engineer',
        'Folio ' + folio,
        '',
        'Register date ' + as_of,
        'Project ' + project,
        '',
        'The register is how controls monitor project milestones and deliverables.',
        'Each row is one baseline gate. Read across the columns.',
        'Column order is deliverable, milestone, mark, planned completion, actual completion.',
        'Blank cells are not used. Every gate on the baseline is listed once.',
        '',
        'Deliverable | Milestone | Mark | Planned completion | Actual completion',
    ]
    for row in rows:
        lines.append(
            row['deliverable'] + ' | ' + row['milestone'] + ' | ' + row['cue']
            + ' | ' + row['planned'] + ' | ' + row['actual']
        )
    lines.append('')
    lines.append('End of register. Baseline order kept.')
    return lines


def render_minutes(project, as_of, rows, folio):
    lines = [
        'CONTROLS HUDDLE MINUTES',
        'Conference room at the yard office',
        'Minutes date ' + as_of,
        'Project under review ' + project,
        'Folio ' + folio,
        '',
        'The chair opened the huddle to monitor project milestones and deliverables.',
        'The clerk read the package log after the schedule. Notes follow baseline order.',
        'Questions were limited to finish dates and package marks.',
        '',
    ]
    for row in rows:
        lines.append('Mark ' + row['cue'])
        lines.append('Work product ' + row['deliverable'])
        lines.append('Milestone watched ' + row['milestone'])
        lines.append('Date planned ' + row['planned'])
        lines.append('Date reached ' + row['actual'])
        lines.append('')
    lines.append('Minutes closed. No other gates were reviewed.')
    return lines


def render_letter(project, as_of, rows, folio):
    lines = [
        project,
        'Weekly progress letter',
        'Addressed to the program office',
        'Letter date ' + as_of,
        'Folio ' + folio,
        '',
        'This letter is the weekly record used to monitor project milestones and deliverables.',
        'The writer copied the gates from the baseline in the same order.',
        'Finish dates are copied as shown on the schedule. Marks are copied from the package log.',
        '',
    ]
    for row in rows:
        lines.append('Milestone ' + row['milestone'])
        lines.append('Deliverable ' + row['deliverable'])
        lines.append('Package mark ' + row['cue'])
        lines.append('Planned finish ' + row['planned'])
        lines.append('Actual finish ' + row['actual'])
        lines.append('')
    lines.append('Respectfully filed with program controls.')
    return lines


def render_cards(project, as_of, rows, folio):
    lines = [
        'PROJECT CONTROL CARD',
        'Job title ' + project,
        'Card date ' + as_of,
        'Folio ' + folio,
        'Stacked in the controls drawer',
        '',
        'The card is filed so the specialist can monitor project milestones and deliverables.',
        'Dates are printed before the titles. Blocks follow the baseline.',
        'A block with no recorded finish still keeps its baseline date.',
        '',
    ]
    letters = 'ABCDEFGH'
    for index, row in enumerate(rows):
        lines.append('Block ' + letters[index])
        lines.append('Planned finish ' + row['planned'])
        lines.append('Actual finish ' + row['actual'])
        lines.append('Milestone title ' + row['milestone'])
        lines.append('Deliverable title ' + row['deliverable'])
        lines.append('Log mark ' + row['cue'])
        lines.append('')
    lines.append('End of card.')
    return lines


def render_diary(project, as_of, rows, folio):
    lines = [
        'SITE DIARY EXTRACT',
        'Diary date ' + as_of,
        'Folio ' + folio,
        'Diary job ' + project,
        'Copied from the wall board in the trailer',
        '',
        'Diary purpose: monitor project milestones and deliverables for the job.',
        'The superintendent copied these lines from the wall schedule.',
        'The extract keeps the board order and does not add gates.',
        '',
    ]
    for row in rows:
        lines.append('Watched milestone ' + row['milestone'])
        lines.append('With deliverable ' + row['deliverable'])
        lines.append('The log mark reads ' + row['cue'])
        lines.append('Recorded finish ' + row['actual'])
        lines.append('Baseline finish ' + row['planned'])
        lines.append('')
    lines.append('Extract ends.')
    return lines


def render_export(project, as_of, rows, folio):
    lines = [
        'SCHEDULE EXPORT',
        'Pull date ' + as_of,
        'Project ' + project,
        'Folio ' + folio,
        'Raw pull from the scheduling file',
        '',
        'Export for the specialist who must monitor project milestones and deliverables.',
        'The codebook defines the columns. Rows follow the baseline order.',
        'Do not reorder the rows. The pull is the working extract.',
        '',
        'CODEBOOK',
        'Column A is the milestone title.',
        'Column B is the deliverable title.',
        'Column C is the planned completion.',
        'Column D is the actual completion.',
        'Column E is the mark word.',
        '',
        'ROWS',
    ]
    for row in rows:
        lines.append(
            row['milestone'] + ' | ' + row['deliverable'] + ' | ' + row['planned']
            + ' | ' + row['actual'] + ' | ' + row['cue']
        )
    lines.append('')
    lines.append('End of export.')
    return lines


def render_agenda(project, as_of, rows, folio):
    lines = [
        'GATE REVIEW AGENDA',
        'Folio ' + folio,
        'Agenda date ' + as_of,
        'Review job ' + project,
        'Issued ahead of the gate review',
        '',
        'Agenda item: monitor project milestones and deliverables before the gate review.',
        'The scheduler listed the mark and the finishes first, then the titles.',
        'Speakers are asked to stay with the listed gates.',
        '',
    ]
    for row in rows:
        lines.append('Mark ' + row['cue'])
        lines.append('Actual finish ' + row['actual'])
        lines.append('Planned finish ' + row['planned'])
        lines.append('Deliverable ' + row['deliverable'])
        lines.append('Milestone ' + row['milestone'])
        lines.append('')
    lines.append('Agenda stops at the last baseline gate.')
    return lines


def render_punch(project, as_of, rows, folio):
    lines = [
        'PACKAGE PUNCHLIST',
        'Punchlist date ' + as_of,
        'Folio ' + folio,
        'Punchlist job ' + project,
        'Walked by the package coordinator',
        '',
        'Punchlist use: monitor project milestones and deliverables still on the job.',
        'The clerk wrote the package first and the gate second.',
        'The walk followed the baseline from top to bottom.',
        '',
    ]
    for row in rows:
        lines.append('Deliverable ' + row['deliverable'])
        lines.append('Mark ' + row['cue'])
        lines.append('Milestone ' + row['milestone'])
        lines.append('Actual finish ' + row['actual'])
        lines.append('Planned finish ' + row['planned'])
        lines.append('')
    lines.append('Punchlist filed.')
    return lines


def render_transmittal(project, as_of, rows, folio):
    lines = [
        'TRANSMITTAL',
        'Subject job ' + project,
        'Folio ' + folio,
        'Transmittal date ' + as_of,
        'Cover with the schedule attachment',
        '',
        'The transmittal asks the reviewer to monitor project milestones and deliverables.',
        'The attachment lists each package with its gate, in baseline order.',
        'The reviewer signs the cover after reading the attachment.',
        '',
        'ATTACHMENT',
    ]
    for row in rows:
        lines.append('Deliverable ' + row['deliverable'])
        lines.append('Milestone ' + row['milestone'])
        lines.append('Planned completion ' + row['planned'])
        lines.append('Actual completion ' + row['actual'])
        lines.append('Mark ' + row['cue'])
        lines.append('')
    lines.append('End of transmittal.')
    return lines


RENDERERS = [
    render_memo,
    render_register,
    render_minutes,
    render_letter,
    render_cards,
    render_diary,
    render_export,
    render_agenda,
    render_punch,
    render_transmittal,
]


def render_case(layout, project, as_of, rows, folio, extra):
    lines = RENDERERS[layout](project, as_of, rows, folio)
    if extra:
        lines.append(extra)
    return NL.join(lines).rstrip() + NL


def facts_from(project, as_of, rows):
    milestones = []
    for row in rows:
        milestones.append({
            'milestone_name': row['milestone'],
            'planned_date': row['planned'],
            'actual_date': row['actual'],
            'deliverable_name': row['deliverable'],
            'deliverable_status': row['status'],
        })
    return {
        'project_name': project,
        'as_of_date': as_of,
        'milestones': milestones,
    }


def generate(seed, per_task):
    projects = shuffled(seed, 8000, PROJECTS)
    cases = []
    for row in range(per_task):
        profile = PROFILES[row % len(PROFILES)]
        milestones = shuffled(seed, 9000 + (row * 40), MILESTONES)
        deliverables = shuffled(seed, 14000 + (row * 40), DELIVERABLES)
        as_of, built = build_rows(seed, row, profile, milestones, deliverables)
        project = project_for(projects, row)
        folio = folio_code(seed, row)
        layout = row % len(RENDERERS)
        extra = ''
        if row >= len(RENDERERS):
            extra = EXTRAS[row % len(EXTRAS)]
        text = render_case(layout, project, as_of, built, folio, extra)
        cases.append({
            'id': 'v-t218-%02d' % row,
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts_from(project, as_of, built),
        })
    return cases


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for item in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(item, ensure_ascii=True) + NL)


if __name__ == '__main__':
    main()
