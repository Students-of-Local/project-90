#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

CUES = {
    'task_category': {
        'take_dictation': ['taking dictation', 'in-person stenography', 'live dictation'],
        'transcribe_dictation': ['transcribing audio recording', 'transcribing dictation tape', 'dictation transcription'],
        'type_correspondence': ['typing formal letter', 'typing draft notice', 'typing correspondence'],
        'proofread_correspondence': ['proofreading legal correspondence', 'reviewing draft letter for errors', 'proofreading notice'],
        'distribute_forms': ['distributing official summons', 'dispatching license forms', 'mailing official forms'],
        'file_forms': ['filing docket forms', 'archiving case files', 'filing official application'],
        'schedule_appointment': ['scheduling hearing appointment', 'scheduling license interview', 'calendar appointment'],
    },
    'audio_quality': {
        'clear': ['clear audio', 'high fidelity'],
        'degraded': ['minor background noise', 'degraded audio'],
        'unintelligible': ['inaudible', 'unintelligible audio', 'garbled'],
        'not_applicable': ['n/a', 'no audio record', 'not applicable'],
    },
    'is_certified': {
        'yes': ['certified court reporter', 'certified clerk: yes'],
        'no': ['uncertified', 'certified clerk: no'],
        'not_applicable': ['n/a', 'not required'],
    },
    'address_verified': {
        'yes': ['recipient address confirmed', 'address verified: yes'],
        'no': ['unverified mailing address', 'address verified: no'],
        'not_applicable': ['n/a', 'no mailing required'],
    },
    'signature_present': {
        'yes': ['duly signed by applicant', 'signature present: yes'],
        'no': ['missing required signature', 'signature present: no'],
        'not_applicable': ['n/a', 'no signature requirement'],
    },
    'target_department': {
        'judge_chambers': ['Judge Chambers', 'bench delivery'],
        'records_archive': ['Central Archives', 'records vault', 'docket archive'],
        'service_recipient': ['external recipient', 'service by mail', 'license applicant'],
        'public_counter': ['public service desk', 'intake counter'],
        'none': ['internal file', 'no dispatch', 'desk retention'],
    },
    'calendar_conflict': {
        'yes': ['scheduling conflict flagged', 'room double-booked', 'conflict: yes'],
        'no': ['slot open', 'no conflict', 'conflict: no'],
    },
}

ORDERS = [
    ['item', 'category', 'audio', 'duration', 'remaining', 'certified', 'typo', 'address', 'signature', 'dept', 'appt', 'conflict'],
    ['item', 'category', 'duration', 'audio', 'certified', 'typo', 'remaining', 'address', 'signature', 'dept', 'appt', 'conflict'],
    ['item', 'dept', 'category', 'appt', 'conflict', 'duration', 'remaining', 'audio', 'certified', 'typo', 'address', 'signature'],
    ['category', 'item', 'audio', 'certified', 'duration', 'remaining', 'typo', 'address', 'signature', 'dept', 'appt', 'conflict'],
]

NAMES = ['Elena Rostova', 'Marcus Vance', 'Priya Nadkarni', 'Tomas Berg', 'Alicia Moreau', 'Dmitri Sokolov', 'Hana Kobayashi', 'Owen Fitzgerald', 'Rosa Delgado', 'Yusuf Demir']
PLACES = ['Municipal Court of Ashford', 'County Clerk Office, Bellhaven', 'District Court of Kestrel County', 'Municipal Court of Northgate', 'City Clerk Office, Fairmont', 'District Court of Larkspur County']

HEADERS = [
    lambda b, c, d, p: '%s\nClerk task log\nBatch %s\nClerk: %s\nLog date: %s' % (p, b, c, d),
    lambda b, c, d, p: 'OFFICE OF THE CLERK - %s\nDaily activity sheet\nBatch identifier %s\nLogged by %s on %s' % (p, b, c, d),
    lambda b, c, d, p: '%s\nTask register\n%s / %s / batch %s' % (p, c, d, b),
    lambda b, c, d, p: 'Clerk worksheet - %s\nBatch: %s\nName: %s\nDate: %s' % (p, b, c, d),
    lambda b, c, d, p: '%s court clerk daily log\nbatch %s\nclerk %s\ndate %s' % (p, b, c, d),
    lambda b, c, d, p: 'SHIFT RECORD - %s\nBatch %s, clerk %s, log date %s' % (p, b, c, d),
    lambda b, c, d, p: '%s\nDocket support log\nBatch %s\nPrepared by %s\nDate %s' % (p, b, c, d),
    lambda b, c, d, p: 'Daily clerk log (%s)\nBatch %s\nClerk %s\n%s' % (p, b, c, d),
]


def digest(seed, n, salt):
    return hashlib.sha256(('%s|%s|%s' % (seed, n, salt)).encode('utf-8')).digest()


def num(seed, n, salt, mod):
    return int.from_bytes(digest(seed, n, salt)[:4], 'big') % mod


def cue(field, value, seed, n, e):
    opts = CUES[field][value]
    return opts[num(seed, n, 'cue-%s-%d' % (field, e), len(opts))]


def make_entry(seed, n, e):
    cats = list(CUES['task_category'].keys())
    aqs = list(CUES['audio_quality'].keys())
    certs = list(CUES['is_certified'].keys())
    addrs = list(CUES['address_verified'].keys())
    sigs = list(CUES['signature_present'].keys())
    depts = list(CUES['target_department'].keys())
    confs = list(CUES['calendar_conflict'].keys())
    cat = cats[(n + e) % len(cats)]
    aq = aqs[(n * 2 + e) % len(aqs)]
    cert = certs[(n + e) % len(certs)]
    addr = addrs[(n * 3 + e) % len(addrs)]
    sig = sigs[(n + 2 * e) % len(sigs)]
    dept = depts[(n + e) % len(depts)]
    conf = confs[(n + e) % len(confs)]
    dur = 5 + num(seed, n, 'dur%d' % e, 55)
    rem = 5 + num(seed, n, 'rem%d' % e, 90)
    typo = num(seed, n, 'typ%d' % e, 6)
    if cat == 'schedule_appointment':
        appt = '2026-05-%02dT%02d:%02d:00Z' % (1 + num(seed, n, 'day%d' % e, 27), 8 + num(seed, n, 'hh%d' % e, 8), 15 * num(seed, n, 'mm%d' % e, 4))
    else:
        appt = '1970-01-01T00:00:00Z'
    facts = {
        'item_id': 'DTY-%03d' % (100 + n * 10 + e),
        'task_category': cat,
        'audio_quality': aq,
        'duration_minutes': dur,
        'session_remaining_minutes': rem,
        'is_certified': cert,
        'typo_count': typo,
        'address_verified': addr,
        'signature_present': sig,
        'target_department': dept,
        'appointment_time_iso': appt,
        'calendar_conflict': conf,
    }
    texts = {
        'item': 'ref ' + facts['item_id'],
        'category': cue('task_category', cat, seed, n, e),
        'audio': cue('audio_quality', aq, seed, n, e),
        'duration': '%d minutes' % dur,
        'remaining': '%d minutes of shift time left' % rem,
        'certified': cue('is_certified', cert, seed, n, e),
        'typo': '%d errors' % typo,
        'address': cue('address_verified', addr, seed, n, e),
        'signature': cue('signature_present', sig, seed, n, e),
        'dept': cue('target_department', dept, seed, n, e),
        'appt': appt,
        'conflict': cue('calendar_conflict', conf, seed, n, e),
    }
    return facts, texts


def render(texts_list, order, tpl):
    lines = []
    if tpl == 0:
        for i, t in enumerate(texts_list):
            lines.append('%d) %s' % (i + 1, '; '.join(t[k] for k in order)))
    elif tpl == 1:
        lines.append(' | '.join(order))
        for t in texts_list:
            lines.append(' | '.join(t[k] for k in order))
    elif tpl == 2:
        for i, t in enumerate(texts_list):
            lines.append('Entry %d' % (i + 1))
            for k in order:
                lines.append('  %s: %s' % (k, t[k]))
            lines.append('')
    elif tpl == 3:
        for t in texts_list:
            lines.append('- ' + '; '.join(t[k] for k in order))
    elif tpl == 4:
        for t in texts_list:
            lines.append(', '.join(t[k] for k in order) + '.')
    elif tpl == 5:
        for t in texts_list:
            lines.append(' ; '.join('%s=%s' % (k, t[k]) for k in order))
    elif tpl == 6:
        for t in texts_list:
            lines.append('    ' + ' / '.join(t[k] for k in order))
    else:
        for t in texts_list:
            lines.append('* ' + ' -- '.join(t[k] for k in order))
    return '\n'.join(lines)


def build(seed, n):
    batch = 'BATCH-2026-%03d' % (100 + n * 17 + num(seed, n, 'b', 7))
    clerk = NAMES[(n + num(seed, n, 'c', 3)) % len(NAMES)]
    day = 1 + (n * 3 + num(seed, n, 'd', 3)) % 28
    log_date = '2026-04-%02d' % day
    place = PLACES[num(seed, n, 'p', len(PLACES))]
    count = 2 + num(seed, n, 'cnt', 3)
    entries = []
    texts = []
    for e in range(count):
        f, t = make_entry(seed, n, e)
        entries.append(f)
        texts.append(t)
    tpl = (n + num(seed, n, 'tpl', 8)) % 8
    order = ORDERS[num(seed, n, 'ord', len(ORDERS))]
    body = render(texts, order, tpl)
    header = HEADERS[tpl](batch, clerk, log_date, place)
    facts = {'batch_id': batch, 'clerk_name': clerk, 'log_date': log_date, 'entries': entries}
    return facts, header + '\n' + body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    out = []
    for n in range(args.per_task):
        facts, text = build(args.seed, n)
        row = {'id': 'v-t1255-%02d' % n, 'sample_no': 1255, 'input': text, 'facts': facts}
        out.append(json.dumps(row))
    sys.stdout.write('\n'.join(out) + '\n')


if __name__ == '__main__':
    main()
