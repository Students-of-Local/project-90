import argparse
import datetime
import hashlib
import json

SAMPLE = 1256
NL = chr(10)

STATUS_CUES = {
    'awaiting_reply': ['awaiting reply', 'pending response', 'open'],
    'reply_sent': ['reply sent', 'responded', 'answered'],
    'escalated': ['escalated', 'referred to supervisor'],
}
CLOSED_CUES = {
    'yes': ['closed: yes', 'closed'],
    'no': ['closed: no', 'still open'],
}
FORMS = [
    'CORR-INTAKE',
    'FOLL-DOCKET',
    'TICK-CARDS',
    'WEEK-MAINT',
    'ROUTE-PACK',
    'MAIL-LOG',
    'COORD-MEMO',
    'RETN-BOARD',
    'HAND-LOG',
    'EOD-PRINT',
]
TAGS = [
    'alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot', 'golf', 'hotel',
    'india', 'juliet', 'kilo', 'lima', 'mike', 'november', 'oscar', 'papa',
    'quebec', 'romeo', 'sierra', 'tango', 'uniform', 'victor', 'whiskey',
    'xray', 'yankee', 'zulu',
]

SCENARIOS = [
    {
        'office': 'Cedar Bluff Municipal Clerk',
        'as_of': (2026, 6, 15),
        'window': 14,
        'items': [
            ('MC-3108', (2026, 6, 1), 'Nunez Filing Unit', 'awaiting_reply', 'no'),
            ('MC-3119', (2026, 5, 20), 'Okonkwo Permits Desk', 'escalated', 'no'),
            ('MC-3088', (2026, 5, 11), 'Sato License Counter', 'reply_sent', 'yes'),
        ],
    },
    {
        'office': 'Westover License Desk',
        'as_of': (2026, 8, 4),
        'window': 1,
        'items': [
            ('FL-220', (2026, 8, 3), 'Bergstrom Court Calendar', 'reply_sent', 'no'),
            ('FL-188', (2026, 7, 28), 'Ibarra Correspondence', 'awaiting_reply', 'no'),
            ('FL-241', (2026, 8, 4), 'Cho Records Window', 'escalated', 'yes'),
            ('FL-199', (2026, 7, 1), 'Kowalski Intake', 'reply_sent', 'yes'),
        ],
    },
    {
        'office': 'Pine Hollow Court Clerk',
        'as_of': (2026, 2, 10),
        'window': 21,
        'items': [
            ('DK-77', (2026, 1, 20), 'Almeida Followup Desk', 'awaiting_reply', 'no'),
            ('DK-64', (2026, 1, 5), 'Nguyen Docket Unit', 'escalated', 'no'),
            ('DK-81', (2026, 1, 28), 'Rossi Public Counter', 'reply_sent', 'yes'),
        ],
    },
    {
        'office': 'Ashford Records Bureau',
        'as_of': (2026, 9, 9),
        'window': 0,
        'items': [
            ('WS-5001', (2026, 9, 9), 'Adler Mail Room', 'awaiting_reply', 'no'),
            ('WS-5002', (2026, 9, 1), 'Nunez Filing Unit', 'escalated', 'no'),
            ('WS-5003', (2026, 8, 15), 'Okonkwo Permits Desk', 'reply_sent', 'yes'),
            ('WS-5004', (2026, 9, 8), 'Sato License Counter', 'reply_sent', 'no'),
        ],
    },
    {
        'office': 'Lantern Hill Licensing Office',
        'as_of': (2024, 3, 2),
        'window': 30,
        'items': [
            ('GV-19', (2024, 2, 1), 'Bergstrom Court Calendar', 'awaiting_reply', 'no'),
            ('GV-12', (2024, 1, 15), 'Ibarra Correspondence', 'escalated', 'no'),
            ('GV-27', (2024, 2, 28), 'Cho Records Window', 'reply_sent', 'yes'),
            ('GV-29', (2024, 2, 29), 'Varga Licensing', 'awaiting_reply', 'no'),
        ],
    },
    {
        'office': 'Brookline Municipal Correspondence',
        'as_of': (2026, 11, 18),
        'window': 7,
        'items': [
            ('PN-4401', (2026, 11, 11), 'Kowalski Intake', 'awaiting_reply', 'no'),
            ('PN-4401', (2026, 11, 1), 'Adler Mail Room', 'escalated', 'no'),
            ('PN-4410', (2026, 11, 16), 'Rossi Public Counter', 'reply_sent', 'yes'),
            ('PN-4388', (2026, 10, 20), 'Nguyen Docket Unit', 'reply_sent', 'no'),
        ],
    },
    {
        'office': 'Quarry Road Court Services',
        'as_of': (2026, 5, 30),
        'window': 45,
        'items': [
            ('BR-908', (2026, 4, 15), 'Almeida Followup Desk', 'escalated', 'no'),
            ('BR-877', (2026, 3, 1), 'Nunez Filing Unit', 'awaiting_reply', 'no'),
            ('BR-940', (2026, 5, 20), 'Okonkwo Permits Desk', 'reply_sent', 'yes'),
            ('BR-901', (2026, 5, 30), 'Sato License Counter', 'awaiting_reply', 'no'),
        ],
    },
    {
        'office': 'Meadow Bank License Clerk',
        'as_of': (2026, 4, 30),
        'window': 10,
        'items': [
            ('CX-15', (2026, 4, 20), 'Cho Records Window', 'awaiting_reply', 'no'),
            ('CX-09', (2026, 3, 31), 'Bergstrom Court Calendar', 'escalated', 'no'),
            ('CX-22', (2026, 4, 28), 'Ibarra Correspondence', 'reply_sent', 'yes'),
            ('CX-03', (2026, 4, 1), 'Kowalski Intake', 'reply_sent', 'no'),
            ('CX-18', (2026, 2, 28), 'Adler Mail Room', 'escalated', 'yes'),
        ],
    },
    {
        'office': 'South Pier Records Office',
        'as_of': (2026, 1, 17),
        'window': 28,
        'items': [
            ('HK-330', (2025, 12, 20), 'Nguyen Docket Unit', 'awaiting_reply', 'no'),
            ('HK-301', (2025, 12, 1), 'Rossi Public Counter', 'escalated', 'no'),
            ('HK-348', (2026, 1, 10), 'Almeida Followup Desk', 'reply_sent', 'yes'),
            ('HK-288', (2025, 11, 15), 'Varga Licensing', 'reply_sent', 'no'),
        ],
    },
    {
        'office': 'Ironwood Municipal Clerk',
        'as_of': (2025, 4, 1),
        'window': 60,
        'items': [
            ('QD-2', (2025, 2, 1), 'Nunez Filing Unit', 'awaiting_reply', 'no'),
            ('QD-3', (2025, 1, 31), 'Okonkwo Permits Desk', 'escalated', 'no'),
            ('QD-4', (2025, 1, 15), 'Sato License Counter', 'reply_sent', 'no'),
            ('QD-5', (2025, 2, 28), 'Bergstrom Court Calendar', 'reply_sent', 'yes'),
            ('QD-6', (2025, 3, 1), 'Ibarra Correspondence', 'escalated', 'yes'),
            ('QD-7', (2025, 4, 1), 'Cho Records Window', 'awaiting_reply', 'no'),
        ],
    },
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def choice(seed, n, options):
    picked = int.from_bytes(digest(seed, n)[:4], 'big') % len(options)
    return options[picked]


def day_word(window):
    if window == 1:
        return 'day'
    return 'days'


def stamp(parts, shift):
    year, month, day = parts
    base = datetime.date(year, month, day)
    return (base + datetime.timedelta(days=shift)).isoformat()


def form_code(n):
    base = FORMS[n % len(FORMS)]
    if n < len(FORMS):
        return base
    extra = TAGS[(n // len(FORMS)) % len(TAGS)]
    return base + ' ' + extra


def build_facts(n):
    src = SCENARIOS[n % len(SCENARIOS)]
    if n < len(SCENARIOS):
        shift = 0
    else:
        shift = 370 * (n // len(SCENARIOS))
    items = []
    for ref, received, owner, status, closed in src['items']:
        items.append({
            'ref': ref,
            'received_date': stamp(received, shift),
            'owner': owner,
            'status': status,
            'closed': closed,
        })
    return {
        'office': src['office'],
        'as_of_date': stamp(src['as_of'], shift),
        'follow_up_window_days': src['window'],
        'items': items,
    }


def phrase_pairs(seed, n, items):
    pairs = []
    for i, it in enumerate(items):
        status_phrase = choice(seed, n * 1000 + i * 10 + 1, STATUS_CUES[it['status']])
        closed_phrase = choice(seed, n * 1000 + i * 10 + 2, CLOSED_CUES[it['closed']])
        if status_phrase == 'open' and closed_phrase == 'still open':
            closed_phrase = 'closed: no'
        pairs.append((status_phrase, closed_phrase))
    return pairs


def render_intake(facts, pairs, form):
    window = facts['follow_up_window_days']
    lines = [
        'Form ' + form,
        'Correspondence intake kept for ' + facts['office'],
        'This register is as of ' + facts['as_of_date'] + ', after the night drop was emptied.',
        'Clerks coordinate follow-up on correspondence within ' + str(window) + ' ' + day_word(window) + ' of the day a letter is received.',
        'File, date in, unit, disposition, and file mark follow. Pencil notes were wiped.',
    ]
    for it, pair in zip(facts['items'], pairs):
        status_phrase, closed_phrase = pair
        lines.append(
            'File {} came in on {} under {}. Disposition {}. File mark {}.'.format(
                it['ref'], it['received_date'], it['owner'], status_phrase, closed_phrase
            )
        )
    return NL.join(lines)


def render_docket(facts, pairs, form):
    window = facts['follow_up_window_days']
    lines = [
        'Form ' + form,
        'Follow-up action docket maintained by ' + facts['office'],
        'Snapshot date ' + facts['as_of_date'] + '. The basket count was reconciled before this pull.',
        'Each follow-up action is coordinated to come due ' + str(window) + ' ' + day_word(window) + ' after the receipt stamp on the correspondence.',
    ]
    for it, pair in zip(facts['items'], pairs):
        status_phrase, closed_phrase = pair
        lines.append(
            'Unit {} holds slip {}. Receipt stamp {}. Finish {}. Action note {}.'.format(
                it['owner'], it['ref'], it['received_date'], closed_phrase, status_phrase
            )
        )
    return NL.join(lines)


def render_cards(facts, pairs, form):
    window = facts['follow_up_window_days']
    lines = [
        'Form ' + form,
        facts['office'],
        'Tickler cards for correspondence that still needs a follow-up action.',
        'Cards were pulled ' + facts['as_of_date'] + '.',
        'The set counts ' + str(window) + ' ' + day_word(window) + ' from the received date to the follow-up.',
    ]
    for it, pair in zip(facts['items'], pairs):
        status_phrase, closed_phrase = pair
        lines.append('---')
        lines.append('Card ' + it['ref'])
        lines.append('Received date ' + it['received_date'])
        lines.append('Responsible ' + it['owner'])
        lines.append('Desk status ' + status_phrase)
        lines.append('Finish ' + closed_phrase)
    return NL.join(lines)


def render_sheet(facts, pairs, form):
    window = facts['follow_up_window_days']
    lines = [
        'Form ' + form,
        'Weekly maintenance of the correspondence tracking system at ' + facts['office'],
        'Maintenance run ' + facts['as_of_date'] + '. Tray C was checked against the shelf.',
        'Staff maintain follow-up on correspondence within ' + str(window) + ' ' + day_word(window) + ' of receipt.',
        'Marks below run finish, action, unit, date in, file.',
    ]
    for it, pair in zip(facts['items'], pairs):
        status_phrase, closed_phrase = pair
        lines.append('{} // {} // {} // {} // {}'.format(
            closed_phrase, status_phrase, it['owner'], it['received_date'], it['ref']
        ))
    return NL.join(lines)


def render_packet(facts, pairs, form):
    window = facts['follow_up_window_days']
    lines = [
        'Form ' + form,
        'Routing packet for ' + facts['office'],
        'Prepared ' + facts['as_of_date'] + ' for the correspondence desk. A staple was replaced on the cover.',
        'Route each piece so the follow-up action lands ' + str(window) + ' ' + day_word(window) + ' after the in-date.',
    ]
    for it, pair in zip(facts['items'], pairs):
        status_phrase, closed_phrase = pair
        lines.append(
            'In-date {}; holder {}; piece {}; how it stands: {}; whether finished: {}.'.format(
                it['received_date'], it['owner'], it['ref'], status_phrase, closed_phrase
            )
        )
    return NL.join(lines)


def render_mailbox(facts, pairs, form):
    window = facts['follow_up_window_days']
    lines = [
        'Form ' + form,
        'Shared mailbox log. Keeper: ' + facts['office'],
        'Log frozen ' + facts['as_of_date'] + '. The second scan is the keeper copy.',
        'Mailbox clerks coordinate a follow-up ' + str(window) + ' ' + day_word(window) + ' from the day each piece of correspondence is logged.',
        'A repeated piece number is a second matter and stays on the log.',
    ]
    for it, pair in zip(facts['items'], pairs):
        status_phrase, closed_phrase = pair
        lines.append(
            'Piece {} logged {}, held at {}, marked {}, and {}.'.format(
                it['ref'], it['received_date'], it['owner'], status_phrase, closed_phrase
            )
        )
    return NL.join(lines)


def render_memo(facts, pairs, form):
    window = facts['follow_up_window_days']
    lines = [
        'Form ' + form,
        'Memorandum',
        'From the tracking desk at ' + facts['office'],
        'Date of memo ' + facts['as_of_date'],
        'We are coordinating follow-up actions on incoming correspondence. The office standard is ' + str(window) + ' ' + day_word(window) + ' between receipt and the follow-up.',
    ]
    for it, pair in zip(facts['items'], pairs):
        status_phrase, closed_phrase = pair
        lines.append(
            'Please keep {} with {}. It was received {}. Latest mark is {}. Record shows {}.'.format(
                it['ref'], it['owner'], it['received_date'], status_phrase, closed_phrase
            )
        )
    return NL.join(lines)


def render_board(facts, pairs, form):
    window = facts['follow_up_window_days']
    lines = [
        'Form ' + form,
        'Retention board for ' + facts['office'],
        'Board current through ' + facts['as_of_date'] + '. Pins were reset after the morning sort.',
        'Posted interval for follow-up on correspondence is ' + str(window) + ' ' + day_word(window) + '.',
    ]
    for it, pair in zip(facts['items'], pairs):
        status_phrase, closed_phrase = pair
        lines.append(
            'Matter {} ({}) sits with {}. It reads {} and {}.'.format(
                it['ref'], it['received_date'], it['owner'], status_phrase, closed_phrase
            )
        )
    return NL.join(lines)


def render_handoff(facts, pairs, form):
    window = facts['follow_up_window_days']
    lines = [
        'Form ' + form,
        'Handoff log',
        'Receiving office ' + facts['office'],
        'Handoff dated ' + facts['as_of_date'] + '. The courier pouch was short one rubber band.',
        'The sending desk set follow-up at ' + str(window) + ' ' + day_word(window) + ' after each received date on the correspondence.',
    ]
    for it, pair in zip(facts['items'], pairs):
        status_phrase, closed_phrase = pair
        lines.append(
            'On {}, reference {} moved to {}. They left it {}. Closure line {}.'.format(
                it['received_date'], it['ref'], it['owner'], status_phrase, closed_phrase
            )
        )
    return NL.join(lines)


def render_printout(facts, pairs, form):
    window = facts['follow_up_window_days']
    lines = [
        'Form ' + form,
        'End-of-day printout of the office tracking system',
        'Office header ' + facts['office'],
        'Print date ' + facts['as_of_date'],
        'Footer policy: follow-up actions on correspondence stay on the system for ' + str(window) + ' ' + day_word(window) + ' after receipt, then the clerk updates the row.',
        'Columns are shuffled on this export: unit, file, date in, action, finish.',
    ]
    for it, pair in zip(facts['items'], pairs):
        status_phrase, closed_phrase = pair
        lines.append(
            'Row unit={}; file={}; in={}; action={}; finish={}'.format(
                it['owner'], it['ref'], it['received_date'], status_phrase, closed_phrase
            )
        )
    return NL.join(lines)


RENDERERS = [
    render_intake,
    render_docket,
    render_cards,
    render_sheet,
    render_packet,
    render_mailbox,
    render_memo,
    render_board,
    render_handoff,
    render_printout,
]


def build_case(seed, n):
    facts = build_facts(n)
    pairs = phrase_pairs(seed, n, facts['items'])
    text = RENDERERS[n % len(RENDERERS)](facts, pairs, form_code(n))
    return facts, text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for n in range(args.per_task):
        facts, text = build_case(args.seed, n)
        row = {
            'id': 'v-t1256-{:02d}'.format(n),
            'sample_no': SAMPLE,
            'input': text,
            'facts': facts,
        }
        print(json.dumps(row, ensure_ascii=False))


if __name__ == '__main__':
    main()
