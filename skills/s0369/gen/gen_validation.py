"""Blind validation rows for security-control quality reviews."""

import argparse
import hashlib
import json
import sys


def unit(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def document(lines):
    return chr(10).join(lines)


def fmt_number(value):
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return f'{value:.1f}'
    return str(int(value))


def percent_text(value, use_word):
    digits = fmt_number(value)
    if use_word:
        return digits + ' percent'
    return digits + '%'


def goal_text(cue, target_txt):
    if cue == 'minimum of':
        return 'a minimum of ' + target_txt
    return cue + ' ' + target_txt


def number_value(value):
    if isinstance(value, float) and not value.is_integer():
        return value
    return int(value)


ORGS = [
    'Northwind Freight',
    'Cedar Municipal Water',
    'Lakeside Credit Union',
    'Brightline Clinics',
    'Orchard State Bank',
    'Pine Ridge Schools',
    'Summit Civic Works',
    'Redwood Mutual',
    'Fairhaven Transit',
    'Maple County Health',
]

PERIODS = [
    'Q1 2024',
    'Q3 2025',
    'Q4 2026',
    'H1 2025',
    'H2 2024',
    'FY2025',
    'March 2026',
    'July 2025',
    'Spring 2026',
    'Week 12 2026',
]

HIGH = [
    ('IA-5', 'Authenticator rotation', 'Tokens rotated before expiry'),
    ('CM-6', 'Baseline configuration', 'Servers matching the approved baseline'),
    ('AU-6', 'Audit review', 'Logs examined by the due date'),
    ('SC-7', 'Boundary protection', 'Gateways with current rule sets'),
    ('SI-3', 'Malicious code defense', 'Endpoints with current signatures'),
    ('CP-9', 'System backup', 'Backups completed and restorable'),
    ('PS-4', 'Personnel termination', 'Access removed on the same day'),
    ('CA-7', 'Continuous monitoring', 'Controls with fresh evidence'),
    ('AT-2', 'Security awareness', 'Staff who finished the annual course'),
    ('SA-9', 'External service review', 'Vendors assessed this cycle'),
    ('SC-28', 'Stored data protection', 'Stores covered by encryption'),
    ('CM-8', 'Component inventory', 'Assets listed in the inventory'),
    ('IA-2', 'User authentication', 'Users signed in with approved factors'),
    ('CP-2', 'Contingency planning', 'Plans exercised on schedule'),
    ('PE-6', 'Physical access monitoring', 'Doors reporting to the console'),
]

LOW = [
    ('AC-11', 'Account lockout', 'Accounts left unlocked after failures'),
    ('IR-4', 'Incident handling', 'Incidents still open past the window'),
    ('RA-3', 'Risk assessment', 'Systems missing a current risk writeup'),
    ('MP-6', 'Media sanitization', 'Drives released without a wipe'),
    ('SR-3', 'Supply chain controls', 'Components from unapproved sources'),
    ('PL-2', 'Security planning', 'Plans overdue for refresh'),
    ('PT-3', 'Privacy notice review', 'Notices out of date'),
    ('MA-5', 'Maintenance personnel', 'Visits by uncleared staff'),
    ('SI-4', 'System monitoring', 'Alerts still open after the shift'),
    ('AC-6', 'Least privilege', 'Roles broader than needed'),
    ('IR-6', 'Incident reporting', 'Events sent to the wrong desk'),
    ('AU-9', 'Audit protection', 'Logs missing from the protected host'),
    ('RA-5', 'Vulnerability scanning', 'Hosts scanned late'),
    ('PS-7', 'Contractor screening', 'Contractors started before screening'),
    ('PE-3', 'Physical entry control', 'Badges that failed reconciliation'),
]

# direction, population, counted, target percent, threshold percent
PROFILES = [
    [
        ('at_least', 200, 190, 95, 90),
        ('at_most', 500, 20, 4, 8),
    ],
    [
        ('at_least', 400, 392, 95, 90),
        ('at_most', 250, 5, 4, 10),
        ('at_least', 200, 180, 95, 85),
    ],
    [
        ('at_least', 100, 70, 95, 85),
        ('at_most', 50, 12, 5, 10),
        ('at_least', 80, 80, 100, 90),
        ('at_most', 90, 0, 2, 5),
    ],
    [
        ('at_least', 40, 0, 90, 70),
        ('at_most', 45, 0, 5, 15),
        ('at_least', 60, 60, 95, 80),
        ('at_most', 30, 30, 10, 20),
        ('at_least', 50, 46, 95, 90),
    ],
    [
        ('at_least', 200, 199, 99.5, 97.5),
        ('at_most', 400, 10, 2.5, 5.5),
        ('at_least', 400, 394, 99.5, 97.5),
        ('at_most', 200, 8, 2.5, 5.5),
        ('at_least', 200, 190, 99.5, 97.5),
        ('at_most', 200, 14, 2.5, 5.5),
    ],
    [
        ('at_least', 1, 1, 100, 50),
        ('at_least', 1, 0, 100, 50),
        ('at_most', 2, 0, 0, 50),
        ('at_most', 2, 1, 0, 50),
        ('at_least', 3, 2, 90, 50),
        ('at_most', 3, 1, 0, 50),
        ('at_least', 4, 4, 75, 50),
    ],
    [
        ('at_least', 20000, 19600, 97, 95),
        ('at_least', 15000, 14250, 96, 93),
        ('at_least', 12000, 10000, 95, 90),
        ('at_least', 8000, 8000, 99, 95),
        ('at_most', 10000, 100, 2, 4),
        ('at_most', 9000, 270, 2, 4),
        ('at_most', 7000, 700, 3, 6),
        ('at_most', 5000, 0, 1, 3),
    ],
    [
        ('at_least', 200, 170, 95, 85),
        ('at_most', 200, 20, 5, 10),
        ('at_least', 1000, 905, 91, 90),
    ],
    [
        ('at_least', 1000, 949, 95, 90),
        ('at_least', 1000, 899, 95, 90),
        ('at_most', 1000, 31, 3, 6),
        ('at_most', 1000, 61, 3, 6),
    ],
    [
        ('at_least', 25, 25, 100, 80),
        ('at_most', 25, 3, 0, 10),
    ],
]


def take_cycle(pool, start, count):
    chosen = []
    seen = set()
    step = 0
    while len(chosen) < count:
        item = pool[(start + step) % len(pool)]
        step += 1
        if item[0] in seen:
            continue
        seen.add(item[0])
        chosen.append(item)
    return chosen


def build_controls(seed, k, specs):
    digest = unit(seed, f'{k}-pick')
    n_high = sum(1 for spec in specs if spec[0] == 'at_least')
    highs = take_cycle(HIGH, digest[0], n_high)
    lows = take_cycle(LOW, digest[1], len(specs) - n_high)
    hi = 0
    lo = 0
    controls = []
    for j, spec in enumerate(specs):
        direction, population, counted, target, threshold = spec
        if direction == 'at_least':
            control_id, control_name, indicator_name = highs[hi]
            hi += 1
            cue_pair = ('at least', 'minimum of')
        else:
            control_id, control_name, indicator_name = lows[lo]
            lo += 1
            cue_pair = ('no more than', 'at most')
        cue = cue_pair[(k + j) % 2]
        target_txt = percent_text(target, (k + j) % 2 == 1)
        threshold_txt = percent_text(threshold, (k * 3 + j) % 2 == 1)
        controls.append(
            {
                'control_id': control_id,
                'control_name': control_name,
                'indicator_name': indicator_name,
                'direction': direction,
                'counted': int(counted),
                'population': int(population),
                'target_percent': number_value(target),
                'threshold_percent': number_value(threshold),
                'cue': cue,
                'target_txt': target_txt,
                'threshold_txt': threshold_txt,
            }
        )
    order_digest = unit(seed, f'{k}-order')
    order = sorted(range(len(controls)), key=lambda i: (order_digest[i], i))
    return [controls[i] for i in order]


def pick_label(seed, salt, pool, k):
    digest = unit(seed, salt + '-perm')
    order = sorted(range(len(pool)), key=lambda i: (digest[i], i))
    return pool[order[k % len(pool)]]


def facts_from(org, period, controls):
    rows = []
    for c in controls:
        rows.append(
            {
                'control_id': c['control_id'],
                'control_name': c['control_name'],
                'indicator_name': c['indicator_name'],
                'direction': c['direction'],
                'counted': c['counted'],
                'population': c['population'],
                'target_percent': c['target_percent'],
                'threshold_percent': c['threshold_percent'],
            }
        )
    return {'organization': org, 'review_period': period, 'controls': rows}


def render_memo(org, period, controls):
    lines = [
        'MEMORANDUM',
        'Security performance desk',
        'To the control review board',
        'Review title: ' + org + ' ' + period + ' control performance',
        '',
        'The board asked the information security engineer for a quality review.',
        'Assess the quality of these security controls using the performance indicators supplied by the control owners.',
        'Some goals reward a high share and others reward a low share, so read the goal wording before judging.',
        'Each note is source evidence from owner extracts. This memorandum does not contain a finished rating.',
        '',
    ]
    for c in controls:
        cid = c['control_id']
        name = c['control_name']
        indicator = c['indicator_name']
        goal = goal_text(c['cue'], c['target_txt'])
        threshold = c['threshold_txt']
        counted = c['counted']
        population = c['population']
        lines.append(f'Control {cid} is named {name}.')
        lines.append(f'Its performance indicator is {indicator}.')
        lines.append(f'The goal is {goal}.')
        lines.append(f'The escalation line is {threshold}.')
        lines.append(f'The evidence shows {counted} of {population}.')
        lines.append('')
    lines.append('The memorandum ends and the board takes up the assessment.')
    return document(lines)


def render_workpaper(org, period, controls):
    lines = [
        'CONTROL QUALITY WORKPAPER',
        'Review title: ' + org + ' workpaper ' + period,
        '',
        'Workpaper purpose: assess security control quality from performance indicators.',
        'Do not assume every control wants a high share. The goal wording says which way is better.',
        'Sheets below were copied from owner submissions. Recompute each share from the population and the count before the control is judged.',
        'This workpaper leaves the quality conclusion open.',
        '',
    ]
    for c in controls:
        cid = c['control_id']
        name = c['control_name']
        indicator = c['indicator_name']
        goal = goal_text(c['cue'], c['target_txt'])
        threshold = c['threshold_txt']
        counted = c['counted']
        population = c['population']
        lines.append('Next sheet')
        lines.append(f'Population under review {population}')
        lines.append(f'Items matching the indicator {counted}')
        lines.append(f'Escalation standard {threshold}')
        lines.append(f'Goal standard {goal}')
        lines.append(f'Indicator wording {indicator}')
        lines.append(f'Control title {name}')
        lines.append(f'Control identifier {cid}')
        lines.append('')
    lines.append('End of workpaper. File the assessment with the control folder.')
    return document(lines)


def render_book(org, period, controls):
    lines = [
        'PERFORMANCE INDICATOR BOOK',
        'Review title: ' + org + ' indicator book ' + period,
        '',
        'This book is split so the assessor has to look up each security control before scoring it.',
        'Use the performance indicators to assess security control quality.',
        'Part A goal wording tells you whether a high share or a low share is the better result.',
        'Part A carries identity, the indicator, and the goal. Part B carries the escalation line, the count, and the population.',
        'Match the parts on the control identifier. The book does not print a quality mark.',
        '',
        'Part A identity',
    ]
    for c in controls:
        cid = c['control_id']
        name = c['control_name']
        indicator = c['indicator_name']
        goal = goal_text(c['cue'], c['target_txt'])
        lines.append(f'{cid} ; {name} ; {indicator} ; goal {goal}')
    lines.append('')
    lines.append('Part B measurements')
    for c in controls:
        cid = c['control_id']
        threshold = c['threshold_txt']
        counted = c['counted']
        population = c['population']
        lines.append(
            f'{cid} ; escalation {threshold} ; count {counted} ; population {population}'
        )
    lines.append('')
    lines.append('End of the indicator book.')
    return document(lines)


def render_minutes(org, period, controls):
    lines = [
        'SECURITY STEERING MINUTES',
        'Review title: ' + org + ' steering minutes ' + period,
        '',
        'The steering body met to assess security control quality by the performance indicators read into the record.',
        'The body reminded reviewers that a high share is not always the better result.',
        'The secretary copied the owner figures and did not add a conclusion.',
        '',
    ]
    for c in controls:
        cid = c['control_id']
        name = c['control_name']
        indicator = c['indicator_name']
        goal = goal_text(c['cue'], c['target_txt'])
        threshold = c['threshold_txt']
        counted = c['counted']
        population = c['population']
        lines.append(f'Item {cid}, {name}, indicator {indicator}')
        lines.append(f'Observed {counted} matching items out of {population}')
        lines.append(
            f'Goal recorded as {goal}, escalation recorded as {threshold}'
        )
        lines.append('')
    lines.append('The minutes close without a scored result.')
    return document(lines)


def render_email(org, period, controls):
    lines = [
        'GRC TRANSMITTAL',
        'From: security performance desk',
        'To: control assessors',
        'Review title: ' + org + ' transmittal ' + period,
        '',
        'Please assess the quality of the security controls in this note using the performance indicators.',
        'Check the goal wording so a high share is not treated as success on every control.',
        'Owners sent counts and populations. They did not send a score.',
        '',
    ]
    for c in controls:
        cid = c['control_id']
        name = c['control_name']
        indicator = c['indicator_name']
        goal = goal_text(c['cue'], c['target_txt'])
        threshold = c['threshold_txt']
        counted = c['counted']
        population = c['population']
        lines.append(f'{name} under identifier {cid}')
        lines.append(f'What the indicator measures: {indicator}')
        lines.append(f'Full set {population} with matching items {counted}')
        lines.append(f'Escalation point {threshold}')
        lines.append(f'Goal reads {goal}')
        lines.append('')
    lines.append('Reply when the quality assessment is finished so the desk can file it.')
    return document(lines)


def render_dashboard(org, period, controls):
    lines = [
        'DASHBOARD PRINT',
        'Review title: ' + org + ' dashboard ' + period,
        '',
        'Printed from the control dashboard for a quality assessment of the security controls.',
        'Lane goals differ: a high share can be good on one lane and poor on another.',
        'The print shows performance indicators and hides any quality color.',
        '',
    ]
    for c in controls:
        cid = c['control_id']
        name = c['control_name']
        indicator = c['indicator_name']
        goal = goal_text(c['cue'], c['target_txt'])
        threshold = c['threshold_txt']
        counted = c['counted']
        population = c['population']
        lines.append(f'Lane {cid} for {name}')
        lines.append(f'Indicator on the lane: {indicator}')
        lines.append(f'Count on the lane {counted} inside population {population}')
        lines.append(f'Goal on the lane {goal}')
        lines.append(f'Escalation on the lane {threshold}')
        lines.append('')
    lines.append('End of dashboard print.')
    return document(lines)


def render_binder(org, period, controls):
    lines = [
        'AUDIT BINDER',
        'Review title: ' + org + ' audit binder ' + period,
        '',
        'Binder instruction: assess the quality of the security controls using the performance indicators filed in this tab.',
        'Folder goals are not all pointed the same way. A high share can help or hurt.',
        'The tab holds owner evidence and does not hold the reviewer conclusion.',
        '',
    ]
    for c in controls:
        cid = c['control_id']
        name = c['control_name']
        indicator = c['indicator_name']
        goal = goal_text(c['cue'], c['target_txt'])
        threshold = c['threshold_txt']
        counted = c['counted']
        population = c['population']
        lines.append(f'Folder {cid}')
        lines.append(f'Folder name {name}')
        lines.append(f'Indicator description {indicator}')
        lines.append(f'Goal language {goal}')
        lines.append(f'Escalation mark {threshold}')
        lines.append(f'Evidence tally {counted} from {population} in scope items')
        lines.append('')
    lines.append('Close the binder after the quality assessment is written on a separate sheet.')
    return document(lines)


def render_codebook(org, period, controls):
    lines = [
        'EXTRACT CODEBOOK',
        'Review title: ' + org + ' extract ' + period,
        '',
        'The extract is the source file for a quality assessment of security controls.',
        'Apply this codebook, then assess each control from its performance indicator.',
        'The goal field says whether a high share or a low share is the better result.',
        'One line is one control. Fields are separated by a double bar.',
        'Field order: population, escalation, control name, goal, indicator, count, control id.',
        'The goal field starts with the goal wording and ends with the goal percent.',
        'Escalation is written as a percent. Count and population are item totals.',
        '',
        'Extract',
    ]
    for c in controls:
        goal = goal_text(c['cue'], c['target_txt'])
        parts = [
            str(c['population']),
            c['threshold_txt'],
            c['control_name'],
            goal,
            c['indicator_name'],
            str(c['counted']),
            c['control_id'],
        ]
        lines.append(' || '.join(parts))
    lines.append('')
    lines.append('End of extract. The codebook stays with the work packet.')
    return document(lines)


def render_letter(org, period, controls):
    lines = [
        'CONTROL OWNER LETTER',
        'Office of the information security engineer',
        'Review title: ' + org + ' owner letter ' + period,
        '',
        'I need a quality assessment of our security controls that uses the performance indicators in this letter.',
        'Please do not treat a high share as success until you read the goal.',
        'The paragraphs report what the owners measured. The judgment is not written here.',
        '',
    ]
    for c in controls:
        cid = c['control_id']
        name = c['control_name']
        indicator = c['indicator_name']
        goal = goal_text(c['cue'], c['target_txt'])
        threshold = c['threshold_txt']
        counted = c['counted']
        population = c['population']
        lines.append(
            f'Regarding {cid}, the control is {name}, and the indicator is {indicator}.'
        )
        lines.append(f'We recorded a count of {counted} inside a group of {population}.')
        lines.append(
            f'Your goal reads {goal}, and your escalation point is {threshold}.'
        )
        lines.append('')
    lines.append('Please send the assessment back to the information security engineer.')
    return document(lines)


def render_form(org, period, controls):
    lines = [
        'SCORECARD FORM',
        'Review title: ' + org + ' scorecard ' + period,
        '',
        'Form purpose: assess the quality of the security controls using these performance indicators.',
        'A high share is not automatically a strong control. The goal says which way is better.',
        'Leave every rating box empty. The form is evidence only.',
        'Each block gives the escalation line, then the population, the control name, the goal, the count, the identifier, and the indicator.',
        '',
    ]
    for c in controls:
        cid = c['control_id']
        name = c['control_name']
        indicator = c['indicator_name']
        goal = goal_text(c['cue'], c['target_txt'])
        threshold = c['threshold_txt']
        counted = c['counted']
        population = c['population']
        lines.append(
            f'Escalation is filed as {threshold} before the population of {population}.'
        )
        lines.append(
            f'The control name on this block is {name} and the goal is {goal}.'
        )
        lines.append(
            f'The count filed is {counted} for identifier {cid} with indicator {indicator}.'
        )
        lines.append('')
    lines.append('Return the scorecard with the quality assessment written beside the blank boxes.')
    return document(lines)


RENDERERS = [
    render_memo,
    render_workpaper,
    render_book,
    render_minutes,
    render_email,
    render_dashboard,
    render_binder,
    render_codebook,
    render_letter,
    render_form,
]


def make_row(seed, k):
    specs = PROFILES[k % len(PROFILES)]
    org = pick_label(seed, 'org', ORGS, k)
    period = pick_label(seed, 'period', PERIODS, k)
    controls = build_controls(seed, k, specs)
    text = RENDERERS[k % len(RENDERERS)](org, period, controls)
    return {
        'id': f'v-t369-{k:02d}',
        'sample_no': 369,
        'input': text,
        'facts': facts_from(org, period, controls),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for k in range(args.per_task):
        sys.stdout.write(json.dumps(make_row(args.seed, k)) + chr(10))


if __name__ == '__main__':
    main()
