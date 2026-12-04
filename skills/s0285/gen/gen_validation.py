'''Validation cases for systems-engineer working notes.

Each row is a handover packet, notebook page, or filing slip. The system
name sits in the notes header, the build sits after the word release, and
each pad line is seq, id, component, then one sentence.
'''

import argparse
import hashlib
import json
import sys


SAMPLE_NO = 285

HYPHEN = ['db-14', 'rtc-04', 'web-11', 'batch-07']
SINGLE = ['Spooler', 'Watchdog', 'Balancer', 'Indexer']
MULTI = [
    'North Cache Pool',
    'West Fan Bank',
    'Token Desk',
    'Badge Gate',
    'Queue Worker',
    'Mail Relay',
    'Report Engine',
    'File Vault',
    'Edge Proxy',
    'Job Spool',
    'Time Clock',
    'Map Tile',
    'Sensor Bridge',
    'Key Cage',
    'Log Shelf',
    'Meter Board',
    'Invoice Pump',
    'Session Shelf',
]
COMPONENTS = HYPHEN + SINGLE + MULTI

SYSTEMS = [
    'Northline Census Desk',
    'Plover Yard Scheduler',
    'Kestrel Lab Inventory',
    'Marrow Street Ticketing',
    'Cedar Annex Payroll',
    'Brightwater Pump Monitor',
    'Lantern Court Docket',
    'Fallow Ridge Imaging',
    'Copperline Parts Bin',
    'Westmead Clinic Queue',
    'Orchard Lane Roster',
    'Bramble Gate Alerts',
    'Sable Point Router',
    'Hinge Road Archive',
    'Quarry Dock Manifest',
    'Linden Hall Badges',
    'Moss Ferry Catalog',
    'Redcliff Lot Planner',
]

RELEASES = [
    '8.0',
    '1.8',
    '3.2.0',
    '10.4',
    '2.0.1',
    '6.5',
    'v2.4.1',
    '4.11.2',
    '0.9.3',
    '12.0',
]

COUNTS = [4, 6, 8, 5, 10, 7, 9, 4, 6, 8]

KINDS = ['requirement', 'install_action', 'operational_remark']

CUES = {
    'requirement': ['must', 'shall', 'design limit'],
    'install_action': ['install', 'run the', 'copy the'],
    'operational_remark': ['known issue', 'FYI', 'for reference'],
}

TEMPLATES = {
    'must': [
        'The gateway must refuse tokens older than one shift.',
        'Callers must present a current badge token on every request.',
        'Disk use must stay under the allotted share on the data volume.',
        'On the admin port, replies must arrive inside the agreed window.',
    ],
    'shall': [
        'The module shall keep a local journal across a restart.',
        'Nightly jobs shall finish before the morning bell.',
        'A health page shall stay up on the admin port.',
        'Across a full week, the spool shall hold every job.',
    ],
    'design limit': [
        'The open-job count carries a design limit of four hundred.',
        'Session count has a design limit tied to the license seat count.',
        'Payload size has a design limit set by the storage pool.',
        'On the nameplate, fan speed shows a design limit for this unit.',
    ],
    'install': [
        'install the signed package from the ops share before go-live.',
        'During the window, install the driver bundle on this host.',
        'The lab signed the config pack, so install that pack on Monday.',
        'Before the window, install the pkg from the ops share.',
    ],
    'run the': [
        'run the bootstrap script once the volume is mounted.',
        'After the package lands, run the index rebuild.',
        'From the admin home directory, run the smoke check.',
        'When the desk is free, run the boot script and ping them.',
    ],
    'copy the': [
        'copy the license file into the config directory.',
        'Before startup, copy the trust store onto the host.',
        'Into the service directory, copy the unit file.',
        'copy the cfg into the service folder before the bell.',
    ],
    'known issue': [
        'known issue where a weekend restart leaves a stale lock.',
        'After a power blip, there is a known issue on the failover path.',
        'During the monthly patch, a known issue shows up as clock skew.',
        'After a cold boot, a known issue leaves a stale lock.',
    ],
    'FYI': [
        'FYI the vendor office hours shift to Tuesday next month.',
        'Backups now land on the secondary shelf, FYI.',
        'FYI the old admin path still answers on the lab net.',
        'Patch night moved to Wednesday, FYI.',
    ],
    'for reference': [
        'for reference the prior hostname stays in DNS through June.',
        'The spare port map sits in the cabinet binder, for reference.',
        'for reference the prior quarter seating chart is unchanged.',
        'The old port map is in the drawer, for reference.',
    ],
}

LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'


class Stream:
    def __init__(self, seed, n):
        self._buf = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self._pos = 0

    def byte(self):
        if self._pos >= len(self._buf):
            self._buf = hashlib.sha256(self._buf).digest()
            self._pos = 0
        value = self._buf[self._pos]
        self._pos += 1
        return value

    def num(self, mod):
        acc = 0
        for _ in range(4):
            acc = (acc << 8) | self.byte()
        return acc % mod


def tokens(text):
    cleaned = []
    for ch in text.lower():
        if ch.isalnum():
            cleaned.append(ch)
        else:
            cleaned.append(' ')
    return set(''.join(cleaned).split())


def shuffle(items, stream):
    arr = list(items)
    index = len(arr) - 1
    while index > 0:
        swap = stream.num(index + 1)
        arr[index], arr[swap] = arr[swap], arr[index]
        index -= 1
    return arr


def increasing(seqs):
    index = 0
    while index < len(seqs) - 1:
        if seqs[index] >= seqs[index + 1]:
            return False
        index += 1
    return True


def pick_components(stream, k, system, release):
    blocked = tokens(system) | tokens(release)
    chosen = []

    def matches(name, blocked_now, allow_token_overlap):
        if name in chosen:
            return False
        if name in system or system in name:
            return False
        if name in release or release in name:
            return False
        if not allow_token_overlap and not tokens(name).isdisjoint(blocked_now):
            return False
        return True

    def choose(candidates, blocked_now, allow_token_overlap):
        pool = []
        for name in candidates:
            if matches(name, blocked_now, allow_token_overlap):
                pool.append(name)
        if not pool:
            return None
        return pool[stream.num(len(pool))]

    for group in (HYPHEN, SINGLE, MULTI):
        name = choose(group, blocked, False)
        if name is None:
            name = choose(group, blocked, True)
        if name is None:
            name = group[stream.num(len(group))]
        chosen.append(name)
        blocked = blocked | tokens(name)

    target = k - 1 if k >= 6 else k
    guard = 0
    while len(chosen) < target and guard < 50:
        guard += 1
        name = choose(COMPONENTS, blocked, False)
        if name is None:
            name = choose(COMPONENTS, blocked, True)
        if name is None:
            break
        chosen.append(name)
        blocked = blocked | tokens(name)

    if len(chosen) < target:
        for name in COMPONENTS:
            if name not in chosen:
                chosen.append(name)
                if len(chosen) >= target:
                    break

    if k >= 6:
        chosen.append(chosen[stream.num(len(chosen))])
    return chosen[:k]


def take_seqs(stream, k):
    pool = list(range(100, 241))
    picked = []
    while len(picked) < k:
        picked.append(pool.pop(stream.num(len(pool))))
    return picked


def make_id(stream, used, blobs):
    attempt = 0
    while attempt < 400:
        attempt += 1
        letter = LETTERS[stream.num(len(LETTERS))]
        number = stream.num(100)
        eid = letter + '-' + f'{number:02d}'
        if eid in used:
            continue
        if any(eid in blob for blob in blobs):
            continue
        used.add(eid)
        return eid
    raise RuntimeError('id space exhausted')


def sentence_for(kind, ordinal, stream, row_index, used):
    cue = CUES[kind][(row_index + ordinal) % 3]
    options = TEMPLATES[cue]
    start = stream.num(len(options))
    step = 0
    while step < len(options):
        candidate = options[(start + step) % len(options)]
        if candidate not in used:
            used.add(candidate)
            return candidate
        step += 1
    return options[start]


def format_line(style, seq, eid, comp, sentence):
    remark = ''
    if style == 1:
        remark = ' (bench note)'
    elif style == 4:
        remark = ' (wip)'
    elif style == 5:
        remark = ' (ticket open)'
    elif style == 9:
        remark = ' (confirmed)'
    if style == 1:
        core = f'seq  {seq}  |  {eid}  |  {comp}:  {sentence}'
    elif style == 4:
        core = f'seq   {seq} | {eid} | {comp}: {sentence}'
    elif style == 6:
        core = f'seq {seq} | {eid} | {comp}:  {sentence}'
    else:
        core = f'seq {seq} | {eid} | {comp}: {sentence}'
    return core + remark


def join_body(style, lines):
    if style == 2:
        return '\n\n'.join(lines)
    if style == 3:
        return '\n'.join('  ' + line for line in lines)
    if style == 8:
        chunks = []
        for index, line in enumerate(lines):
            if index:
                chunks.append('margin mark on the pad')
            chunks.append(line)
        return '\n'.join(chunks)
    return '\n'.join(lines)


def render(style, system, release, body):
    if style == 0:
        return (
            'ENGINEERING NOTEBOOK\n'
            'Page from the working set\n'
            '\n'
            'notes header\n'
            f'{system}\n'
            '\n'
            f'release {release}\n'
            '\n'
            'Lines below were taken from the pad in the order they were written.\n'
            f'{body}\n'
        )
    if style == 1:
        return (
            'CHANGE PACKET\n'
            'Site systems desk\n'
            '\n'
            f'Tracked build release {release}\n'
            '\n'
            'notes header\n'
            f'{system}\n'
            '\n'
            'The pad lines are rough, with wider gaps and a short trailing remark on each line.\n'
            f'{body}\n'
            'End of packet. Store this with the change record.\n'
        )
    if style == 2:
        return (
            'From: night clerk\n'
            'To: systems desk\n'
            'Subject: working notes to file\n'
            '\n'
            'I am leaving the pad as written so a spec can be drawn from it later.\n'
            '\n'
            'notes header\n'
            f'{system}\n'
            f'release {release}\n'
            '\n'
            f'{body}\n'
            '\n'
            'Thanks,\n'
            'night clerk\n'
        )
    if style == 3:
        return (
            'Review minutes\n'
            'Attendees: shift lead, scribe, clerk\n'
            '\n'
            'notes header\n'
            f'{system}\n'
            '\n'
            f'Build line: release {release}\n'
            '\n'
            'Raw pad, unchanged, indented as in the notebook:\n'
            f'{body}\n'
        )
    if style == 4:
        return (
            'RUNBOOK DRAFT\n'
            'Owner: systems desk\n'
            'Status: scratch, not a published manual.\n'
            '\n'
            f'release {release}\n'
            '\n'
            'notes header\n'
            f'{system}\n'
            '\n'
            'Scratch pad:\n'
            f'{body}\n'
            'Do not treat this pad as the finished manual.\n'
        )
    if style == 5:
        return (
            'TICKET EXPORT\n'
            'Tray: night board\n'
            'Clerk: night desk\n'
            '\n'
            f'release {release}\n'
            '\n'
            'Group: platform\n'
            'notes header\n'
            f'{system}\n'
            '\n'
            'Export of the engineer pad:\n'
            f'{body}\n'
        )
    if style == 6:
        return (
            'BINDER TAB\n'
            'Engineer notes, site folio\n'
            '\n'
            f'release {release}\n'
            '\n'
            'notes header\n'
            f'{system}\n'
            '====================\n'
            '\n'
            f'{body}\n'
        )
    if style == 7:
        return (
            'NIGHT SHIFT LOG\n'
            'Station: build room\n'
            '\n'
            'notes header\n'
            f'{system}\n'
            '\n'
            f'Tracked build release {release}\n'
            '\n'
            f'{body}\n'
            '\n'
            'Logged by: shift lead\n'
        )
    if style == 8:
        return (
            'READINESS REVIEW\n'
            'Chair: scribe\n'
            '\n'
            'Action for the scribe: turn the pad into the spec binder after the review.\n'
            '\n'
            'notes header\n'
            f'{system}\n'
            '\n'
            f'Build line: release {release}\n'
            '\n'
            'Source lines, print order:\n'
            f'{body}\n'
        )
    return (
        'FILING SLIP\n'
        'Desk: platform\n'
        '\n'
        'notes header\n'
        f'{system}\n'
        '\n'
        f'release {release}\n'
        '\n'
        'Pad stored with this slip:\n'
        f'{body}\n'
        'End of slip.\n'
    )


def build_row(seed, i, system, release):
    stream = Stream(seed, i + 1)
    k = COUNTS[i % len(COUNTS)]
    style = i % 10
    comps = pick_components(stream, k, system, release)
    blobs = [system, release] + comps
    used_ids = set()
    eids = []
    for _comp in comps:
        eids.append(make_id(stream, used_ids, blobs))
    seqs = take_seqs(stream, k)
    kinds = []
    offset = 0
    while offset < k:
        kinds.append(KINDS[(i + offset) % 3])
        offset += 1
    used_sentences = set()
    seen = {
        'requirement': 0,
        'install_action': 0,
        'operational_remark': 0,
    }
    records = []
    index = 0
    while index < k:
        kind = kinds[index]
        ordinal = seen[kind]
        seen[kind] = ordinal + 1
        sentence = sentence_for(kind, ordinal, stream, i, used_sentences)
        records.append({
            'entry_id': eids[index],
            'component': comps[index],
            'seq': seqs[index],
            'note_kind': kind,
            'sentence': sentence,
        })
        index += 1
    records = shuffle(records, stream)
    seq_list = []
    for rec in records:
        seq_list.append(rec['seq'])
    if increasing(seq_list):
        records[0], records[-1] = records[-1], records[0]
    lines = []
    entries = []
    for rec in records:
        lines.append(format_line(
            style,
            rec['seq'],
            rec['entry_id'],
            rec['component'],
            rec['sentence'],
        ))
        entries.append({
            'entry_id': rec['entry_id'],
            'component': rec['component'],
            'seq': rec['seq'],
            'note_kind': rec['note_kind'],
        })
    body = join_body(style, lines)
    text = render(style, system, release, body)
    tag = hashlib.sha256(f"{seed}-{i}".encode()).hexdigest()[:8]
    return {
        'id': 'v-' + tag + '-' + f'{i:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {
            'system_name': system,
            'release': release,
            'entries': entries,
        },
    }


def build_rows(seed, n):
    picker = Stream(seed, 0)
    systems = shuffle(SYSTEMS, picker)
    releases = shuffle(RELEASES, picker)
    rows = []
    index = 0
    while index < n:
        rows.append(build_row(
            seed,
            index,
            systems[index % len(systems)],
            releases[index % len(releases)],
        ))
        index += 1
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', dest='per_task', type=int, required=True)
    args = parser.parse_args(argv)
    for row in build_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + '\n')


if __name__ == '__main__':
    main()
