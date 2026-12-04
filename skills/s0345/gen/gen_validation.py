#!/usr/bin/env python3
'''Blind validation rows for sample 345, back up network data.'''

import argparse
import hashlib
import json

SAMPLE_NO = 345

SOURCES = (
    'FS-NORTH-01',
    'NAS-LAB-12',
    'SRV-FILE-07',
    'VOL-ARCHIVE-3',
    'SHARE-EAST-04',
    'DFS-ROOT-02',
    'SAN-LUN-18',
    'HOME-TIER-A',
    'PROJ-VOL-09',
    'MAIL-STORE-6',
)

DESTS = (
    'VAULT-B2',
    'TAPE-LIB-C',
    'REPL-SITE-2',
    'B2-COLD-09',
    'DR-VAULT-4',
    'CLOUD-REP-1',
    'OFFSITE-K7',
    'ARRAY-BAK-3',
    'LOCKER-D1',
    'SNAP-POOL-8',
)

CUES = {
    'success': ('completed', 'success', 'ok'),
    'partial': ('partial', 'warnings'),
    'failed': ('failed', 'error', 'aborted'),
}

OPS = (
    'R. Quinn',
    'M. Pell',
    'A. Shah',
    'L. Ortega',
    'C. Nguyen',
    'D. Walsh',
    'P. Alvarez',
    'T. Berg',
    'H. Patel',
    'N. Costa',
)

SITES = (
    'North Hall',
    'East Annex',
    'Lab Wing',
    'Dock Office',
    'River Depot',
    'Maple Yard',
    'Cedar Barn',
    'Stone Gate',
    'Mill Court',
    'Pine Field',
)


def u64(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:8], 'big')


def last_run_for(seed, index):
    h = u64(seed, 2000 + index)
    year = 2025 + (h % 2)
    month = 1 + ((h // 2) % 12)
    day = 1 + ((h // 24) % 28)
    if index % 10 == 0:
        clock = '00:00'
    elif index % 10 == 1:
        clock = '23:59'
    elif index % 10 == 2:
        clock = '00:01'
    elif index % 10 == 3:
        clock = '12:00'
    else:
        hour = (h // 700) % 24
        minute = (h // 17000) % 60
        clock = f'{hour:02d}:{minute:02d}'
    return f'{year:04d}-{month:02d}-{day:02d} {clock}'


def tpl_night(c):
    source = c['source']
    destination = c['destination']
    cue = c['cue']
    stamp = c['last_run']
    op = c['op']
    site = c['site']
    ticket = c['ticket']
    gb = c['gb']
    files = c['files']
    return '\n'.join((
        f'Night operations log, {site}.',
        'Desk: network support.',
        f'Technician {op} was assigned to back up network data before the patch window.',
        f'The job card names one share, {source}, and the repository beside it, {destination}.',
        f'When the appliance returned, the flag read {cue} and the finish clock on that same line is {stamp}.',
        f'The counter under the line shows {gb} GB and {files} files.',
        f'Ticket BK-{ticket} stays with this packet so the day crew can lift the write freeze.',
        'Steps noted: confirm the share was online, start the copy, record the flag, file this log.',
        'No other share and no other repository are named in this log.',
    ))


def tpl_change(c):
    source = c['source']
    destination = c['destination']
    cue = c['cue']
    stamp = c['last_run']
    op = c['op']
    site = c['site']
    ticket = c['ticket']
    gb = c['gb']
    files = c['files']
    return '\n'.join((
        f'Change record CHG-{ticket} from the network support queue at {site}.',
        f'Change owner {op} scheduled the crew to back up network data ahead of a controller reboot.',
        f'They pointed the job at pool {destination} and selected share {source} for it.',
        f'The clock copied off the panel reads {stamp}, and on the closure line the field tech wrote {cue}.',
        f'Objects compared during the check: {files}. Moved traffic on the change is {gb} GB.',
        'Implementation steps noted: freeze writes, point the job at the pool, run the copy, copy the clock onto this record.',
        'Backout stays on the shelf, and this record names a single job.',
    ))


def tpl_handoff(c):
    source = c['source']
    destination = c['destination']
    cue = c['cue']
    stamp = c['last_run']
    op = c['op']
    site = c['site']
    ticket = c['ticket']
    gb = c['gb']
    files = c['files']
    return '\n'.join((
        'To the network support night list.',
        f'From {op} at {site}.',
        'Subject: handoff for the file-protection window.',
        'The only job tonight was to back up network data after the migration freeze.',
        f'I put the panel time at the top, {stamp}, and the console word beside it is {cue}.',
        f'The share the job names is {source}, and the pool the job names is {destination}.',
        f'About {gb} GB moved under ticket BK-{ticket}, across {files} files.',
        'Left for the incoming shift: the share stays frozen until they read this note.',
    ))


def tpl_register(c):
    source = c['source']
    destination = c['destination']
    cue = c['cue']
    stamp = c['last_run']
    op = c['op']
    site = c['site']
    ticket = c['ticket']
    gb = c['gb']
    files = c['files']
    return '\n'.join((
        'Network data backup register',
        f'Office {site}. Keeper {op}.',
        'This sheet records the desk work to back up network data for a single share.',
        'Column order is share, pool, word, clock, gigabytes, ticket.',
        f'{source}, {destination}, {cue}, {stamp}, {gb}, BK-{ticket}',
        f'File count written in the margin: {files}.',
        'Keeper checklist: one row, margins filled, sheet scanned into the night packet.',
        'End of the register. The sheet has one data row and no continuation page.',
    ))


def tpl_work(c):
    source = c['source']
    destination = c['destination']
    cue = c['cue']
    stamp = c['last_run']
    op = c['op']
    site = c['site']
    ticket = c['ticket']
    gb = c['gb']
    files = c['files']
    return '\n'.join((
        f'Work order WO-{ticket}.',
        f'Craft: network support specialist. Location: {site}. Assigned to {op}.',
        'The instruction block says to back up network data and to circle the appliance word.',
        f'The word circled on the form is {cue}, and the panel time copied under that circle is {stamp}.',
        f'The target library printed on the form is {destination}, and the protected share printed on the form is {source}.',
        f'Traffic stamps say {gb} GB and {files} files.',
        'Closeout steps: circle the appliance word, copy the panel time, sign the order, drop it in the night packet.',
        'The signed order is the only backup job in this packet.',
    ))


def tpl_appliance(c):
    source = c['source']
    destination = c['destination']
    cue = c['cue']
    stamp = c['last_run']
    op = c['op']
    site = c['site']
    ticket = c['ticket']
    gb = c['gb']
    files = c['files']
    node = c['node']
    return '\n'.join((
        f'Vault appliance page from node bx-{node} in the {site} rack.',
        f'Network support opened the page so {op} could back up network data.',
        f'The selection pane shows {source}, and the finish clock on the summary band is {stamp}.',
        f'The pool pane shows {destination}, and the footer of the summary band shows {cue}.',
        f'Counters on the band: {gb} GB and {files} files. Export ticket BK-{ticket}.',
        'Export steps: open the selection pane, read the summary band, save this page, attach the ticket.',
        'The desk exported this single job and filed no other page with it.',
    ))


def tpl_calendar(c):
    source = c['source']
    destination = c['destination']
    cue = c['cue']
    stamp = c['last_run']
    op = c['op']
    site = c['site']
    ticket = c['ticket']
    gb = c['gb']
    files = c['files']
    return '\n'.join((
        f'Maintenance calendar at {site}, owned by {op} of network support.',
        'The entry title is back up network data.',
        f'Inside the entry the pool is {destination} and the code stored on the entry is {cue}.',
        f'The share stored on the entry is {source} and the clock stored on the entry is {stamp}.',
        f'Linked ticket BK-{ticket} and size {gb} GB sit in the notes, with {files} files.',
        'Filing steps: save the entry, link the ticket, leave no second entry for that share.',
    ))


def tpl_backupd(c):
    source = c['source']
    destination = c['destination']
    cue = c['cue']
    stamp = c['last_run']
    op = c['op']
    site = c['site']
    ticket = c['ticket']
    gb = c['gb']
    files = c['files']
    node = c['node']
    return '\n'.join((
        f'Excerpt from backupd, pulled by network support at {site}.',
        f'Tech {op} attached the excerpt to a packet whose task line is back up network data.',
        f'Header comment names policy nightly-files and pid {node}.',
        f'WHEN {stamp}',
        f'SHARE {source}',
        f'POOL {destination}',
        f'WORD {cue}',
        f'Trailer counters: {gb} GB, {files} files, ticket BK-{ticket}.',
        'Pull steps: copy the header, keep the job lines, attach the excerpt to the packet.',
        'End of excerpt. The lines above are the whole job.',
    ))


def tpl_ticket(c):
    source = c['source']
    destination = c['destination']
    cue = c['cue']
    stamp = c['last_run']
    op = c['op']
    site = c['site']
    ticket = c['ticket']
    gb = c['gb']
    files = c['files']
    return '\n'.join((
        f'Service desk ticket SD-{ticket} in the network support queue.',
        f'Caller site {site}. Assignee {op}.',
        'The request asks the desk to back up network data on the named share before cutover.',
        f'Work notes say the specialist marked {cue} for share {source}.',
        f'The panel time written under that note is {stamp}, and the library named there is {destination}.',
        f'Transfer size in the same note: {gb} GB and {files} files.',
        'Queue steps: read the request, mark the work notes, leave the ticket for morning review.',
        'The ticket stays in the queue as a single backup job.',
    ))


def tpl_sheet(c):
    source = c['source']
    destination = c['destination']
    cue = c['cue']
    stamp = c['last_run']
    op = c['op']
    site = c['site']
    ticket = c['ticket']
    gb = c['gb']
    files = c['files']
    return '\n'.join((
        f'Storage window sheet for the network support team at {site}.',
        f'Scribe {op} opened the sheet in order to back up network data during the controlled window.',
        f'The only pool on the sheet is {destination} and the time cell reads {stamp}.',
        f'The only share on the sheet is {source} and the result cell reads {cue}.',
        f'Totals line: {gb} GB and {files} files, ticket BK-{ticket}.',
        'Sheet steps: fill the pool cell, fill the time cell, fill the share cell, fill the result cell, file the sheet.',
        'The following window returns to the ordinary weekday cycle.',
    ))


TEMPLATES = (
    tpl_night,
    tpl_change,
    tpl_handoff,
    tpl_register,
    tpl_work,
    tpl_appliance,
    tpl_calendar,
    tpl_backupd,
    tpl_ticket,
    tpl_sheet,
)


def build_row(seed, index):
    slot = 1000 + index * 32
    status = ('success', 'partial', 'failed')[index % 3]
    cues = CUES[status]
    cue = cues[((index // 3) + u64(seed, 4)) % len(cues)]
    source = SOURCES[(u64(seed, 6) + index) % len(SOURCES)]
    destination = DESTS[(u64(seed, 7) + index * 3) % len(DESTS)]
    stamp = last_run_for(seed, index)
    ctx = {
        'source': source,
        'destination': destination,
        'cue': cue,
        'last_run': stamp,
        'op': OPS[(u64(seed, 8) + index) % len(OPS)],
        'site': SITES[(u64(seed, 9) + index * 3) % len(SITES)],
        'ticket': 1000 + (u64(seed, slot + 5) % 9000),
        'gb': 1 + (u64(seed, slot + 6) % 400),
        'files': 10 + (u64(seed, slot + 7) % 990),
        'node': u64(seed, slot + 8) % 80,
    }
    kind = (index + u64(seed, 5)) % len(TEMPLATES)
    text = TEMPLATES[kind](ctx)
    return {
        'id': f'v-t345-{index:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {
            'source': source,
            'destination': destination,
            'status': status,
            'last_run': stamp,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for index in range(args.per_task):
        print(json.dumps(build_row(args.seed, index), ensure_ascii=True))


if __name__ == '__main__':
    main()
