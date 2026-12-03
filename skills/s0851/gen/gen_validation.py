import argparse
import hashlib
import json
import sys

TASK_SAMPLE = 851

FACILITIES = [
    'Harbor View Clinic',
    'Northgate Family Care',
    'Cedar Ridge Medical',
    'Lakeshore Community Hospital',
    'Pine Street Health Center',
    'Westfield Outpatient Pavilion',
    'Maple Borough Family Practice',
    'Redwood Urgent Care',
    'Sumner Valley Clinic',
    'Oakmont Rehabilitation Hospital',
    'Brightwater Maternity Center',
    'Fairhaven Pediatric Center',
    'Stonebridge Internal Medicine',
    'Elm Crossing Specialty Care',
    'Copperline Regional Hospital',
    'Windham Rural Health Clinic',
]

CUES = {
    'encrypted': ('encryption: full', 'AES-256 at rest'),
    'partially_encrypted': ('encryption: partial',),
    'unencrypted': ('encryption: none', 'unencrypted'),
}

CLAUSES = [
    'The medical registrar opened this working paper after the access monitor sounded.',
    'Health information management pulled the access log before the release desk opened.',
    'The privacy desk asked the registrar to write down what the log actually shows.',
    'These pages are the source the privacy officer reads before any chart leaves the room.',
    'Workforce access for this window was written up by the medical registrar on duty.',
    'The chart-room lead set this packet aside for the privacy officer.',
    'A registrar prepared the cover after matching the log to the storage screen.',
    'The release desk held outgoing copies and sent this packet upstairs.',
    'Health information staff copied the console line and the access totals onto this cover.',
    'The night registrar left this packet for the day privacy review.',
]

ACTIONS = [
    'The shared workstation was locked before the log was copied.',
    'A portal export was stopped until the privacy officer signs.',
    'Printed face sheets were bagged and held at the desk.',
    'The records courier was told to wait.',
    'A misdirected fax batch was pulled from the machine.',
    'The release queue for this window was paused.',
    'A downloaded extract was quarantined on the share.',
    'The after-hours chart room was relocked.',
    'The badge cabinet was locked before the lead left.',
    'Further disclosure from this window was placed on hold.',
]

PROFILES = [
    ('one', 'zero', 'encrypted'),
    ('one', 'all', 'unencrypted'),
    ('few', 'zero', 'partially_encrypted'),
    ('few', 'all', 'encrypted'),
    ('mid', 'zero', 'unencrypted'),
    ('mid', 'one_event', 'partially_encrypted'),
    ('mid', 'half', 'encrypted'),
    ('high', 'zero', 'partially_encrypted'),
    ('high', 'some', 'unencrypted'),
    ('large', 'some', 'encrypted'),
]

BANDS = {
    'one': (1, 1),
    'few': (2, 9),
    'mid': (18, 220),
    'high': (320, 860),
    'large': (1100, 4600),
}


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def below(self, k):
        seed = self.seed
        n = self.n
        raw = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
        self.n += 1
        if k <= 1:
            return 0
        return int.from_bytes(raw, 'big') % k

    def pick(self, seq):
        return seq[self.below(len(seq))]

    def shuffle(self, seq):
        items = list(seq)
        i = len(items) - 1
        while i > 0:
            j = self.below(i + 1)
            items[i], items[j] = items[j], items[i]
            i -= 1
        return items


def counts_for(draw, rec_kind, un_kind):
    lo, hi = BANDS[rec_kind]
    rec = lo + draw.below(hi - lo + 1)
    if un_kind == 'zero':
        un = 0
    elif un_kind == 'all':
        un = rec
    elif un_kind == 'one_event':
        un = 1
    elif un_kind == 'half':
        un = rec // 2
    elif un_kind == 'some':
        un = 2 + draw.below(rec - 2)
    else:
        raise ValueError(un_kind)
    return rec, un


def t_memo(f, r, u, cue, clause, action):
    return '\n'.join([
        'MEMORANDUM',
        'Health information management, access desk',
        'To the privacy officer. This cover sits on the weekly medical-record access log.',
        clause,
        action,
        'Log header',
        f,
        f'The access register lists {r} entries.',
        'Each entry is one workforce opening of a medical record during the window.',
        f'The register marks {u} entries flagged UNAUTHORIZED.',
        'An UNAUTHORIZED flag means the opening sat outside the assigned care relationship.',
        'Storage console, copied verbatim:',
        cue,
        'Purpose of this memorandum: protect the security of medical records and ensure that confidentiality is maintained.',
    ])


def t_break(f, r, u, cue, clause, action):
    return '\n'.join([
        'BREAK THE GLASS REVIEW',
        'Medical registrar worksheet for an after-hours chart opening.',
        'The console was read before any row was judged.',
        'Host banner, copied verbatim:',
        cue,
        clause,
        'The log header follows.',
        f,
        action,
        'Rows were then compared with the care-team list on the same log.',
        f'Break-the-glass review shows {u} entries flagged UNAUTHORIZED.',
        f'Total access entries on the log: {r}.',
        'The registrar is charged on this review to protect the security of medical records and to ensure that confidentiality is maintained.',
    ])


def t_roi(f, r, u, cue, clause, action):
    return '\n'.join([
        'RELEASE OF INFORMATION CLOSING SHEET',
        'Medical registrar desk, end of the disclosure window.',
        'Outgoing copies stay in the bin until this sheet is signed.',
        clause,
        f'Access entries counted for the window: {r}.',
        action,
        'Header of the access log:',
        f,
        'The storage screen on that log was copied with spelling left as shown.',
        'Screen text, copied verbatim:',
        cue,
        f'Closing count of entries flagged UNAUTHORIZED is {u}.',
        'This closing sheet is how the desk works to protect the security of medical records and to ensure that confidentiality is maintained.',
    ])


def t_walk(f, r, u, cue, clause, action):
    return '\n'.join([
        'PRIVACY WALKTHROUGH NOTES',
        'Health information technologist, chart-room rounds.',
        'I walked the release alcove and the scan bench, then opened the access log.',
        f'I found {u} entries flagged UNAUTHORIZED outside the care team.',
        'Cabinet display, copied verbatim:',
        cue,
        action,
        clause,
        'Access log header shows the house below.',
        f,
        f'The log holds {r} access entries.',
        'The walkthrough was done to protect the security of medical records and to ensure that confidentiality is maintained.',
    ])


def t_email(f, r, u, cue, clause, action):
    return '\n'.join([
        'EMAIL',
        'From: medical registrar desk',
        'To: privacy officer',
        'Subject: Hold on disclosure until the access log is accepted',
        'I closed the window on the living medical record set and wrote down the log, not a summary from memory.',
        clause,
        'Site written on the log header:',
        f,
        action,
        'Banner on the book, copied verbatim:',
        cue,
        f'I counted {r} access entries in the book.',
        f'There are {u} entries flagged UNAUTHORIZED on the sweep.',
        'I am sending the sweep so the office can protect the security of medical records and ensure that confidentiality is maintained.',
    ])


def t_down(f, r, u, cue, clause, action):
    return '\n'.join([
        'DOWNTIME RECOVERY CHECKLIST',
        'Medical records room, after the record system returned.',
        'During downtime the staff kept a paper access log. This checklist reconciles that log with the storage screen.',
        clause,
        f'Captured access entries: {r}.',
        f'Downtime log shows {u} entries flagged UNAUTHORIZED.',
        action,
        'Printed log header',
        f,
        'Recovery display, copied verbatim:',
        cue,
        'The checklist is the downtime step we use to protect the security of medical records and to ensure that confidentiality is maintained.',
    ])


def t_host(f, r, u, cue, clause, action):
    return '\n'.join([
        'EHR HOSTING PACKET',
        'Attachment A is the hosting banner. Attachment B is the access register cover.',
        'The registrar stapled them together so the storage line and the access totals stay on one packet.',
        'Hosting banner, copied verbatim:',
        cue,
        clause,
        f'Attachment B carries {u} entries flagged UNAUTHORIZED.',
        action,
        f'Tick total of access entries is {r}.',
        'The register names its house on the log header.',
        f,
        'These attachments are kept so staff can protect the security of medical records and ensure that confidentiality is maintained.',
    ])


def t_handoff(f, r, u, cue, clause, action):
    return '\n'.join([
        'SHIFT HANDOFF',
        'Health information management, night lead to day lead.',
        'The night lead did not clear disclosure. The day lead inherits the log and the storage line.',
        'Handoff for the house on this log header:',
        f,
        clause,
        f'The access book contains {r} access entries.',
        action,
        'Cabinet line, copied verbatim:',
        cue,
        f'Circled items are {u} entries flagged UNAUTHORIZED.',
        'Hand this to the day lead, whose job is to protect the security of medical records and to ensure that confidentiality is maintained.',
    ])


def t_audit(f, r, u, cue, clause, action):
    return '\n'.join([
        'INTERNAL ACCESS AUDIT',
        'Opened by health information management after a confidentiality concern on the access log.',
        'Section A. Confidentiality flags',
        f'The audit cell shows {u} entries flagged UNAUTHORIZED.',
        action,
        'Section B. Log header of the record set under review',
        f,
        clause,
        'Section C. Access entries the reviewer counted',
        f'Reviewed access entries in the schedule cell: {r}.',
        'Section D. Storage display, copied verbatim',
        cue,
        'The audit was opened to protect the security of medical records and to ensure that confidentiality is maintained.',
    ])


def t_slip(f, r, u, cue, clause, action):
    return '\n'.join([
        'ROUTING SLIP',
        'Staple to the medical-record access log. Do not detach the log from this slip.',
        'The slip travels with the log from the registrar desk to the privacy officer.',
        clause,
        f'Attached log length is {r} access entries.',
        'Storage line on the slip, copied verbatim:',
        cue,
        action,
        f'The slip records {u} entries flagged UNAUTHORIZED.',
        'Return the packet to the facility named on the log header.',
        f,
        'The slip routes the log to the person who must protect the security of medical records and ensure that confidentiality is maintained.',
    ])


BUILDERS = (
    t_memo,
    t_break,
    t_roi,
    t_walk,
    t_email,
    t_down,
    t_host,
    t_handoff,
    t_audit,
    t_slip,
)


def build(seed, per_task):
    draw = Draw(seed)
    templates = draw.shuffle(BUILDERS)
    profiles = draw.shuffle(PROFILES)
    facilities = draw.shuffle(FACILITIES)
    rows = []
    for i in range(per_task):
        rec_kind, un_kind, status = profiles[i % len(profiles)]
        rec, un = counts_for(draw, rec_kind, un_kind)
        facility = facilities[i % len(facilities)]
        cue = draw.pick(CUES[status])
        clause = draw.pick(CLAUSES)
        action = draw.pick(ACTIONS)
        text = templates[i % len(templates)](facility, rec, un, cue, clause, action)
        row = {
            'id': 'v-t851-%02d' % i,
            'sample_no': TASK_SAMPLE,
            'input': text,
            'facts': {
                'facility': facility,
                'records_reviewed': rec,
                'unauthorized_access_events': un,
                'encryption_status': status,
            },
        }
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + '\n')


if __name__ == '__main__':
    main()
