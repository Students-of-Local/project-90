import argparse
import hashlib
import json
import sys

SAMPLE_NO = 369

POOLS = {
    ('percent', 'higher_better'): (
        ('AC-410', 'Privileged Access Review', 'Accounts reviewed on time'),
        ('AT-422', 'Security Awareness Training', 'Staff current on training'),
        ('CA-431', 'Continuous Monitoring Program', 'Sensors reporting'),
        ('CM-448', 'Component Inventory', 'Inventory accuracy'),
        ('IA-455', 'Authenticator Management', 'Stale authenticators removed'),
        ('SC-467', 'Stored Data Protection', 'Encryption coverage'),
        ('SI-473', 'System Monitoring', 'Detection rule coverage'),
        ('MP-486', 'Media Sanitization', 'Devices sanitized on time'),
    ),
    ('percent', 'lower_better'): (
        ('AC-512', 'Logon Attempt Control', 'Failed logon share'),
        ('SI-528', 'Malicious Code Protection', 'Hosts missing signature updates'),
        ('AT-534', 'Role Based Training', 'Overdue role training share'),
        ('CA-549', 'Security Assessment', 'Controls failing retest'),
    ),
    ('hours', 'lower_better'): (
        ('SI-610', 'Flaw Remediation', 'Critical patch time'),
        ('IR-624', 'Incident Handling', 'Mean time to contain'),
        ('IR-638', 'Incident Reporting', 'Report filing time'),
        ('AU-641', 'Event Logging', 'Logging gap length'),
        ('IR-657', 'Incident Monitoring', 'Triage wait time'),
    ),
    ('days', 'lower_better'): (
        ('RA-710', 'Vulnerability Scanning', 'Scan cycle time'),
        ('AU-726', 'Audit Log Review', 'Log review lag'),
        ('CP-733', 'Contingency Plan Testing', 'Restore test age'),
        ('CP-748', 'Contingency Planning', 'Plan review age'),
        ('CA-752', 'Milestone Tracking', 'Open item age'),
    ),
    ('count', 'higher_better'): (
        ('IR-810', 'Response Testing', 'Drills completed'),
        ('CA-824', 'Penetration Testing', 'Tests finished'),
        ('SC-837', 'Boundary Protection', 'Probes blocked at the boundary'),
        ('IR-845', 'Response Plan Exercise', 'Tabletop exercises held'),
    ),
    ('count', 'lower_better'): (
        ('AC-860', 'Least Privilege Check', 'Excess entitlements found'),
        ('CM-872', 'Baseline Configuration', 'Open drift findings'),
        ('PS-884', 'External Personnel Security', 'Vendor reviews overdue'),
        ('PE-891', 'Physical Access Monitoring', 'Badge anomalies open'),
        ('SI-906', 'Software Integrity', 'Unsigned packages found'),
        ('AC-918', 'Remote Access Control', 'Sessions without MFA'),
    ),
}

# Each slot is unit, direction, band, force.
# band 0 is better than the target, 1 is on the target, 2 is between the target
# and the red line, 3 is on the red line, 4 is worse than the red line.
PLANS = (
    (
        ('percent', 'higher_better', 0, ''),
        ('hours', 'lower_better', 1, ''),
        ('count', 'lower_better', 2, ''),
    ),
    (
        ('percent', 'lower_better', 3, ''),
        ('days', 'lower_better', 4, ''),
        ('count', 'higher_better', 0, ''),
    ),
    (
        ('percent', 'higher_better', 2, ''),
        ('days', 'lower_better', 4, ''),
        ('hours', 'lower_better', 0, ''),
        ('count', 'higher_better', 3, ''),
    ),
    (
        ('count', 'lower_better', 1, ''),
        ('percent', 'higher_better', 2, ''),
        ('hours', 'lower_better', 4, ''),
    ),
    (
        ('days', 'lower_better', 3, ''),
        ('percent', 'lower_better', 0, ''),
        ('count', 'lower_better', 4, 'big'),
        ('percent', 'higher_better', 1, ''),
    ),
    (
        ('hours', 'lower_better', 2, ''),
        ('count', 'higher_better', 0, ''),
        ('percent', 'higher_better', 4, ''),
        ('days', 'lower_better', 1, ''),
    ),
    (
        ('percent', 'higher_better', 1, ''),
        ('count', 'lower_better', 0, 'zero_good'),
        ('hours', 'lower_better', 3, ''),
        ('days', 'lower_better', 2, ''),
        ('percent', 'lower_better', 4, ''),
    ),
    (
        ('count', 'higher_better', 4, 'zero_bad'),
        ('hours', 'lower_better', 0, ''),
        ('percent', 'higher_better', 3, ''),
    ),
    (
        ('days', 'lower_better', 1, ''),
        ('count', 'lower_better', 3, ''),
        ('percent', 'higher_better', 4, ''),
        ('hours', 'lower_better', 2, ''),
    ),
    (
        ('percent', 'lower_better', 2, ''),
        ('hours', 'lower_better', 1, ''),
        ('count', 'higher_better', 3, ''),
        ('days', 'lower_better', 0, ''),
        ('percent', 'higher_better', 4, ''),
    ),
)

HIGHER_CUES = ('at least', '>=', 'minimum', 'higher is better')
LOWER_CUES = ('at most', '<=', 'maximum', 'lower is better', 'no more than')

PLACES = (
    'North Yard Plant', 'Harbor Office', 'Cedar Clinic', 'West Range Depot',
    'Lakeside Mill', 'Oak Ridge Campus', 'Pine Street Lab', 'South Wharf Terminal',
    'Maple Court Annex', 'Iron Gate Warehouse',
)
RECORDERS = (
    'J Hale', 'R Okonkwo', 'S Patel', 'M Alvarez', 'T Nguyen',
    'P Brooks', 'L Ibrahim', 'C Novak', 'D Shah', 'K Moreau',
)
WINDOWS = (
    'spring operating quarter', 'March close', 'first production week',
    'harvest shutdown', 'October book close', 'night shift cycle',
    'renewal season', 'inventory freeze', 'storm recovery', 'midyear review',
)
SEQ = (
    'ash', 'bay', 'cob', 'dew', 'elm', 'fir', 'gum', 'hay', 'ivy', 'jay',
    'koi', 'lea', 'mow', 'nib', 'oak', 'pea', 'rib', 'sprig', 'tar', 'urn',
    'vat', 'wax', 'yew', 'zed', 'arc', 'bluff', 'crag', 'dale', 'ford', 'glen',
)
SOURCES = {
    'percent': 'taken from the compliance workbook',
    'hours': 'taken from the operations queue',
    'days': 'taken from the scheduling roster',
    'count': 'taken from the ticket ledger',
}

GENRES = (
    {
        'open': (
            'MEMO\n'
            'To: Control steering group at {place}\n'
            'From: {recorder}, security engineering\n'
            'Subject: {window} control quality\n'
            'Owners filed the indicator sheet for {place}. '
            'Judge control quality from the indicator rows on this memo. '
            'File token {token}.'
        ),
        'note': 'Owner prose was filed beside this memo and is not a substitute for the sheet.',
        'close': 'End of memo. Copies to the steering group and the site lead.',
        'order': ('name', 'id', 'ind', 'meas', 'tgt', 'red'),
        'joiner': ', ',
        'meas': 'measured result',
        'tgt': 'target',
        'tail': 'as entered on the owner workbook for this site',
    },
    {
        'open': (
            'INTERNAL AUDIT WORKPAPER\n'
            'Site: {place}\n'
            'Recorder: {recorder}\n'
            'Window: {window}\n'
            'Purpose: read each security control from its performance indicator and judge quality. '
            'File token {token}.'
        ),
        'note': 'Sampling notes sit in the prior binder and carry no figures.',
        'close': 'End of workpaper. Tick marks stay in the audit file.',
        'order': ('ind', 'meas', 'red', 'tgt', 'name', 'id'),
        'joiner': ' | ',
        'meas': 'observed result',
        'tgt': 'objective',
        'tail': 'as copied from the audit binder for this site',
    },
    {
        'open': (
            'OPERATIONS SCORECARD TRANSMITTAL\n'
            '{recorder} sends this scorecard for {place} covering the {window}. '
            'Use the indicator rows to assess control quality. '
            'File token {token}.'
        ),
        'note': 'A retired control was dropped before this scorecard was sent.',
        'close': 'End of transmittal. The board copy follows by courier.',
        'order': ('id', 'meas', 'ind', 'name', 'tgt', 'red'),
        'joiner': ', ',
        'meas': 'recorded result',
        'tgt': 'goal',
        'tail': 'as posted on the operations board for this site',
    },
    {
        'open': (
            'RISK COMMITTEE APPENDIX\n'
            'Packet for {place}, prepared by {recorder}, covering the {window}. '
            'The appendix holds the indicator rows the committee will use when it weighs control quality. '
            'File token {token}.'
        ),
        'note': 'The oral briefing is not attached.',
        'close': 'End of appendix. The committee clerk keeps the original.',
        'order': ('name', 'ind', 'red', 'id', 'meas', 'tgt'),
        'joiner': ', ',
        'meas': 'period result',
        'tgt': 'target',
        'tail': 'as read into the committee packet for this site',
    },
    {
        'open': (
            'PLANT SECURITY REGISTER EXTRACT\n'
            'Register office: {place}\n'
            'Clerk: {recorder}\n'
            'Cycle: {window}\n'
            'Each register row is one security control and its performance indicator. '
            'File token {token}.'
        ),
        'note': 'Handwritten margin notes on the bound volume were not copied.',
        'close': 'End of extract. The register office keeps the bound volume.',
        'order': ('id', 'name', 'red', 'ind', 'tgt', 'meas'),
        'joiner': ' | ',
        'meas': 'sheet result',
        'tgt': 'objective',
        'tail': 'as lifted from the plant register for this site',
    },
    {
        'open': (
            'DUTY LOG, SECURITY OPERATIONS DESK\n'
            'Desk: {place}\n'
            'Watch lead: {recorder}\n'
            'Watch: {window}\n'
            'The log carries the indicator rows for a quality read on the controls. '
            'File token {token}.'
        ),
        'note': 'Radio chatter during the watch is not transcribed here.',
        'close': 'End of log. The desk files the watch copy.',
        'order': ('meas', 'ind', 'name', 'id', 'tgt', 'red'),
        'joiner': ', ',
        'meas': 'logged result',
        'tgt': 'goal',
        'tail': 'as written in the duty log for this site',
    },
    {
        'open': (
            'PLAN OF ACTION BINDER SHEET\n'
            'Binder location: {place}\n'
            'Keeper: {recorder}\n'
            'Span: {window}\n'
            'The sheet lists security controls with the performance indicators used to judge quality. '
            'File token {token}.'
        ),
        'note': 'Closed milestones from an earlier year are stored in another binder.',
        'close': 'End of binder sheet. The milestone keeper shelves it.',
        'order': ('tgt', 'name', 'meas', 'red', 'ind', 'id'),
        'joiner': ', ',
        'meas': 'workbook result',
        'tgt': 'target',
        'tail': 'as saved with the milestone binder for this site',
    },
    {
        'open': (
            'CONTROL OWNER ATTESTATION\n'
            'Site named {place}\n'
            'Attestor: {recorder}\n'
            'Span covered: {window}\n'
            'The attestor copied the indicator rows so quality of the security controls can be judged. '
            'File token {token}.'
        ),
        'note': 'The attestor initialed the cover only.',
        'close': 'End of attestation. The owner keeps a signed copy.',
        'order': ('name', 'tgt', 'ind', 'red', 'meas', 'id'),
        'joiner': ' | ',
        'meas': 'stated result',
        'tgt': 'objective',
        'tail': 'as sworn on the owner attestation for this site',
    },
    {
        'open': (
            'CONTINUOUS MONITORING EXPORT\n'
            'Feed source: {place}\n'
            'Exporter: {recorder}\n'
            'Slice: {window}\n'
            'Narrative cover, then the indicator rows an engineer uses to assess control quality. '
            'File token {token}.'
        ),
        'note': 'Feed heartbeats are omitted from this export.',
        'close': 'End of export. The feed archive keeps the raw slice.',
        'order': ('red', 'id', 'meas', 'name', 'ind', 'tgt'),
        'joiner': ', ',
        'meas': 'filed result',
        'tgt': 'goal',
        'tail': 'as pulled from the monitoring export for this site',
    },
    {
        'open': (
            'PROGRAM OFFICE ASSESSMENT PACKET\n'
            'Office served: {place}\n'
            'Liaison: {recorder}\n'
            'Season: {window}\n'
            'The packet asks for a quality assessment of the security controls from the performance indicators in the rows. '
            'File token {token}.'
        ),
        'note': 'Budget commentary from the liaison is stored separately.',
        'close': 'End of packet. The program office keeps the liaison copy.',
        'order': ('ind', 'tgt', 'name', 'red', 'id', 'meas'),
        'joiner': ' | ',
        'meas': 'sample result',
        'tgt': 'target',
        'tail': 'as attached to the program request for this site',
    },
)


def draw(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:4], 'big')


def choose(seed, n, pool, used):
    start = draw(seed, n) % len(pool)
    for step in range(len(pool)):
        cand = pool[(start + step) % len(pool)]
        if cand[0] not in used:
            used.add(cand[0])
            return cand
    raise RuntimeError('pool exhausted')


def climb(target, red, band, e):
    gap = target - red
    if gap < 2:
        red = target - 2
        gap = 2
    if band == 0:
        return target + 1 + (e % 3), red
    if band == 1:
        return target, red
    if band == 2:
        return red + 1 + (e % (gap - 1)), red
    if band == 3:
        return red, red
    measured = red - 1 - (e % 3)
    if measured < 0:
        measured = 0
    return measured, red


def fall(target, red, band, e):
    gap = red - target
    if gap < 2:
        red = target + 2
        gap = 2
    if band == 0:
        measured = target - 1 - (e % 3)
        if measured < 0:
            measured = 0
        return measured, red
    if band == 1:
        return target, red
    if band == 2:
        return target + 1 + (e % (gap - 1)), red
    if band == 3:
        return red, red
    return red + 1 + (e % 4), red


def metrics(unit, direction, band, e, force):
    if force == 'zero_good':
        return 0, 4, 9
    if force == 'zero_bad':
        return 0, 5, 2
    if force == 'big':
        return 1240, 6, 18
    if force:
        raise RuntimeError('force')
    if unit == 'percent' and direction == 'higher_better':
        target = 90 + (e % 8)
        red = target - (6 + ((e // 8) % 5))
        measured, red = climb(target, red, band, e)
        return measured, target, red
    if unit == 'percent' and direction == 'lower_better':
        target = 4 + (e % 5)
        red = target + (6 + ((e // 8) % 5))
        measured, red = fall(target, red, band, e)
        return measured, target, red
    if unit == 'hours':
        target = 8 + (e % 16)
        red = target + (8 + ((e // 8) % 6))
        measured, red = fall(target, red, band, e)
        return measured, target, red
    if unit == 'days':
        target = 6 + (e % 8)
        red = target + (5 + ((e // 8) % 4))
        measured, red = fall(target, red, band, e)
        return measured, target, red
    if unit == 'count' and direction == 'higher_better':
        target = 5 + (e % 4)
        red = target - (2 + ((e // 8) % 2))
        measured, red = climb(target, red, band, e)
        return measured, target, red
    if unit == 'count' and direction == 'lower_better':
        target = 3 + (e % 5)
        red = target + (4 + ((e // 8) % 4))
        measured, red = fall(target, red, band, e)
        return measured, target, red
    raise RuntimeError('unit')


def unit_phrase(unit, indicator, k):
    if unit == 'percent':
        return ('%', 'percent')[k % 2]
    if unit == 'hours':
        return ('hours', 'hrs')[k % 2]
    if unit == 'days':
        return 'days'
    if 'events' in indicator:
        return 'events'
    if 'items' in indicator:
        return 'items'
    return ('count', 'items', 'incidents')[k % 3]


def dir_phrase(direction, k):
    options = HIGHER_CUES if direction == 'higher_better' else LOWER_CUES
    return options[k % len(options)]


def show(value, grouped):
    if grouped:
        return format(value, ',')
    return str(value)


def boundary(ch):
    return not (ch.isalnum() or ch == '_')


def appears(text, phrase):
    if not phrase or not phrase.strip():
        return False
    start = 0
    size = len(phrase)
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before = text[at - 1] if at else ' '
        after_at = at + size
        after = text[after_at] if after_at < len(text) else ' '
        if boundary(before) and boundary(after):
            return True
        start = at + 1


def render(genre, ctrl, u_cue, d_cue):
    meas_txt = show(ctrl['measured'], ctrl['measured'] == 1240)
    if u_cue == '%':
        meas = genre['meas'] + ' ' + meas_txt + ' %'
    else:
        meas = genre['meas'] + ' ' + meas_txt + ' ' + u_cue
    tgt = genre['tgt'] + ' ' + d_cue + ' ' + show(ctrl['target'], False)
    red = 'red line ' + show(ctrl['red_line'], False)
    bits = {
        'name': ctrl['control_name'],
        'id': ctrl['control_id'],
        'ind': 'indicator ' + ctrl['indicator'],
        'meas': meas,
        'tgt': tgt,
        'red': red,
    }
    core = genre['joiner'].join(bits[key] for key in genre['order'])
    source = SOURCES[ctrl['unit']]
    return core + ', ' + source + ', ' + genre['tail'] + '.'


def check_line(line):
    if not line.endswith('.'):
        raise RuntimeError('ending')
    body = line[:-1]
    if '.' in body or ';' in body or '!' in body or '?' in body or '\n' in body:
        raise RuntimeError('punctuation')


def check_stated(line, ctrl, u_cue, d_cue):
    if not appears(line, ctrl['control_id']):
        raise RuntimeError('id')
    if not appears(line, ctrl['control_name']):
        raise RuntimeError('name')
    if not appears(line, ctrl['indicator']):
        raise RuntimeError('indicator')
    if not appears(line.lower(), u_cue.lower()):
        raise RuntimeError('unit')
    if not appears(line.lower(), d_cue.lower()):
        raise RuntimeError('direction')
    grouped = ctrl['measured'] == 1240
    if not appears(line, show(ctrl['measured'], grouped)):
        raise RuntimeError('measured')
    if not appears(line, show(ctrl['target'], False)):
        raise RuntimeError('target')
    if not appears(line, show(ctrl['red_line'], False)):
        raise RuntimeError('red')


def token_for(index):
    word = SEQ[index % len(SEQ)]
    if index < len(SEQ):
        return word
    return word + ' ' + SEQ[(index // len(SEQ)) % len(SEQ)]


def assemble(genre, index, seed, lines):
    place = PLACES[(index + draw(seed, 11)) % len(PLACES)]
    recorder = RECORDERS[(index + draw(seed, 12)) % len(RECORDERS)]
    window = WINDOWS[(index + draw(seed, 13)) % len(WINDOWS)]
    head = genre['open'].format(
        place=place,
        recorder=recorder,
        window=window,
        token=token_for(index),
    )
    return head + '\n' + genre['note'] + '\n' + '\n'.join(lines) + '\n' + genre['close'] + '\n'


def build_row(seed, index):
    genre = GENRES[index % len(GENRES)]
    plan = PLANS[index % len(PLANS)]
    needed = {'name', 'id', 'ind', 'meas', 'tgt', 'red'}
    if set(genre['order']) != needed or len(genre['order']) != 6:
        raise RuntimeError('order')
    used = set()
    controls = []
    lines = []
    for j, slot in enumerate(plan):
        unit, direction, band, force = slot
        picked = choose(seed, index * 100 + j, POOLS[(unit, direction)], used)
        measured, target, red = metrics(
            unit, direction, band, draw(seed, index * 100 + 20 + j), force,
        )
        if type(measured) is not int or type(target) is not int or type(red) is not int:
            raise RuntimeError('type')
        if measured < 0 or target < 0 or red < 0:
            raise RuntimeError('sign')
        if direction == 'higher_better' and not red < target:
            raise RuntimeError('bounds')
        if direction == 'lower_better' and not target < red:
            raise RuntimeError('bounds')
        u_cue = unit_phrase(unit, picked[2], draw(seed, index * 100 + 40 + j))
        d_cue = dir_phrase(direction, draw(seed, index * 100 + 60 + j))
        ctrl = {
            'control_id': picked[0],
            'control_name': picked[1],
            'indicator': picked[2],
            'unit': unit,
            'direction': direction,
            'measured': measured,
            'target': target,
            'red_line': red,
        }
        line = render(genre, ctrl, u_cue, d_cue)
        check_line(line)
        check_stated(line, ctrl, u_cue, d_cue)
        controls.append(ctrl)
        lines.append(line)
    text = assemble(genre, index, seed, lines)
    for line in lines:
        if line not in text:
            raise RuntimeError('missing line')
    return {
        'id': 'v-t369-%02d' % index,
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {'controls': controls},
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args(argv)
    if args.per_task < 1:
        return 2
    rows = [build_row(args.seed, i) for i in range(args.per_task)]
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
