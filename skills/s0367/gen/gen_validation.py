"""Blind validation cases for penetration-test finding write-ups."""

import argparse
import datetime
import hashlib
import json

SAMPLE_NO = 367

CLIENTS = [
    'Bramble Cartage Co',
    'Larkspur Municipal Credit',
    'Fieldstone Clinic Group',
    'Copperline Grocers',
    'Westmill Tooling Ltd',
    'Sable Harbor Logistics',
    'Ivy Court Hotels',
    'Redcedar School Board',
    'Pylon Grain Exchange',
    'Harlan Civic Water',
]

ASSETS = [
    'billing.westmill.internal',
    'vpn.fieldstone.lab',
    'hrportal.larkspur.example',
    'files.copperline.test',
    'api.sableharbor.internal',
    'guest.ivycourt.lab',
    'view.redcedar.example',
    'trade.pylon.internal',
    'meter.harlan.example',
    'yard.bramble.internal',
    'mail.westmill.example',
    'wiki.larkspur.lab',
]

TITLES = [
    'Default admin password on the jump host',
    'Stored cross-site scripting in the invoice note',
    'SQL injection through the yard search box',
    'Directory listing on the public uploads share',
    'Missing lockout on the staff sign-in form',
    'Cleartext service secret in the repo mirror',
    'Outdated cipher suite on the mail gateway',
    'Insecure direct object reference on statements',
    'Verbose debug page left on the staging node',
    'Clickjacking on the payment confirmation view',
    'Server-side request forgery in the webhook tester',
    'Weak password policy on vendor accounts',
    'Unquoted service path on the file server',
    'Exposed heap dump on the metrics listener',
    'Redirect after logout on the member site',
    'Missing cookie flags on the session token',
]

PEOPLE = [
    'Mara Quinn', 'Owen Pike', 'Tess Lang', 'Ivo Marsh', 'Nell Cho',
    'Carl Bemis', 'Ruth Adey', 'Hugo Pell', 'Nina Voss', 'Evan Crowe',
    'Paul Singh', 'Leah Ortiz', 'Mark Feldman', 'Cora Bennett', 'Seth Adler',
    'Joan Briggs', 'Tony Ellis', 'Vera Shah', 'Adam Croft', 'Lily Nguyen',
]

STEPS = [
    'Browse to the admin path on the affected host while signed in with the lab account.',
    'Submit the vendor default pair into the sign-in form and record the session cookie.',
    'Reload the same view with a different staff account and compare both records.',
    'Save a script fragment in the free-text field and return to the list.',
    'Call the export route while swapping the object key for a different staff member.',
    'Read the error body the server returns and keep the response headers.',
]

MARKS = [
    'markalpha', 'markbravo', 'markcharlie', 'markdelta', 'markecho',
    'markfoxtrot', 'markgolf', 'markhotel', 'markindia', 'markjuliet',
]

SEV_VALUES = ['critical', 'high', 'medium', 'low', 'informational']
STATUS_VALUES = ['open', 'remediated', 'accepted_risk', 'false_positive']

SEV_CUES = {
    'critical': ['critical', 'sev 1'],
    'high': ['high', 'sev 2'],
    'medium': ['medium', 'moderate', 'sev 3'],
    'low': ['low', 'sev 4'],
    'informational': ['informational', 'info', 'sev 5'],
}
STATUS_CUES = {
    'open': ['open', 'unresolved'],
    'remediated': ['remediated', 'fixed'],
    'accepted_risk': ['accepted risk', 'risk accepted'],
    'false_positive': ['false positive', 'not reproducible'],
}
RETEST_CUES = {
    'yes': ['retest passed', 'retested: yes'],
    'no': ['not retested', 'retested: no'],
}
CVSS = {
    'critical': ['9.0', '9.1', '9.4', '9.6', '9.9', '10.0'],
    'high': ['7.1', '7.2', '7.4', '7.6', '8.0', '8.2', '8.6', '8.8'],
    'medium': ['4.3', '4.7', '5.0', '5.4', '5.6', '6.1', '6.5', '6.8'],
    'low': ['2.0', '2.4', '2.6', '3.0', '3.3', '3.5', '3.7'],
    'informational': ['0.0', '0.1'],
}

COUNTS = [1, 2, 2, 3, 3, 4, 2, 4, 1, 3]
PREFIXES = ['PT-', 'FND-', 'VLN-', 'ISSUE-', 'PEN-', 'OBS-', 'WF-', 'RPT-', 'H-', 'BUG-']
SEPS = ['Issue', 'Card', 'Item', 'Sheet', 'Slip', 'Entry', 'Block', 'Record', 'Case', 'Row']
LETTERS = 'ABCD'

ID_LABELS = [
    'Record id', 'Ticket', 'Finding key', 'Observation key', 'Issue key',
    'Work item', 'Case tag', 'Ref', 'Entry', 'Control key',
]
TITLE_LABELS = [
    'Issue name', 'Heading', 'Summary line', 'Finding title', 'Problem name',
    'Write-up line', 'Condition', 'Title line', 'Subject line', 'Fault name',
]
ASSET_LABELS = [
    'Target host', 'System', 'Affected asset', 'Host', 'Application',
    'Scope target', 'Where seen', 'Asset name', 'Node', 'In-scope item',
]
SEV_LABELS = [
    'Rating', 'Grade', 'Rating mark', 'Class', 'Band',
    'Rank', 'Level word', 'Seriousness', 'Rating word', 'Grade word',
]
STATUS_LABELS = [
    'Disposition', 'Outcome', 'State', 'Call', 'Resolution word',
    'Status word', 'Handling', 'Decision', 'Closure word', 'Result word',
]
STEP_LABELS = [
    'Reproduction steps', 'Steps walked', 'How to repeat', 'Walkthrough', 'Repeat sequence',
    'Tester steps', 'Reproduction', 'Path to repeat', 'Step list', 'What was done',
]
RETEST_LABELS = [
    'Next check', 'Later check', 'Verification', 'Second look', 'Check note',
    'Check-back', 'Confirm line', 'Later note', 'Pass line', 'Note line',
]

ORDERS = [
    ['id', 'title', 'asset', 'sev', 'cvss', 'status', 'steps', 'retest'],
    ['sev', 'status', 'asset', 'cvss', 'id', 'title', 'retest', 'steps'],
    ['title', 'id', 'status', 'sev', 'asset', 'steps', 'cvss', 'retest'],
    ['asset', 'title', 'id', 'cvss', 'sev', 'status', 'retest', 'steps'],
    ['id', 'asset', 'sev', 'title', 'status', 'steps', 'retest', 'cvss'],
    ['status', 'title', 'sev', 'asset', 'id', 'cvss', 'steps', 'retest'],
    ['title', 'asset', 'status', 'id', 'sev', 'retest', 'cvss', 'steps'],
    ['sev', 'title', 'id', 'asset', 'cvss', 'steps', 'status', 'retest'],
    ['asset', 'id', 'title', 'status', 'cvss', 'sev', 'steps', 'retest'],
    ['id', 'sev', 'status', 'title', 'cvss', 'asset', 'retest', 'steps'],
]

EVIDENCE = [
    'Screenshot set is filed in the vault beside this card.',
    'Proxy history for this issue is stored with the engagement files.',
    'The tester kept the response capture with this card.',
    'Request and response samples sit in the evidence folder for this issue.',
    'A short screen recording is filed beside this card.',
    'The lab notes for this issue sit with the other captures.',
    'Raw tool output for this issue is in the vault.',
    'The working copy of the capture is stored with this card.',
    'Evidence images for this issue are in the vault.',
    'The packet keeps the capture next to this card.',
]

INTROS = [
    'The evidence screenshots stay in the vault. This memorandum is the source for the findings write-up. Scanner noise on the printers was left out of the cards under this note.',
    'Cards are dumped in the order the lead validated them.',
    'I am pasting each validated issue in the order we want them written up. The proxy captures stay in the vault.',
    'The room walked the validated issues in the order that comes next. Side comments about scheduling are not issues.',
    'Each worksheet that comes next is a validated issue. Blank rows were removed before this copy was made.',
    'Lead says the validated issues are pasted in write-up order. Earlier banter about lunch stays out of the write-up.',
    'The scope narrative is filed apart. Only the sheets in this annex go in the write-up.',
    'Body text recovered from the working packet. Page furniture repeats and is not an issue.',
    'Where a later pass is recorded, it is on that issue card. Extra issues were not added during the later pass.',
    'Issues are registered in write-up order. Draft wording that did not survive validation is not registered.',
]


class Bag:
    def __init__(self, seed, n):
        material = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
        chunks = [material]
        while len(chunks) * len(material) < 256:
            material = hashlib.sha256(material).digest()
            chunks.append(material)
        self.data = b''.join(chunks)
        self.at = 0

    def u(self, mod):
        value = int.from_bytes(self.data[self.at:self.at + 4], 'big')
        self.at += 4
        return value % mod


def client_line(style, client):
    variant = style % 5
    if variant == 0:
        return 'Prepared for ' + client + '.'
    if variant == 1:
        return 'Customer organisation ' + client + ' commissioned the exercise.'
    if variant == 2:
        return 'This packet belongs to ' + client + ' and stays in the engagement folder.'
    if variant == 3:
        return 'Addressee on the cover sheet: ' + client + '.'
    return 'The contracting party is ' + client + '.'


def date_line(style, end):
    variant = style % 5
    if variant == 0:
        return 'Last day on site was ' + end + '.'
    if variant == 1:
        return 'Testing finished on ' + end + ' after the agreed hours.'
    if variant == 2:
        return 'Final test date ' + end + ' is the close of the window.'
    if variant == 3:
        return 'Work on the targets stopped at the end of ' + end + '.'
    return 'The engagement calendar shows ' + end + ' as the final day.'


def roster_line(style, count, names):
    noun = 'tester' if count == 1 else 'testers'
    joined = ', '.join(names)
    shown = str(count)
    variant = style % 5
    if variant == 0:
        return 'Roster headcount ' + shown + ' ' + noun + '. Names on the bench: ' + joined + '.'
    if variant == 1:
        return 'People assigned: ' + shown + ' ' + noun + ' (' + joined + ').'
    if variant == 2:
        return 'The crew numbered ' + shown + ' ' + noun + ': ' + joined + '.'
    if variant == 3:
        return 'Bench size ' + shown + ' ' + noun + ' for this job, namely ' + joined + '.'
    return 'Assigned staff comes to ' + shown + ' ' + noun + '. They are ' + joined + '.'


def cvss_line(style, score):
    variant = style % 3
    if variant == 0:
        return (
            'Vector figure ' + score + ' on the CVSS base scale, copied from the calculator '
            'tape after the chain was confirmed on the staging copy.'
        )
    if variant == 1:
        return (
            'The calculator tape lists ' + score + ' as the base figure for this issue '
            'once the lab chain was confirmed.'
        )
    return (
        'Written beside the vector string is ' + score + ', which the tester copied onto '
        'the card after confirmation in the lab.'
    )


def steps_text(style, count):
    kind = style % 3
    lines = []
    for index in range(1, count + 1):
        sentence = STEPS[index - 1]
        if kind == 0:
            lines.append(str(index) + '. ' + sentence)
        elif kind == 1:
            lines.append('Step ' + str(index) + ': ' + sentence)
        else:
            lines.append('(' + str(index) + ') ' + sentence)
    return '\n'.join(lines)


def finding_text(style, item):
    fields = {
        'id': ID_LABELS[style] + ': ' + item['finding_id'],
        'title': TITLE_LABELS[style] + ': ' + item['title'],
        'asset': ASSET_LABELS[style] + ': ' + item['asset'],
        'sev': SEV_LABELS[style] + ': ' + item['sev_cue'],
        'status': STATUS_LABELS[style] + ': ' + item['status_cue'],
        'cvss': cvss_line(style, item['score_str']),
        'steps': STEP_LABELS[style] + ':\n' + steps_text(style, item['repro_steps_count']),
        'retest': RETEST_LABELS[style] + ': ' + item['ret_cue'],
    }
    lines = [fields[key] for key in ORDERS[style]]
    lines.append(EVIDENCE[style])
    return '\n'.join(lines)


def banner(style, client):
    if style == 0:
        return '\n'.join([
            'MEMORANDUM',
            'To: the report desk',
            'From: the engagement lead',
            'Subject: write-up source for ' + client,
        ])
    if style == 1:
        return '\n'.join([
            'TICKET EXPORT',
            'Closeout dump from the tracker, not a slide deck.',
            'Customer on the export: ' + client,
        ])
    if style == 2:
        return '\n'.join([
            'EMAIL THREAD',
            'From: engagement lead',
            'To: report desk',
            'Subject: source notes for ' + client,
        ])
    if style == 3:
        return '\n'.join([
            'READOUT MINUTES',
            'Meeting: findings readout',
            'Organisation discussed: ' + client,
        ])
    if style == 4:
        return '\n'.join([
            'PENETRATION TEST WORKSHEET',
            'Cover sheet',
            'Contracting party on the cover: ' + client,
        ])
    if style == 5:
        return '\n'.join([
            'CHAT LOG',
            'Channel: engagement-desk',
            'Purpose: collect the write-up for ' + client,
        ])
    if style == 6:
        return '\n'.join([
            'ANNEX PACK',
            'Statement of work excerpt plus the validated issue sheets.',
            'Packet owner: ' + client,
        ])
    if style == 7:
        return '\n'.join([
            'PAGE EXTRACT',
            'Running header: engagement packet for ' + client,
        ])
    if style == 8:
        return '\n'.join([
            'LATER PASS LOG',
            'Original issue cards with the later pass written on the same card.',
            'Packet for ' + client + '.',
        ])
    return '\n'.join([
        'VALIDATED REGISTER',
        'Prose register prepared for the report writer.',
        'Register holder: ' + client,
    ])


def document(style, client, c_line, d_line, r_line, body):
    trio = [c_line, d_line, r_line]
    if style % 3 == 1:
        trio = [d_line, c_line, r_line]
    elif style % 3 == 2:
        trio = [r_line, c_line, d_line]
    parts = [
        banner(style, client),
        '',
        'Penetration test working papers.',
        '',
        trio[0],
        trio[1],
        trio[2],
        '',
        INTROS[style],
        '',
        body,
        '',
        'Internal file mark ' + MARKS[style] + '.',
    ]
    return '\n'.join(parts)


def build(seed, n):
    style = n % 10
    bag = Bag(seed, n)
    year = 2024 + bag.u(3)
    month = 1 + bag.u(12)
    day = 1 + bag.u(28)
    end = datetime.date(year, month, day).isoformat()
    start = bag.u(len(PEOPLE))
    id_base = 2400 + bag.u(5000)
    tcount = 1 + (n % 5)
    names = [PEOPLE[(start + offset) % len(PEOPLE)] for offset in range(tcount)]
    client = CLIENTS[n % len(CLIENTS)]
    count = COUNTS[style]
    findings = []
    blocks = []
    for i in range(count):
        sev = SEV_VALUES[(n + i) % 5]
        status = STATUS_VALUES[(n + i) % 4]
        ret = 'yes' if (n + i) % 2 == 0 else 'no'
        sev_cue = SEV_CUES[sev][bag.u(len(SEV_CUES[sev]))]
        status_cue = STATUS_CUES[status][bag.u(len(STATUS_CUES[status]))]
        ret_cue = RETEST_CUES[ret][bag.u(len(RETEST_CUES[ret]))]
        score_str = CVSS[sev][bag.u(len(CVSS[sev]))]
        steps = 1 + ((n + i) % 6)
        item = {
            'finding_id': PREFIXES[style] + str(id_base + i),
            'title': TITLES[(n * 3 + i * 5) % len(TITLES)],
            'severity': sev,
            'asset': ASSETS[(n * 3 + i * 5) % len(ASSETS)],
            'status': status,
            'cvss_score': float(score_str),
            'repro_steps_count': steps,
            'retested': ret,
            'score_str': score_str,
            'sev_cue': sev_cue,
            'status_cue': status_cue,
            'ret_cue': ret_cue,
        }
        findings.append({
            'finding_id': item['finding_id'],
            'title': item['title'],
            'severity': item['severity'],
            'asset': item['asset'],
            'status': item['status'],
            'cvss_score': item['cvss_score'],
            'repro_steps_count': item['repro_steps_count'],
            'retested': item['retested'],
        })
        blocks.append('--- ' + SEPS[style] + ' ' + LETTERS[i] + ' ---\n' + finding_text(style, item))
    text = document(
        style,
        client,
        client_line(style, client),
        date_line(style, end),
        roster_line(style, tcount, names),
        '\n\n'.join(blocks),
    )
    facts = {
        'engagement': {
            'client_name': client,
            'test_window_end': end,
            'tester_count': tcount,
        },
        'findings': findings,
    }
    return {
        'id': 'v-t21754-' + f'{n:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for n in range(args.per_task):
        print(json.dumps(build(args.seed, n), ensure_ascii=False))


if __name__ == '__main__':
    main()
