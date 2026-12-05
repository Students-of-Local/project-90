import argparse
import hashlib
import json
import sys
from datetime import date, timedelta

PROJECT_NAMES = [
    'Lowmere Corridor Upgrade',
    'Cedar Point Relay Refresh',
    'Marrow Creek Coverage Build',
    'Pine Hollow Sector Overlay',
    'Quarry Lane Fiber Backhaul',
    'Ashford Ridge Site Hardening',
    'Brookfield Link Extension',
    'Stonegate Antenna Swap',
    'Harborline Tower Modernization',
    'Elmwood Sector Expansion',
]
SITE_NAMES = [
    'Brackett Hill Tower 3',
    'Harrow Ridge Tower 7',
    'Kestrel Point Tower 2',
    'Larkspur Bluff Tower 5',
    'Mason Creek Tower 1',
    'Nettle Bay Tower 4',
    'Orchard Flats Tower 6',
    'Pinecrest Knoll Tower 8',
    'Redstone Mesa Tower 2',
    'Sable Run Tower 9',
]
MILESTONE_NAMES = [
    'Foundation pour',
    'Antenna mount',
    'Coax routing',
    'Grounding grid',
    'Lightning protection',
    'Backhaul splice',
    'Radio integration',
    'Site acceptance',
    'Structural inspection',
    'Cable tray install',
    'Power drop',
    'Enclosure seal',
]
OPEN_ITEMS = [
    'Confirm grounding kit delivery',
    'Replace failed surge arrestor',
    'Upload as-built photos',
    'Schedule final inspection',
    'Order replacement coax',
    'Verify tower lighting circuit',
    'Close out punch list',
    'Attach torque log',
    'Coordinate crane window',
    'Update site access badge',
]
STATUSES = ['complete', 'in_progress', 'not_started', 'blocked']
CUES = {
    'complete': ['done', 'complete', 'closed out'],
    'in_progress': ['in progress', 'underway', 'ongoing'],
    'not_started': ['not started', 'pending start', 'queued'],
    'blocked': ['blocked', 'on hold', 'waiting on parts'],
}

def dg(seed, i, tag):
    return hashlib.sha256(f'{seed}-{i}-{tag}'.encode('utf-8')).digest()

def pick(d, seq):
    return seq[int.from_bytes(d[:4], 'big') % len(seq)]

def make_facts(seed, i):
    d = dg(seed, i, 'facts')
    pname = pick(d[0:4], PROJECT_NAMES)
    sname = pick(d[4:8], SITE_NAMES)
    pid = 'PRJ-' + str(1000 + i * 37 + (int.from_bytes(d[8:10], 'big') % 37))
    rdate = (date(2026, 1, 1) + timedelta(days=int.from_bytes(d[10:14], 'big') % 330)).isoformat()
    count = 3 + (d[14] % 3)
    milestones = []
    used = set()
    for j in range(count):
        dj = dg(seed, i, 'ms' + str(j))
        idx = int.from_bytes(dj[0:4], 'big') % len(MILESTONE_NAMES)
        name = MILESTONE_NAMES[idx]
        while name in used:
            idx = (idx + 1) % len(MILESTONE_NAMES)
            name = MILESTONE_NAMES[idx]
        used.add(name)
        if j == 0:
            st = STATUSES[i % len(STATUSES)]
        else:
            st = STATUSES[int.from_bytes(dj[4:6], 'big') % len(STATUSES)]
        if st == 'complete':
            pct = 100
        elif st == 'not_started':
            pct = 0
        elif st == 'blocked':
            pct = int.from_bytes(dj[6:8], 'big') % 81
        else:
            pct = 10 + int.from_bytes(dj[6:8], 'big') % 81
        cue = CUES[st][int.from_bytes(dj[8:10], 'big') % len(CUES[st])]
        milestones.append({'name': name, 'status': st, 'percent_complete': pct, 'cue': cue})
    oi_count = 1 + (d[15] % 3)
    open_items = []
    used_oi = set()
    for j in range(oi_count):
        dj = dg(seed, i, 'oi' + str(j))
        idx = int.from_bytes(dj[0:4], 'big') % len(OPEN_ITEMS)
        item = OPEN_ITEMS[idx]
        while item in used_oi:
            idx = (idx + 1) % len(OPEN_ITEMS)
            item = OPEN_ITEMS[idx]
        used_oi.add(item)
        open_items.append(item)
    facts = {
        'project': {'project_id': pid, 'project_name': pname},
        'site': {'site_name': sname},
        'report_date': rdate,
        'milestones': [{'name': m['name'], 'status': m['status'], 'percent_complete': m['percent_complete']} for m in milestones],
        'open_items': open_items,
    }
    return facts, milestones, open_items, d

def render(template, facts, ms, oi, d):
    p = facts['project']
    s = facts['site']['site_name']
    rd = facts['report_date']
    lines = []
    if template == 0:
        lines = [
            'NORTHLINE FIELD SERVICES',
            'WEEKLY PROJECT STATUS PACKET',
            'Project ID: ' + p['project_id'],
            'Project: ' + p['project_name'],
            'Site: ' + s,
            'Report date: ' + rd,
            '',
            'MILESTONE SCHEDULE',
            'Milestone | Status | Complete',
        ]
        for m in ms:
            lines.append(m['name'] + ' | ' + m['cue'] + ' | ' + str(m['percent_complete']) + '%')
        lines.append('')
        lines.append('OPEN ITEMS')
        for item in oi:
            lines.append('- ' + item)
        lines.append('')
        lines.append('Prepared by: J. Alvarez, field coordinator')
    elif template == 1:
        lines = [
            'FIELDOPS_EXPORT',
            'project_id,project_name,site_name,report_date',
            p['project_id'] + ',' + p['project_name'] + ',' + s + ',' + rd,
            '',
            'milestone_name,status_code,percent',
        ]
        for m in ms:
            lines.append(m['name'] + ',' + m['cue'] + ',' + str(m['percent_complete']) + ' percent')
        lines.append('')
        lines.append('open_item')
        for item in oi:
            lines.append(item)
        lines.append('')
        lines.append('Codebook: status_code uses done, complete, closed out, in progress, underway, ongoing, not started, pending start, queued, blocked, on hold, waiting on parts.')
    elif template == 2:
        lines = [
            'WORK ORDER PACKET',
            'Work order: WO-' + str(4100 + int.from_bytes(d[0:2], 'big') % 800),
            'Project header: ' + p['project_id'] + ' ' + p['project_name'],
            'Site visit: ' + s,
            'Service date: ' + rd,
            'Milestone log:',
        ]
        for m in ms:
            lines.append('- ' + m['name'] + ': ' + m['cue'] + ', ' + str(m['percent_complete']) + '% complete')
        lines.append('Open items:')
        for item in oi:
            lines.append('- ' + item)
        lines.append('Technician: R. Patel')
    elif template == 3:
        lines = [
            'From: dispatch@northline.example',
            'To: project-control@northline.example',
            'Subject: Status update for ' + p['project_id'],
            '',
            'Project ' + p['project_id'] + ' - ' + p['project_name'],
            'Site: ' + s,
            'As of ' + rd,
            '',
            'Milestone notes:',
        ]
        for m in ms:
            lines.append('* ' + m['name'] + ' - ' + m['cue'] + ' at ' + str(m['percent_complete']) + '%')
        lines.append('')
        lines.append('Still open:')
        for item in oi:
            lines.append('* ' + item)
        lines.append('')
        lines.append('Thanks,')
        lines.append('M. Chen')
    elif template == 4:
        lines = [
            'VENDOR INVOICE',
            'Invoice: INV-' + str(7200 + int.from_bytes(d[2:4], 'big') % 700),
            'Project reference: ' + p['project_id'],
            'Project name: ' + p['project_name'],
            'Site: ' + s,
            'Service date: ' + rd,
            'Milestone billing schedule:',
        ]
        for m in ms:
            lines.append(m['name'] + ' - ' + m['cue'] + ' - ' + str(m['percent_complete']) + '%')
        lines.append('Open items carried forward:')
        for item in oi:
            lines.append('- ' + item)
        lines.append('Vendor: Summit Field Supply')
    elif template == 5:
        lines = [
            'DELIVERY LOG',
            'Project: ' + p['project_id'] + ' ' + p['project_name'],
            'Site: ' + s,
            'Log date: ' + rd,
            'Milestone receipt:',
        ]
        for m in ms:
            lines.append(m['name'] + ' | ' + m['cue'] + ' | ' + str(m['percent_complete']) + ' percent')
        lines.append('Open items:')
        for item in oi:
            lines.append('- ' + item)
        lines.append('Driver: T. Brooks')
    elif template == 6:
        lines = [
            'PROJECT CONTROL SHEET',
            'Project ID: ' + p['project_id'],
            'Project name: ' + p['project_name'],
            'Site name: ' + s,
            'Report date: ' + rd,
            'Milestone status:',
        ]
        for m in ms:
            lines.append(m['name'] + ': ' + m['cue'] + ', ' + str(m['percent_complete']) + '%')
        lines.append('Open items:')
        for item in oi:
            lines.append('- ' + item)
        lines.append('Owner: A. Romero')
    elif template == 7:
        lines = [
            'WORKBOOK EXPORT',
            'Tab: Project',
            'project_id: ' + p['project_id'],
            'project_name: ' + p['project_name'],
            'site_name: ' + s,
            'report_date: ' + rd,
            '',
            'Tab: Milestones',
        ]
        for m in ms:
            lines.append(m['name'] + ' / ' + m['cue'] + ' / ' + str(m['percent_complete']) + '%')
        lines.append('')
        lines.append('Tab: Open Items')
        for item in oi:
            lines.append(item)
    elif template == 8:
        lines = [
            'FIELD SERVICE REPORT',
            'Project ' + p['project_id'] + ' - ' + p['project_name'],
            'Tower: ' + s,
            'Report date: ' + rd,
            'Work completed and remaining:',
        ]
        for m in ms:
            lines.append(m['name'] + ' is ' + m['cue'] + ' with ' + str(m['percent_complete']) + '% complete')
        lines.append('Open items:')
        for item in oi:
            lines.append('- ' + item)
        lines.append('Crew lead: S. Okafor')
    else:
        lines = [
            'PURCHASING REGISTER',
            'Project: ' + p['project_id'] + ' ' + p['project_name'],
            'Site: ' + s,
            'Register date: ' + rd,
            'Milestone draw schedule:',
        ]
        for m in ms:
            lines.append(m['name'] + ' - ' + m['cue'] + ' - ' + str(m['percent_complete']) + ' percent')
        lines.append('Open items:')
        for item in oi:
            lines.append('- ' + item)
        lines.append('Buyer: L. Nguyen')
    return '\n'.join(lines)

def make_id(i, d):
    return 'v-' + str(i + 1).zfill(2) + '-' + str(int.from_bytes(d[16:18], 'big') % 10000).zfill(4)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    n = args.per_task
    for i in range(n):
        facts, ms, oi, d = make_facts(args.seed, i)
        text = render(i % 10, facts, ms, oi, d)
        row = {'id': make_id(i, d), 'sample_no': 1345, 'input': text, 'facts': facts}
        sys.stdout.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')

if __name__ == '__main__':
    main()
