import argparse
import hashlib
import json

SAMPLE = 315
NL = chr(10)

ORGS = [
    'Cedar Archive', 'Maple Transit', 'Lumen Clinic', 'Northline Metals', 'Brickyard Civic',
    'Sable Stacks', 'Ironwood Crewing', 'Westfield Kiosks', 'Redcedar Labs', 'Brookline Courts',
    'Highplain Grain', 'Lantern College', 'Hearthstone Utility', 'Glassbay Marina', 'Stonebridge Legal',
    'Yellowpine Dispatch', 'Clearwater Meters', 'Fallow Field Coop', 'Kindling Health', 'Paperwharf Lines',
]
JOBS = [
    'Search Rebuild', 'Fare Portal', 'Charting Rewrite', 'Inventory Hub', 'Permit Tracker',
    'Catalog Sync', 'Crew Scheduling', 'Donor Ledger', 'Kiosk Refresh', 'Claims Workbench',
    'Instrument Link', 'Docket Scanner',
]
DESKS = [
    'Records Office', 'Program Desk', 'Sponsor Unit', 'Change Board', 'Release Authority',
    'Governance Desk', 'Lab Directorate', 'Technology Office', 'Plant Steering', 'Systems Council',
    'Finance Committee', 'Harbor Authority',
]
NAMES = [
    'Warehouse Slotting Rules', 'Badge Provisioning Job', 'Donor Receipt Layout', 'Fare Cap Calculator',
    'Docket Cover Sheet', 'Instrument Alarm Feed', 'Shift Swap Service', 'Kiosk Receipt Printer',
    'Award Notice Builder', 'Grain Scale Adapter', 'Marina Slip Calendar', 'Meter Exchange Script',
    'Case Note Redactor', 'Route Fuel Planner', 'Utility Bill Renderer', 'Crew Bid Worksheet',
    'Catalog Authority Load', 'Waiting Room Mapper', 'Shop Floor Andon', 'Student Aid Letters',
    'Portal Skin Package', 'Invoice Map Transform', 'Purge Window Job', 'Token Bridge Build',
    'Tile Cache Warmer',
]
PEOPLE = [
    'Mara Ellison', 'Owen Briggs', 'Leah Shah', 'Cole Hanley', 'Esther Vogel', 'Jonah Peck',
    'Ruth Calder', 'Miles Okonkwo', 'Helen Cho', 'Grant Ibarra', 'Nora Feldman', 'Seth Alvarez',
]
BAYS = ['Integration bay', 'Nightly lab', 'Dress rehearsal', 'Sandbox lane', 'Pilot floor', 'Shadow stack']
MONTHS = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
]
SERIAL = ['alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot', 'golf', 'hotel', 'india', 'juliet']
SIG = {'approved': 'Sign-off approved', 'pending': 'Sign-off pending', 'rejected': 'Sign-off rejected'}
DOC = {'complete': 'Docs complete', 'incomplete': 'Docs incomplete'}
LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'

SCENARIOS = [
    {'min10': 950, 'maxm': 2, 'pct': 'symbol', 'commas': False, 'items': [
        {'rate': 'edge', 'major': 'at', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 200},
        {'rate': 'all', 'major': 'zero', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 48},
        {'rate': 'edge', 'major': 'below', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 80},
    ]},
    {'min10': 960, 'maxm': 1, 'pct': 'word', 'commas': False, 'items': [
        {'rate': 'under', 'major': 'over', 'crit': 2, 'sign': 'pending', 'docs': 'incomplete', 'run': 50},
        {'rate': 'all', 'major': 'zero', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 40},
    ]},
    {'min10': 900, 'maxm': 3, 'pct': 'symbol', 'commas': False, 'items': [
        {'rate': 'all', 'major': 'at', 'crit': 0, 'sign': 'pending', 'docs': 'complete', 'run': 30},
        {'rate': 'edge', 'major': 'zero', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 20},
    ]},
    {'min10': 980, 'maxm': 2, 'pct': 'word', 'commas': False, 'items': [
        {'rate': 'all', 'major': 'zero', 'crit': 0, 'sign': 'rejected', 'docs': 'complete', 'run': 25},
        {'rate': 'edge', 'major': 'at', 'crit': 0, 'sign': 'approved', 'docs': 'incomplete', 'run': 50},
        {'rate': 'all', 'major': 'below', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 16},
    ]},
    {'min10': 1000, 'maxm': 0, 'pct': 'symbol', 'commas': False, 'items': [
        {'rate': 'edge', 'major': 'at', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 12},
        {'rate': 'under', 'major': 'zero', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 15},
    ]},
    {'min10': 850, 'maxm': 4, 'pct': 'symbol', 'commas': True, 'items': [
        {'rate': 'edge', 'major': 'at', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 2000},
        {'rate': 'under', 'major': 'zero', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 1200},
        {'rate': 'all', 'major': 'over', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 4000},
    ]},
    {'min10': 975, 'maxm': 2, 'pct': 'word', 'commas': False, 'items': [
        {'rate': 'edge', 'major': 'zero', 'crit': 0, 'sign': 'approved', 'docs': 'incomplete', 'run': 80},
        {'rate': 'under', 'major': 'at', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 40},
        {'rate': 'all', 'major': 'below', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 120},
    ]},
    {'min10': 940, 'maxm': 1, 'pct': 'symbol', 'commas': False, 'items': [
        {'rate': 'all', 'major': 'zero', 'crit': 3, 'sign': 'approved', 'docs': 'complete', 'run': 24},
        {'rate': 'all', 'major': 'zero', 'crit': 0, 'sign': 'pending', 'docs': 'complete', 'run': 36},
        {'rate': 'all', 'major': 'zero', 'crit': 0, 'sign': 'rejected', 'docs': 'complete', 'run': 28},
        {'rate': 'under', 'major': 'zero', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 50},
        {'rate': 'all', 'major': 'over', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 22},
        {'rate': 'edge', 'major': 'at', 'crit': 0, 'sign': 'approved', 'docs': 'incomplete', 'run': 25},
    ]},
    {'min10': 990, 'maxm': 2, 'pct': 'word', 'commas': False, 'items': [
        {'rate': 'all', 'major': 'zero', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 1},
        {'rate': 'edge', 'major': 'at', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 100},
        {'rate': 'under', 'major': 'zero', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 100},
        {'rate': 'all', 'major': 'zero', 'crit': 1, 'sign': 'rejected', 'docs': 'incomplete', 'run': 60},
        {'rate': 'all', 'major': 'below', 'crit': 0, 'sign': 'pending', 'docs': 'complete', 'run': 45},
    ]},
    {'min10': 925, 'maxm': 3, 'pct': 'symbol', 'commas': False, 'items': [
        {'rate': 'edge', 'major': 'at', 'crit': 0, 'sign': 'approved', 'docs': 'complete', 'run': 40},
    ]},
]

ORDERS = [
    ['name', 'run', 'passed', 'crit', 'major', 'minor', 'sign', 'docs'],
    ['name', 'sign', 'docs', 'passed', 'run', 'minor', 'major', 'crit'],
    ['name', 'docs', 'sign', 'major', 'minor', 'crit', 'passed', 'run'],
    ['name', 'crit', 'run', 'sign', 'minor', 'passed', 'docs', 'major'],
    ['name', 'run', 'crit', 'passed', 'minor', 'major', 'sign', 'docs'],
    ['name', 'minor', 'passed', 'docs', 'run', 'major', 'sign', 'crit'],
    ['name', 'run', 'passed', 'minor', 'crit', 'major', 'sign', 'docs'],
    ['name', 'minor', 'crit', 'passed', 'major', 'run', 'docs', 'sign'],
    ['name', 'sign', 'run', 'minor', 'docs', 'crit', 'passed', 'major'],
    ['name', 'major', 'docs', 'passed', 'crit', 'sign', 'minor', 'run'],
]
RUN_VERBS = ['executed', 'logged', 'entered', 'posted', 'counted', 'measured', 'captured', 'written', 'reported', 'finished']
PASS_VERBS = ['recorded', 'logged', 'captured', 'entered', 'measured', 'counted', 'written', 'posted', 'reported', 'finished']
AT_WORDS = ['fixed at', 'set at', 'held at', 'kept at', 'left at', 'put at', 'marked at', 'noted at', 'cited at', 'shown at']
STD_WORDS = ['reported', 'fixed at', 'set at', 'listed as', 'given as', 'shown as', 'marked at', 'noted as', 'cited as', 'put at']
SEPS = [NL, '; ', NL, NL, ', ', ' / ', NL, ' | ', '. ', NL]
GAPS = [NL + NL, NL, NL + NL, NL + NL, NL, NL, NL + NL, NL, NL, NL + NL]


class Bag:
    def __init__(self, seed, n):
        self.buf = hashlib.sha256(('{0}-{1}'.format(seed, n)).encode()).digest()
        self.at = 0

    def k(self, m):
        n = 0
        for _ in range(4):
            if self.at >= len(self.buf):
                self.buf = hashlib.sha256(self.buf).digest()
                self.at = 0
            n = (n << 8) | self.buf[self.at]
            self.at += 1
        return n % m


def passed_for(run, min10, mode):
    need = (min10 * run + 999) // 1000
    got = {'edge': need, 'under': need - 1, 'all': run, 'none': 0}[mode]
    if got < 0 or got > run or run < 1:
        raise ValueError((run, min10, mode, got))
    return got


def major_for(maxm, mode):
    if mode == 'zero':
        return 0
    if mode == 'at':
        return maxm
    if mode == 'over':
        return maxm + 1
    if mode == 'below':
        return 0 if maxm == 0 else maxm - 1
    raise ValueError(mode)


def pct_fact(min10):
    return min10 // 10 if min10 % 10 == 0 else min10 / 10


def pct_text(min10, style):
    body = str(min10 // 10) if min10 % 10 == 0 else '{0:.1f}'.format(min10 / 10)
    if style == 'symbol':
        return body + '%'
    return body + ' percent'


def fmt_int(n, commas):
    if commas and n >= 1000:
        return '{0:,}'.format(n)
    return str(n)


def pick_names(bag, k, project, recipient):
    pool = NAMES[:]
    for i in range(len(pool) - 1, 0, -1):
        j = bag.k(i + 1)
        pool[i], pool[j] = pool[j], pool[i]
    chosen = []
    for name in pool:
        if name in project or name in recipient or project in name or recipient in name:
            continue
        if any(name in have or have in name for have in chosen):
            continue
        chosen.append(name)
        if len(chosen) == k:
            return chosen
    while len(chosen) < k:
        spare = 'Spare Register {0}'.format(SERIAL[len(chosen)])
        chosen.append(spare)
    return chosen


def field_map(item, style):
    run_verb = RUN_VERBS[style]
    pass_verb = PASS_VERBS[style]
    at_word = AT_WORDS[style]
    return {
        'name': item['name'],
        'run': 'tests run {0} {1}'.format(run_verb, item['run_s']),
        'passed': 'tests passed {0} {1}'.format(pass_verb, item['pass_s']),
        'crit': 'open critical defects {0} {1}'.format(at_word, item['crit_s']),
        'major': 'open major defects {0} {1}'.format(at_word, item['maj_s']),
        'minor': 'minor defects {0} {1}'.format(at_word, item['minor_s']),
        'sign': item['sign_cue'],
        'docs': item['doc_cue'],
    }


def one_item(item, style):
    fields = field_map(item, style)
    body = SEPS[style].join(fields[key] for key in ORDERS[style])
    if style == 2:
        return 'Motion on ' + body
    if style == 3:
        return 'Jacket sheet ' + body
    if style == 6:
        return NL.join([
            'QA bay on {0}: tests run executed {1} and tests passed recorded {2}.'.format(
                item['name'], item['run_s'], item['pass_s']),
            'Defect desk on {0}: minor defects fixed at {1}, open critical defects fixed at {2}, open major defects fixed at {3}.'.format(
                item['name'], item['minor_s'], item['crit_s'], item['maj_s']),
            'Release desk on {0}: {1}. {2}.'.format(item['name'], item['sign_cue'], item['doc_cue']),
        ])
    return body


def standard_line(pack, style):
    bridge = STD_WORDS[style]
    return (
        'Quality standard for this submission: minimum test pass rate {0} {1}, '
        'and maximum open major defects {0} {2}.'
    ).format(bridge, pack['pct'], pack['max_s'])


def frame(style, pack):
    who = 'Prepared by {0} on {1} in the {2}. Control word {3}. File mark {4}.'.format(
        pack['person'], pack['date'], pack['place'], pack['serial'], pack['code'])
    head = 'Project: {0}{1}Submit to: {2}'.format(pack['project'], NL, pack['recipient'])
    if style == 0:
        title = 'TRANSMITTAL-MEMO'
        lead = (
            'This memorandum submits the project deliverables for acceptance. '
            'Apply the quality standard to every line in the order printed. '
            'Minor defects are context only and do not set the major-defect cap.'
        )
        close = 'End of transmittal. The register order is the package order.'
        std_after = False
    elif style == 1:
        title = 'MAILBOX-NOTE'
        lead = (
            'From: {0}. Sent: {1}. '
            'This mailbox note submits the project deliverables after the quality standard is applied. '
            'Read the register first. The quality standard follows it. Minor defects are context only.'
        ).format(pack['person'], pack['date'])
        close = 'The mailbox copy is the submission of record.'
        std_after = True
    elif style == 2:
        title = 'GATE-MINUTES'
        lead = (
            'Attendance includes {0}. '
            'The board met to submit project deliverables while ensuring adherence to the quality standard. '
            'The clerk read each motion in package order. Minor defects were noted and then set aside.'
        ).format(pack['person'])
        close = 'The board adjourned. No verbal waiver was granted.'
        std_after = False
    elif style == 3:
        title = 'WORK-JACKET'
        lead = (
            'Jacket opened at the {0}. '
            'This work jacket is how the team submits the project deliverables under the quality standard. '
            'Sheets stay in jacket order. Minor defects are written down so they are not confused with the major-defect cap.'
        ).format(pack['place'])
        close = 'Jacket closed. The sheet stack is the submission.'
        std_after = False
    elif style == 4:
        title = 'CODEBOOK-EXTRACT'
        lead = (
            'This extract supports submission of the project deliverables and the check against the quality standard. '
            'Each row is one deliverable, top to bottom. A comma and a space separate fields. '
            'Minor defects are context only.'
        )
        close = 'End of extract. Do not sort the rows.'
        std_after = False
    elif style == 5:
        title = 'ACCEPTANCE-WORKSHEET'
        lead = (
            'Worksheet owner {0}. Bay {1}. '
            'This worksheet is filled out to submit project deliverables that meet the quality standard. '
            'Entries stay in package order. Minor defects are noted and then ignored for the cap.'
        ).format(pack['person'], pack['place'])
        close = 'Blank space under the last entry is not another deliverable.'
        std_after = False
    elif style == 6:
        title = 'TRACKER-THREAD'
        lead = (
            'Opened from the {0}. '
            'This thread was started to submit the project deliverables without missing the quality standard. '
            'Posts for one deliverable stay together, and deliverables stay in package order. Minor defects are context only.'
        ).format(pack['place'])
        close = 'Thread locked after the register posts.'
        std_after = False
    elif style == 7:
        title = 'GRID-PRINTOUT'
        lead = (
            'Printed for {0}. '
            'This grid is attached to the submission of project deliverables for a quality-standard review. '
            'Read rows from top to bottom and cells from left to right. Minor defects are context only.'
        ).format(pack['person'])
        close = 'End of printout. An empty row is not a deliverable.'
        std_after = False
    elif style == 8:
        title = 'SOW-SCHEDULE'
        lead = (
            'Scheduler {0} published this for the {1}. '
            'This schedule is what the team uses to submit project deliverables and show adherence to the quality standard. '
            'Narrative lines follow package order. The quality standard is printed after those lines. Minor defects are context only.'
        ).format(pack['person'], pack['place'])
        close = 'Earlier drafts of this schedule are void.'
        std_after = True
    else:
        title = 'RELEASE-LETTER'
        lead = (
            'This letter submits the project deliverables and cites the quality standard they were checked against. '
            'The appendix lists them in package order. Minor defects are context only.'
        )
        close = 'Respectfully, {0}, {1}.'.format(pack['person'], pack['place'])
        std_after = False
    register = GAPS[style].join(one_item(item, style) for item in pack['items'])
    std = standard_line(pack, style)
    parts = [title, who, lead, head]
    if std_after:
        parts.extend(['Register', register, std, close])
    else:
        parts.extend([std, 'Register', register, close])
    return NL.join(parts)


def build_row(seed, i):
    bag = Bag('{0}#{1}'.format(seed, SAMPLE), i)
    sc = SCENARIOS[i % len(SCENARIOS)]
    style = i % 10
    org = ORGS[bag.k(len(ORGS))]
    job = JOBS[bag.k(len(JOBS))]
    desk = DESKS[bag.k(len(DESKS))]
    project = '{0} {1}'.format(org, job)
    recipient = '{0} {1}'.format(org, desk)
    names = pick_names(bag, len(sc['items']), project, recipient)
    deliverables = []
    shown = []
    for spec, name in zip(sc['items'], names):
        run = spec['run']
        passed = passed_for(run, sc['min10'], spec['rate'])
        major = major_for(sc['maxm'], spec['major'])
        crit = spec['crit']
        minor = 81 + bag.k(8)
        deliverables.append({
            'name': name,
            'tests_run': run,
            'tests_passed': passed,
            'critical_defects': crit,
            'major_defects': major,
            'signoff': spec['sign'],
            'documentation': spec['docs'],
        })
        shown.append({
            'name': name,
            'run_s': fmt_int(run, sc['commas']),
            'pass_s': fmt_int(passed, sc['commas']),
            'crit_s': str(crit),
            'maj_s': str(major),
            'minor_s': str(minor),
            'sign_cue': SIG[spec['sign']],
            'doc_cue': DOC[spec['docs']],
        })
    day = 3 + bag.k(25)
    code = ''.join(LETTERS[bag.k(24)] for _ in range(4))
    pack = {
        'project': project,
        'recipient': recipient,
        'pct': pct_text(sc['min10'], sc['pct']),
        'max_s': str(sc['maxm']),
        'person': PEOPLE[bag.k(len(PEOPLE))],
        'date': '{0} {1} 2026'.format(day, MONTHS[bag.k(12)]),
        'place': BAYS[bag.k(len(BAYS))],
        'serial': SERIAL[style],
        'code': code,
        'items': shown,
    }
    facts = {
        'project_name': project,
        'recipient': recipient,
        'min_pass_rate_percent': pct_fact(sc['min10']),
        'max_major_defects': sc['maxm'],
        'deliverables': deliverables,
    }
    return {'id': 'v-t315-{0:02d}'.format(i), 'sample_no': SAMPLE, 'input': frame(style, pack), 'facts': facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for i in range(args.per_task):
        print(json.dumps(build_row(args.seed, i), ensure_ascii=False))


if __name__ == '__main__':
    main()
