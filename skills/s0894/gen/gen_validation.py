import argparse
import datetime
import hashlib
import json
import sys

SAMPLE_NO = 894
MONTHS = (
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
)
CUES = {
    'location': ('located at', 'observed at'),
    'quantity': ('count of', 'holding'),
    'date': ('occurred on', 'dated'),
    'affiliation': ('linked to', 'operated by'),
}
RATING_CUES = {
    'reliable': ('source rated reliable',),
    'probably_reliable': ('probably reliable',),
    'doubtful': ('doubtful', 'questionable'),
}
FRAMES = {
    'located at': (
        'Night entry places {s} located at {v}.',
        'The filed place line has {s} located at {v}.',
    ),
    'observed at': (
        'Stills show {s} observed at {v}.',
        'Picture line has {s} observed at {v}.',
    ),
    'count of': (
        'Yard sheet lists a count of {v} for {s}.',
        'The yard tally shows a count of {v} for {s}.',
    ),
    'holding': (
        'Apron crew recorded {s} holding {v}.',
        'Crew line has {s} holding {v}.',
    ),
    'occurred on': (
        'Movement for {s} occurred on {v}.',
        'Schedule line says movement for {s} occurred on {v}.',
    ),
    'dated': (
        'The filing on {s} is dated {v}.',
        'Paper line says the filing on {s} is dated {v}.',
    ),
    'linked to': (
        'Open papers have {s} linked to {v}.',
        'Registry line says open papers have {s} linked to {v}.',
    ),
    'operated by': (
        'Charter papers list {s} operated by {v}.',
        'Charter line says charter papers list {s} operated by {v}.',
    ),
}
SUBJECTS = (
    'Maple Freight LLC', 'Cedar Dock Authority', 'Orion Yard Office',
    'Bramble Transit Co', 'Quarry Gate Services', 'Linden Berth Office',
    'Sable Warehouse Co', 'Harrow Lift Systems', 'Plover Signal Desk',
    'Nimbus Cartage Co', 'Elm Relay Works', 'Fenn Marker Lines',
)
LOCS = (
    'Slip 12', 'Wharf 3', 'Pad 5', 'Bay 7', 'Lot K', 'Pier 4',
    'Dock 8', 'Ramp 2', 'Spur 6', 'Berth 9', 'Gate 11', 'Siding 14',
)
ORGS = (
    'Kelso Charter', 'Northline Union', 'Vesper Guild', 'Hart Lease Group',
    'Merrick Pool', 'Ostler Compact', 'Dunbar Circle', 'Pelham Board',
    'Quill Syndicate', 'Arlo Compact',
)
UNITS = (
    'crates', 'barges', 'drums', 'pallets', 'reels',
    'trailers', 'sacks', 'coils', 'tanks', 'bins',
)
SRC_NAMES = (
    'Apron Camera West', 'Berth Tally Sheet', 'Charter Registry Pull',
    'Night Gate Blotter', 'Fuel Rack Log', 'Rail Scale Ticket',
    'Press Clip File', 'Pilot Board Note', 'Warehouse Door Count',
    'Cold Store Ledger', 'Crossing Booth Slip', 'Signal Tape North',
)
CIDS = ('CLM-A', 'CLM-B', 'CLM-C', 'CLM-D')
LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
TAGS = 'abcdefghjkmnpqrstuvwxyz'
INTROS = (
    'Marker', 'Filed tag', 'Note tag', 'Entry tag', 'Pencil tag',
    'Origin tag', 'Body tag', 'Memo tag', 'Copy tag', 'Item tag',
)
SRC_PREFIX = (
    '', 'Extract from ', 'Other desk ', 'Recorded by ', 'Clipped slip ',
    'Ledger heading ', 'Annex slip ', 'Attached slip ', 'Pulled file ', 'Outside slip ',
)
PATTERNS = (
    {'rating': 'reliable', 'src_n': 2, 'overall': 'validated', 'fold': 'location',
     'want': ('corroborated', 'corroborated'),
     'claims': ((0, 'location', 'yes', 1, False), (0, 'quantity', 'yes', 2, False)),
     'extra': ((1, 'affiliation'),)},
    {'rating': 'probably_reliable', 'src_n': 2, 'overall': 'partially_validated',
     'want': ('corroborated', 'contradicted', 'unverifiable'),
     'claims': ((0, 'date', 'yes', 1, False), (0, 'affiliation', 'no', 1, False), (0, 'location', 'gap', 0, False)),
     'extra': ((0, 'quantity'),)},
    {'rating': 'doubtful', 'src_n': 2, 'overall': 'not_validated',
     'want': ('contradicted', 'contradicted', 'contradicted'),
     'claims': ((0, 'quantity', 'no', 1, False), (0, 'date', 'no', 1, False), (0, 'affiliation', 'no', 1, False)),
     'extra': ((1, 'location'),)},
    {'rating': 'probably_reliable', 'src_n': 2, 'overall': 'validated', 'fold': 'date',
     'want': ('corroborated', 'corroborated', 'corroborated'),
     'claims': ((0, 'location', 'yes', 2, False), (0, 'affiliation', 'yes', 1, False), (0, 'date', 'yes', 1, False)),
     'extra': ((2, 'quantity'),)},
    {'rating': 'doubtful', 'src_n': 2, 'overall': 'not_validated', 'qmark': True,
     'want': ('contradicted', 'unverifiable'),
     'claims': ((0, 'quantity', 'split', 0, False), (0, 'date', 'gap', 0, False)),
     'extra': ((0, 'location'),)},
    {'rating': 'probably_reliable', 'src_n': 2, 'overall': 'partially_validated',
     'want': ('corroborated', 'contradicted', 'unverifiable'),
     'claims': ((0, 'location', 'yes', 1, False), (1, 'affiliation', 'no', 1, False), (0, 'date', 'gap', 0, False)),
     'extra': ((1, 'location'),)},
    {'rating': 'reliable', 'src_n': 3, 'overall': 'not_validated',
     'want': ('contradicted', 'contradicted', 'contradicted'),
     'claims': ((0, 'location', 'no', 2, False), (1, 'quantity', 'no', 1, False), (0, 'date', 'no', 1, False)),
     'extra': ((1, 'affiliation'),)},
    {'rating': 'reliable', 'src_n': 2, 'overall': 'partially_validated',
     'want': ('contradicted', 'corroborated', 'unverifiable'),
     'claims': ((0, 'location', 'split', 0, False), (0, 'quantity', 'yes', 1, False), (1, 'affiliation', 'gap', 0, False)),
     'extra': ((1, 'location'),)},
    {'rating': 'probably_reliable', 'src_n': 2, 'overall': 'partially_validated',
     'want': ('corroborated', 'contradicted', 'unverifiable'),
     'claims': ((0, 'quantity', 'yes', 1, True), (0, 'location', 'no', 1, False), (0, 'date', 'gap', 0, False)),
     'extra': ((1, 'date'),)},
    {'rating': 'doubtful', 'src_n': 3, 'overall': 'partially_validated', 'qmark': True,
     'want': ('corroborated', 'contradicted', 'contradicted', 'unverifiable'),
     'claims': ((0, 'date', 'yes', 2, False), (0, 'affiliation', 'split', 0, False),
                (1, 'location', 'no', 1, False), (1, 'quantity', 'gap', 0, False)),
     'extra': ((1, 'date'),)},
)


class Draw:
    def __init__(self, seed, row):
        self.seed = str(seed)
        self.k = row * 200

    def n(self, mod):
        self.k += 1
        raw = int.from_bytes(hashlib.sha256(f'{self.seed}-{self.k}'.encode()).digest()[:8], 'big')
        return raw % mod


def stated(text, phrase, ignore_case=False):
    if not phrase or not phrase.strip():
        return False
    hay = text.casefold() if ignore_case else text
    needle = phrase.casefold() if ignore_case else phrase
    start = 0
    while True:
        at = hay.find(needle, start)
        if at < 0:
            return False
        end = at + len(needle)
        before = hay[at - 1] if at else ''
        after = hay[end] if end < len(hay) else ''
        if not (before.isalnum() or before == '_') and not (after.isalnum() or after == '_'):
            return True
        start = at + 1


def qty_nums(text):
    if ' ' not in text:
        return None
    num, _unit = text.rsplit(' ', 1)
    raw = num.replace(',', '')
    if raw.isdigit():
        return raw
    return None


def bad_pair(value, banned):
    for other in banned:
        if stated(value, other) or stated(other, value):
            return True
        left, right = qty_nums(value), qty_nums(other)
        if left and right and left != right and (left.endswith(right) or right.endswith(left)):
            return True
    return False


def make_value(draw, assertion, banned, comma):
    if assertion == 'location':
        start = draw.n(len(LOCS))
        for step in range(len(LOCS)):
            value = LOCS[(start + step) % len(LOCS)]
            if not bad_pair(value, banned):
                return value
    elif assertion == 'affiliation':
        start = draw.n(len(ORGS))
        for step in range(len(ORGS)):
            value = ORGS[(start + step) % len(ORGS)]
            if not bad_pair(value, banned):
                return value
    elif assertion == 'quantity':
        unit = UNITS[draw.n(len(UNITS))]
        if comma:
            start = 1000 + draw.n(8000)
            for step in range(40):
                value = f'{start + step:,} {unit}'
                if not bad_pair(value, banned):
                    return value
        else:
            start = 2 + draw.n(40)
            for step in range(40):
                value = f'{start + step} {unit}'
                if not bad_pair(value, banned):
                    return value
    else:
        start = draw.n(360)
        for step in range(40):
            day = datetime.date(2026, 1, 1) + datetime.timedelta(days=(start + step) % 360)
            value = f'{day.day} {MONTHS[day.month - 1]} {day.year}'
            if not bad_pair(value, banned):
                return value
    raise SystemExit('no value')


def alt_value(draw, assertion, current, banned):
    if assertion == 'quantity':
        num_s, unit = current.rsplit(' ', 1)
        base = int(num_s.replace(',', ''))
        bump = 8 + draw.n(11)
        for step in range(1, 40):
            value = f'{base + bump + step} {unit}'
            if not bad_pair(value, banned):
                return value
    elif assertion == 'date':
        day_s, month, year = current.split(' ')
        day = int(day_s)
        start = MONTHS.index(month)
        for step in range(1, 12):
            month_i = (start + step) % 12
            try:
                datetime.date(int(year), month_i + 1, day)
            except ValueError:
                continue
            value = f'{day} {MONTHS[month_i]} {year}'
            if not bad_pair(value, banned):
                return value
    else:
        pool = LOCS if assertion == 'location' else ORGS
        start = draw.n(len(pool))
        for step in range(len(pool)):
            value = pool[(start + step) % len(pool)]
            if not bad_pair(value, banned):
                return value
    raise SystemExit('no alt')


def sentence(cue, subject, value, layout):
    return FRAMES[cue][layout % 2].format(s=subject, v=value)


def rating_line(rating, qmark, layout):
    if rating == 'reliable':
        if layout % 2:
            return 'A pencil note says source rated reliable.'
        return 'The desk card reads source rated reliable.'
    if rating == 'probably_reliable':
        if layout % 2:
            return 'A pencil note calls the origin probably reliable.'
        return 'The desk card calls the origin probably reliable.'
    if qmark:
        return 'The desk card marks the origin questionable.'
    return 'The desk card marks the origin doubtful.'


def claim_line(layout, cid, cue, subject, value):
    return f'{INTROS[layout]} {cid}. {sentence(cue, subject, value, layout)}'


def render(layout, tag, rid, rating, claims, sources):
    claim_lines = [item['line'] for item in claims]
    source_lines = []
    for src in sources:
        source_lines.append(SRC_PREFIX[layout] + src['name'])
        source_lines.extend(src['lines'])
    blocks = {
        0: [
            'COASTAL FUSION SPOT SHEET', f'batch {tag}', f'Known item {rid}', rating, '',
            'Filed report text', *claim_lines, '',
            'Collateral pulls from outside the filing', *source_lines, '',
            'The spot sheet keeps the known reporting separate from the collateral pulls.',
            'Distribution is the watch floor. Illegible margin on the carbon was skipped.',
        ],
        1: [
            'COMPARISON PACKET', f'batch {tag}',
            'Outside extracts sit in front of the filed note.', *source_lines, '',
            f'Filed note {rid}', rating, *claim_lines, '',
            'The extracts were pulled by the night clerk and left in the folder.',
        ],
        2: [
            'DUTY BLOTTER COPY', f'batch {tag}', f'Piece {rid} remains the known reporting.', rating, '',
            'Known reporting block', *claim_lines, '',
            'Records from other desks', *source_lines, '',
            'Retrieved at the shift change. A smudged line was left out.',
        ],
        3: [
            'From the port watch desk', 'To the folder on the night desk', f'batch {tag}',
            f'About item {rid}', rating, '',
            'What the report states', *claim_lines, '',
            'What the other sources recorded', *source_lines, '',
            'Sent during the night watch. No other attachment was readable.',
        ],
        4: [
            'FIELD NOTEBOOK PAGE', f'batch {tag}', f'Notebook filed item {rid}', rating, '',
            *claim_lines, '', 'Clipped outside extracts', *source_lines, '',
            'Pencil note says the third carbon was not copied.',
        ],
        5: [
            'SENSOR AND LEDGER FOLDER', f'batch {tag}', f'Originator text for {rid}', rating, '',
            *claim_lines, '', 'Sensor and ledger slips', *source_lines, '',
            'Slips were gathered after sunrise. One slip had no time mark.',
        ],
        6: [
            'DISSEMINATION COVER', f'batch {tag}', f'Report body {rid}',
            'Handling is floor only', rating, '',
            *claim_lines, '', 'Annex of independent logs', *source_lines, '',
            'Cover ends. Do not add lines by hand.',
        ],
        7: [
            'INTERVIEW MEMORANDUM', f'batch {tag}', f'Statement on file under {rid}', rating, '',
            *claim_lines, '', 'Comparison material gathered the same night', *source_lines, '',
            'The memorandum was typed from the notebook and the attached slips.',
        ],
        8: [
            'DESK COPY WITH PULLS', f'batch {tag}', f'Desk copy {rid}', rating, '',
            *claim_lines, '', 'Pulled from other files', *source_lines, '',
            'Clerk initialed the folder in the morning. A loose receipt was set aside.',
        ],
        9: [
            'ORIGINAL ITEM AND SLIPS', f'batch {tag}', f'Original item {rid}', rating, '',
            *claim_lines, '', 'Second-source slips', *source_lines, '',
            'End of the packet. The back page was blank.',
        ],
    }
    return chr(10).join(blocks[layout])


def cue_for(assertion, flip, kind):
    return CUES[assertion][(flip + kind) % 2]


def grade(facts):
    statuses = []
    for claim in facts['claims']:
        support = 0
        contra = 0
        subj = ' '.join(claim['subject'].split()).lower()
        stated_value = ' '.join(claim['stated_value'].split()).lower()
        for src in facts['sources']:
            for obs in src['observations']:
                if ' '.join(obs['subject'].split()).lower() != subj:
                    continue
                if obs['assertion'] != claim['assertion']:
                    continue
                if ' '.join(obs['observed_value'].split()).lower() == stated_value:
                    support += 1
                else:
                    contra += 1
        if contra:
            statuses.append('contradicted')
        elif support:
            statuses.append('corroborated')
        else:
            statuses.append('unverifiable')
    if statuses and all(item == 'corroborated' for item in statuses):
        overall = 'validated'
    elif not any(item == 'corroborated' for item in statuses):
        overall = 'not_validated'
    else:
        overall = 'partially_validated'
    return statuses, overall


def check_facts(text, facts):
    if not stated(text, facts['report_id']):
        raise SystemExit('missing report')
    rating = facts['rating_cue']
    if not any(stated(text, cue, True) for cue in RATING_CUES[rating]):
        raise SystemExit('missing rating')
    for cue, allowed in (
        ('source rated reliable', ('reliable',)),
        ('probably reliable', ('probably_reliable',)),
        ('doubtful', ('doubtful',)),
        ('questionable', ('doubtful',)),
    ):
        if stated(text, cue, True) and rating not in allowed:
            raise SystemExit('extra rating cue')
    used = set()
    for claim in facts['claims']:
        used.add(claim['assertion'])
        for key in ('claim_id', 'subject', 'stated_value'):
            if not claim[key].strip() or not stated(text, claim[key]):
                raise SystemExit('missing claim')
        if not any(stated(text, cue, True) for cue in CUES[claim['assertion']]):
            raise SystemExit('missing claim cue')
    for src in facts['sources']:
        if not src['observations'] or not src['source_name'].strip() or not stated(text, src['source_name']):
            raise SystemExit('missing source')
        for obs in src['observations']:
            used.add(obs['assertion'])
            for key in ('subject', 'observed_value'):
                if not obs[key].strip() or not stated(text, obs[key]):
                    raise SystemExit('missing obs')
            if not any(stated(text, cue, True) for cue in CUES[obs['assertion']]):
                raise SystemExit('missing obs cue')
    for assertion, cues in CUES.items():
        if assertion not in used:
            for cue in cues:
                if stated(text, cue, True):
                    raise SystemExit('stray cue')


def build(seed, index):
    draw = Draw(seed, index)
    pat = PATTERNS[index % len(PATTERNS)]
    layout = index % 10
    tag = TAGS[index % len(TAGS)] + TAGS[(index // len(TAGS)) % len(TAGS)]
    sub_at = draw.n(len(SUBJECTS))
    src_at = draw.n(len(SRC_NAMES))
    subjects = [SUBJECTS[(sub_at + j) % len(SUBJECTS)] for j in range(4)]
    names = [SRC_NAMES[(src_at + j) % len(SRC_NAMES)] for j in range(3)]
    letter = LETTERS[draw.n(len(LETTERS))]
    rid = f'NOTE-{letter}{1000 + draw.n(9000)}'
    banned = set(subjects) | set(names) | set(CIDS) | {rid}
    flip = index % 2
    claims = []
    buckets = [[] for _ in range(pat['src_n'])]
    cursor = 0

    def put(obs):
        nonlocal cursor
        buckets[cursor % pat['src_n']].append(obs)
        cursor += 1

    for spec_i, spec in enumerate(pat['claims']):
        sub_i, assertion, mode, copies, comma = spec
        subject = subjects[sub_i]
        cue = cue_for(assertion, flip, 0)
        value = make_value(draw, assertion, banned, comma)
        banned.add(value)
        claims.append({
            'claim_id': CIDS[spec_i],
            'subject': subject,
            'assertion': assertion,
            'stated_value': value,
            'line': claim_line(layout, CIDS[spec_i], cue, subject, value),
        })
        obs_cue = cue_for(assertion, flip, 1)
        if mode == 'yes':
            for copy_i in range(copies):
                shown = value
                lowered = value.lower()
                if pat.get('fold') == assertion and copy_i == 0 and lowered != value and not bad_pair(lowered, banned):
                    shown = lowered
                    banned.add(shown)
                put({
                    'subject': subject,
                    'assertion': assertion,
                    'observed_value': shown,
                    'line': sentence(obs_cue, subject, shown, layout),
                })
        elif mode == 'no':
            for _copy in range(copies):
                alt = alt_value(draw, assertion, value, banned)
                banned.add(alt)
                put({
                    'subject': subject,
                    'assertion': assertion,
                    'observed_value': alt,
                    'line': sentence(obs_cue, subject, alt, layout),
                })
        elif mode == 'split':
            put({
                'subject': subject,
                'assertion': assertion,
                'observed_value': value,
                'line': sentence(obs_cue, subject, value, layout),
            })
            alt = alt_value(draw, assertion, value, banned)
            banned.add(alt)
            put({
                'subject': subject,
                'assertion': assertion,
                'observed_value': alt,
                'line': sentence(obs_cue, subject, alt, layout),
            })
        elif mode == 'gap':
            pass
        else:
            raise SystemExit('mode')
    for sub_i, assertion in pat['extra']:
        if any(c['subject'] == subjects[sub_i] and c['assertion'] == assertion for c in claims):
            raise SystemExit('extra hits a claim')
        value = make_value(draw, assertion, banned, False)
        banned.add(value)
        obs_cue = cue_for(assertion, flip, 1)
        put({
            'subject': subjects[sub_i],
            'assertion': assertion,
            'observed_value': value,
            'line': sentence(obs_cue, subjects[sub_i], value, layout),
        })
    if index % 3 == 1 and buckets[0]:
        buckets[0].reverse()
    sources = []
    for slot, obs_list in enumerate(buckets):
        if not obs_list:
            raise SystemExit('empty source')
        sources.append({
            'name': names[slot],
            'lines': [obs['line'] for obs in obs_list],
            'observations': [
                {'subject': obs['subject'], 'assertion': obs['assertion'], 'observed_value': obs['observed_value']}
                for obs in obs_list
            ],
        })
    rate = rating_line(pat['rating'], pat.get('qmark', False), layout)
    text = render(layout, tag, rid, rate, claims, sources)
    facts = {
        'report_id': rid,
        'rating_cue': pat['rating'],
        'claims': [
            {'claim_id': c['claim_id'], 'subject': c['subject'], 'assertion': c['assertion'],
             'stated_value': c['stated_value']}
            for c in claims
        ],
        'sources': [
            {'source_name': src['name'], 'observations': src['observations']}
            for src in sources
        ],
    }
    check_facts(text, facts)
    got, overall = grade(facts)
    if tuple(got) != pat['want'] or overall != pat['overall']:
        raise SystemExit('grade mismatch')
    return {'id': f'v-t894-{index:02d}', 'sample_no': SAMPLE_NO, 'input': text, 'facts': facts}


def template(text):
    folded = []
    run = False
    for ch in text:
        if ch.isdigit():
            if not run:
                folded.append('0')
                run = True
        else:
            folded.append(ch)
            run = False
    squashed = []
    space = False
    for ch in folded:
        if ch.isspace():
            if not space:
                squashed.append(' ')
                space = True
        else:
            squashed.append(ch)
            space = False
    return ''.join(squashed)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    rows = [build(args.seed, i) for i in range(args.per_task)]
    seen_id = set()
    seen_in = set()
    counts = {}
    for row in rows:
        folded = ' '.join(row['input'].split()).lower()
        if row['id'] in seen_id or folded in seen_in:
            raise SystemExit('duplicate')
        seen_id.add(row['id'])
        seen_in.add(folded)
        key = template(row['input'])
        counts[key] = counts.get(key, 0) + 1
    if len(rows) >= 2 and max(counts.values()) > len(rows) // 2:
        raise SystemExit('variety')
    for row in rows:
        sys.stdout.write(json.dumps(row) + chr(10))


if __name__ == '__main__':
    main()
