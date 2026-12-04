import argparse
import hashlib
import json
import string
import datetime

EPOCH = datetime.date(2026, 1, 1)
LAST_OFFSET = (datetime.date(2027, 12, 31) - EPOCH).days

PROJECTS = (
    'Bramble Market Vendor Portal',
    'Lakeside Clinic Intake Desk',
    'Cedar Ridge Warehouse Slotting',
    'Lumen Field Ticket Kiosk',
    'Brightwater Utility Billing Refresh',
    'Oak Street Library Catalog Move',
    'Red Lantern Fleet Dispatch',
    'Silverline Bakery Wholesale Site',
    'Pine Hollow School Bus Routing',
    'Westmill Credit Union App Rewrite',
    'Maple Court Lease Administration',
    'Ironwood Municipal Permitting',
    'Blue Heron Marina Reservations',
    'Copper Lane Inventory Rebuild',
    'Stonebridge HR Onboarding Portal',
    'Fairview Dental Charting Suite',
    'Golden Acre Crop Insurance Desk',
    'Riverbend Transit Fare System',
    'Ashford Legal Hold Workspace',
    'Summit Grocery Price File',
)

MILESTONE_NAMES = (
    'Charter Approved',
    'Supplier Agreement Executed',
    'Solution Walkthrough',
    'Controls Audit Cleared',
    'Launch Readiness Confirmed',
    'Steering Approval',
    'Budget Baseline Locked',
    'Site Survey Closed',
    'Records Migration Cutover',
    'Pilot Exit Accepted',
    'Change Board Accepted',
    'Environment Provisioned',
    'UAT Entry',
    'Production Freeze',
    'Sponsor Signoff',
    'Integration Checkpoint',
    'Scope Freeze',
    'Training Window Opened',
    'Hypercare Start',
    'Warranty Handoff',
)

DELIVERABLE_NAMES = (
    'Requirements Packet',
    'Scenario Script',
    'Staff Handbook',
    'Release Bulletin',
    'Shift Runbook',
    'Interface Specification',
    'Cutover Checklist',
    'Data Mapping Workbook',
    'Lesson Slides',
    'Support FAQ Sheet',
    'Architecture Brief',
    'Risk Register Export',
    'Acceptance Packet',
    'Configuration Workbook',
    'Privacy Impact Writeup',
    'Rollout Communication',
    'Backup Procedure',
    'Invoice Layout',
    'Access Matrix',
    'Lessons Log',
)

CUES = {
    'milestone': ('Milestone', 'milestone'),
    'deliverable': ('Deliverable', 'deliverable'),
}

COUNTS = (4, 12, 6, 5, 8, 7, 9, 4, 11, 10)

KIND_CYCLE = (
    'ontime',
    'early',
    'late',
    'progress',
    'zero',
    'overdue',
    'hundred_open',
    'partial_done',
)

CARD_ORDERS = (
    ('cue', 'name', 'due', 'fin', 'pct'),
    ('pct', 'name', 'fin', 'cue', 'due'),
    ('fin', 'due', 'name', 'pct', 'cue'),
    ('name', 'pct', 'cue', 'due', 'fin'),
    ('due', 'cue', 'pct', 'fin', 'name'),
)

INTROS = (
    'SCHEDULING-NOTE\nFrom: Scheduling Office\nTo: Core team\nSubject: Weekly watch\n\nUse this note to monitor project milestones and deliverables.\nRead each entry from top to bottom.',
    'STEERING-PACKET\nPrepared for the review session by the PMO coordinator.\n\nMembers monitor project milestones and deliverables from the table.\nRead the table from left to right.',
    'REVIEW-MINUTES\nPresent: sponsor delegate, build lead, test lead, field lead.\n\nThe group met to monitor project milestones and deliverables.\nRead each sentence as one tracker row.',
    'WORKBOOK-DROP\nSource file: scheduler-export.txt\n\nColumns below monitor project milestones and deliverables.\nRead each pipe row as one tracker row.',
    'SPLIT-REGISTER\nPosted for the program room wall.\n\nUpper and lower bands monitor project milestones and deliverables.\nRead the upper band before the lower band.',
    'CARD-STACK\nPulled from the live register for the desk copy.\n\nEach card is used to monitor project milestones and deliverables.\nRead each card as one tracker row.',
    'NARRATIVE-STATUS\nWritten for the project file by the PMO coordinator.\n\nThese paragraphs monitor project milestones and deliverables.\nRead each paragraph as one tracker row.',
    'OUTLINE-LOG\nHeld at the coordinator desk as the working copy.\n\nEntries monitor project milestones and deliverables.\nRead each block as one tracker row.',
    'CONTROL-LOG\nPosted in the program room.\n\nBands monitor project milestones and deliverables.\nRead the upper band before the lower band.',
    'CORE-MEMO\nTo: core team\nFrom: PMO coordinator\n\nThis list is how we monitor project milestones and deliverables.\nRead each slash line as one tracker row.',
)

NOTES = (
    'Distribution is the core team and the sponsor delegate.',
    'Bring this packet and ignore side spreadsheets.',
    'The chair kept the discussion on the printed rows.',
    'The export is the system of record for this period.',
    'Bands follow the order stored in the tracker.',
    'Cards were pulled straight from the live register.',
    'Wording follows the coordinator narrative for the file.',
    'The outline is the working copy held at the desk.',
    'The control log stays in the program room.',
    'Reply on the thread if a row needs a walk-through.',
)

FOOTS = (
    'End of scheduling note',
    'End of steering packet',
    'End of review minutes',
    'End of workbook drop',
    'End of split register',
    'End of card stack',
    'End of narrative status',
    'End of outline log',
    'End of control log',
    'End of core memo',
)

METAS = (
    {
        'mode': 'stack',
        'order': ('cue', 'name', 'due', 'fin', 'pct'),
        'labels': ('Due', 'Finished', 'Complete'),
        'date_label': 'As of',
        'tag': 'Entry',
    },
    {
        'mode': 'table',
        'order': ('pct', 'fin', 'name', 'due', 'cue'),
        'labels': ('Due date', 'Finish date', 'Percent'),
        'date_label': 'Status date',
        'tag': '',
    },
    {
        'mode': 'prose',
        'order': ('fin', 'pct', 'cue', 'due', 'name'),
        'labels': ('due', 'finished', 'completion'),
        'date_label': 'Meeting date',
        'tag': '',
    },
    {
        'mode': 'table',
        'order': ('fin', 'pct', 'due', 'cue', 'name'),
        'labels': ('Due column', 'Finish column', 'Done'),
        'date_label': 'Export date',
        'tag': '',
    },
    {
        'mode': 'band-stack',
        'order': ('name', 'cue', 'due', 'pct', 'fin'),
        'labels': ('Target', 'Actual finish', 'Portion'),
        'date_label': 'Sheet date',
        'tag': '',
    },
    {
        'mode': 'cards',
        'order': ('cue', 'name', 'due', 'fin', 'pct'),
        'labels': ('Scheduled', 'Closed', 'Progress'),
        'date_label': 'Print date',
        'tag': 'Card',
    },
    {
        'mode': 'prose',
        'order': ('name', 'due', 'pct', 'fin', 'cue'),
        'labels': ('Due on', 'Finished on', 'Marked'),
        'date_label': 'Narrative date',
        'tag': '',
    },
    {
        'mode': 'outline',
        'order': ('due', 'name', 'cue', 'fin', 'pct'),
        'labels': ('Deadline', 'End date', 'Share'),
        'date_label': 'Outline date',
        'tag': 'Block',
    },
    {
        'mode': 'band-slash',
        'order': ('fin', 'due', 'pct', 'name', 'cue'),
        'labels': ('Plan date', 'Finish', 'Level'),
        'date_label': 'Log date',
        'tag': '',
    },
    {
        'mode': 'slash',
        'order': ('pct', 'cue', 'fin', 'name', 'due'),
        'labels': ('Owed by', 'Closed on', 'Readout'),
        'date_label': 'Memo date',
        'tag': '',
    },
)


def pick(seed, n, mod):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:8], 'big') % mod


def to_iso(offset):
    return (EPOCH + datetime.timedelta(days=offset)).isoformat()


def contains_term(text, term):
    alnum = string.ascii_letters + string.digits
    start = 0
    while True:
        found = text.find(term, start)
        if found < 0:
            return False
        left = found == 0 or text[found - 1] not in alnum
        end = found + len(term)
        right = end == len(text) or text[end] not in alnum
        if left and right:
            return True
        start = found + 1


def apply_kind(kind, report_off, a, b, c):
    if kind == 'ontime':
        due = a % (report_off + 1)
        return due, due, 100
    if kind == 'early':
        due = 1 + (a % report_off)
        fin = b % due
        return due, fin, 100
    if kind == 'late':
        due = a % report_off
        gap = report_off - due
        fin = due + 1 + (b % gap)
        return due, fin, 100
    if kind == 'progress':
        due = min(LAST_OFFSET, report_off + 1 + (a % 150))
        pct = 10 + (b % 80)
        return due, None, pct
    if kind == 'zero':
        due = min(LAST_OFFSET, report_off + 1 + (a % 150))
        return due, None, 0
    if kind == 'overdue':
        due = a % report_off
        pct = b % 100
        return due, None, pct
    if kind == 'hundred_open':
        due = min(LAST_OFFSET, report_off + 1 + (a % 150))
        return due, None, 100
    if kind == 'partial_done':
        fin = a % (report_off + 1)
        due = b % (LAST_OFFSET + 1)
        pct = c % 100
        return due, fin, pct
    raise SystemExit('bad kind')


def specialize(i, rows, report_off):
    slot = i % 10
    if slot == 0:
        rows[3]['due_off'] = 20
        rows[3]['fin_off'] = 35
        rows[3]['percent_complete'] = 100
    elif slot == 1:
        rows[2]['percent_complete'] = 0
        rows[2]['fin_off'] = None
    elif slot == 2:
        rows[3]['due_off'] = max(0, report_off - 15)
        rows[3]['fin_off'] = report_off
        rows[3]['percent_complete'] = 100
    elif slot == 3:
        rows[3]['due_off'] = 50
        rows[3]['fin_off'] = 12
        rows[3]['percent_complete'] = 64
    elif slot == 4:
        rows[0]['due_off'] = report_off - 3
        rows[0]['fin_off'] = report_off
        rows[0]['percent_complete'] = 100
    elif slot == 5:
        rows[1]['due_off'] = min(LAST_OFFSET, report_off + 45)
        rows[1]['fin_off'] = None
        rows[1]['percent_complete'] = 100
    elif slot == 6:
        fin = report_off // 2
        rows[3]['due_off'] = fin - 5
        rows[3]['fin_off'] = fin
        rows[3]['percent_complete'] = 1
    elif slot == 7:
        rows[1]['due_off'] = report_off
        rows[1]['fin_off'] = None
        rows[1]['percent_complete'] = 25
        rows[3]['due_off'] = min(LAST_OFFSET, report_off + 12)
        rows[3]['fin_off'] = None
        rows[3]['percent_complete'] = 10
    elif slot == 8:
        rows[0]['due_off'] = 0
        rows[0]['fin_off'] = 0
        rows[0]['percent_complete'] = 100
        rows[1]['due_off'] = LAST_OFFSET
        rows[1]['fin_off'] = None
        rows[1]['percent_complete'] = 20
    elif slot == 9:
        rows[2]['fin_off'] = None
        rows[2]['percent_complete'] = 100
        if rows[2]['due_off'] >= report_off:
            rows[2]['due_off'] = report_off - 1


def ensure_mix(rows, report_off):
    if not any(row['fin_off'] is None for row in rows):
        rows[1]['fin_off'] = None
    if not any(row['fin_off'] is not None for row in rows):
        rows[0]['fin_off'] = min(rows[0]['due_off'], report_off)
        rows[0]['percent_complete'] = 100
    if all(row['percent_complete'] == 100 for row in rows):
        rows[1]['percent_complete'] = 35
        rows[1]['fin_off'] = None
    if not any(row['percent_complete'] == 100 for row in rows):
        rows[0]['percent_complete'] = 100
        if rows[0]['fin_off'] is None:
            rows[0]['fin_off'] = min(rows[0]['due_off'], report_off)
    if not any(row['due_off'] > report_off for row in rows):
        rows[1]['due_off'] = min(LAST_OFFSET, report_off + 9)
        rows[1]['fin_off'] = None
    if not any(row['due_off'] < report_off for row in rows):
        rows[2]['due_off'] = max(0, report_off - 4)
        rows[2]['fin_off'] = None


def clamp_rows(rows, report_off):
    for row in rows:
        if row['due_off'] < 0:
            row['due_off'] = 0
        if row['due_off'] > LAST_OFFSET:
            row['due_off'] = LAST_OFFSET
        if row['fin_off'] is not None:
            if row['fin_off'] < 0:
                row['fin_off'] = 0
            if row['fin_off'] > report_off:
                row['fin_off'] = report_off
        if row['percent_complete'] < 0:
            row['percent_complete'] = 0
        if row['percent_complete'] > 100:
            row['percent_complete'] = 100


def sync_row(row):
    pct = row['percent_complete']
    row['due_date'] = to_iso(row['due_off'])
    if row['fin_off'] is None:
        row['finished_date'] = 'none'
    else:
        row['finished_date'] = to_iso(row['fin_off'])
    if row['style'] == 0:
        row['pct_s'] = str(pct) + '%'
    else:
        row['pct_s'] = str(pct) + ' percent'


def shuffle(rows, seed, tag):
    out = list(rows)
    j = len(out) - 1
    while j > 0:
        r = pick(seed, '218-%s-sh-%s' % (tag, j), j + 1)
        out[j], out[r] = out[r], out[j]
        j -= 1
    return out


def arrange(layout, rows, seed, i):
    if layout in (4, 8):
        first = 'milestone' if layout == 4 else 'deliverable'
        lead = [row for row in rows if row['item_type'] == first]
        tail = [row for row in rows if row['item_type'] != first]
        return shuffle(lead, seed, '%s-a' % i) + shuffle(tail, seed, '%s-b' % i)
    return shuffle(rows, seed, str(i))


def stack_lines(row, order, labels):
    due_l, fin_l, pct_l = labels
    shown = {
        'cue': row['cue'],
        'name': row['name'],
        'due': due_l + ' ' + row['due_date'],
        'fin': fin_l + ' ' + row['finished_date'],
        'pct': pct_l + ' ' + row['pct_s'],
    }
    return [shown[key] for key in order]


def table_lines(rows, order, labels):
    head = {
        'cue': 'Class',
        'name': 'Title',
        'due': labels[0],
        'fin': labels[1],
        'pct': labels[2],
    }
    lines = ['| ' + ' | '.join(head[key] for key in order) + ' |']
    lines.append('| ' + ' | '.join('---' for key in order) + ' |')
    for row in rows:
        cell = {
            'cue': row['cue'],
            'name': row['name'],
            'due': row['due_date'],
            'fin': row['finished_date'],
            'pct': row['pct_s'],
        }
        lines.append('| ' + ' | '.join(cell[key] for key in order) + ' |')
    return lines


def prose_lines(rows, labels, seed, i):
    due_l, fin_l, pct_l = labels
    lines = []
    j = 0
    for row in rows:
        pat = pick(seed, '218-%s-pat-%s' % (i, j), 3)
        cue = row['cue']
        name = row['name']
        due = row['due_date']
        fin = row['finished_date']
        pct_s = row['pct_s']
        if pat == 0:
            line = cue + '. ' + name + '. ' + due_l + ' ' + due + '. ' + fin_l + ' ' + fin + '. ' + pct_l + ' ' + pct_s + '.'
        elif pat == 1:
            line = pct_l + ' ' + pct_s + '. ' + name + '. ' + cue + '. ' + fin_l + ' ' + fin + '. ' + due_l + ' ' + due + '.'
        else:
            line = name + '. ' + fin_l + ' ' + fin + '. ' + due_l + ' ' + due + '. ' + pct_l + ' ' + pct_s + '. ' + cue + '.'
        lines.append(line)
        lines.append('')
        j += 1
    return lines


def slash_lines(rows, order, labels):
    lines = []
    for row in rows:
        lines.append(' / '.join(stack_lines(row, order, labels)))
    return lines


def stack_block(rows, order, labels, tag):
    lines = []
    for row in rows:
        lines.append(tag)
        lines.append(' | '.join(stack_lines(row, order, labels)))
    return lines


def card_lines(rows, labels):
    lines = []
    j = 0
    for row in rows:
        order = CARD_ORDERS[j % len(CARD_ORDERS)]
        lines.append('Card')
        lines.append(' | '.join(stack_lines(row, order, labels)))
        j += 1
    return lines


def outline_block(rows, order, labels):
    lines = []
    for row in rows:
        lines.append('Block')
        for chunk in stack_lines(row, order, labels):
            lines.append('  ' + chunk)
        lines.append('')
    return lines


def band_lines(rows, order, labels, mode):
    first = rows[0]['item_type']
    split = 0
    while split < len(rows) and rows[split]['item_type'] == first:
        split += 1
    if split == 0 or split == len(rows):
        raise SystemExit('empty band')
    if first == 'milestone':
        titles = ('Gate items', 'Work products')
    else:
        titles = ('Work products', 'Gate items')
    groups = (rows[:split], rows[split:])
    sep = ' | ' if mode == 'stack' else ' / '
    lines = []
    k = 0
    while k < 2:
        lines.append(titles[k])
        for row in groups[k]:
            lines.append(sep.join(stack_lines(row, order, labels)))
        lines.append('')
        k += 1
    return lines


def render(layout, project, report, rows, seed, i):
    meta = METAS[layout]
    parts = [
        INTROS[layout],
        project,
        meta['date_label'] + ' ' + report,
        NOTES[layout],
        '',
    ]
    mode = meta['mode']
    order = meta['order']
    labels = meta['labels']
    if mode == 'table':
        parts.extend(table_lines(rows, order, labels))
    elif mode == 'prose':
        parts.extend(prose_lines(rows, labels, seed, i))
    elif mode == 'slash':
        parts.extend(slash_lines(rows, order, labels))
    elif mode == 'stack':
        parts.extend(stack_block(rows, order, labels, meta['tag']))
    elif mode == 'cards':
        parts.extend(card_lines(rows, labels))
    elif mode == 'outline':
        parts.extend(outline_block(rows, order, labels))
    elif mode == 'band-stack':
        parts.extend(band_lines(rows, order, labels, 'stack'))
    elif mode == 'band-slash':
        parts.extend(band_lines(rows, order, labels, 'slash'))
    else:
        raise SystemExit('mode')
    parts.append('')
    parts.append(FOOTS[layout])
    return chr(10).join(parts)


def construct(seed, i, report_off):
    count = COUNTS[i % 10]
    if i % 2 == 0:
        primary = 'milestone'
        secondary = 'deliverable'
    else:
        primary = 'deliverable'
        secondary = 'milestone'
    types = [primary, secondary, primary, secondary]
    j = 4
    while j < count:
        if j % 2 == 0:
            types.append(primary)
        else:
            types.append(secondary)
        j += 1
    pools = {'milestone': MILESTONE_NAMES, 'deliverable': DELIVERABLE_NAMES}
    name_i = {
        'milestone': pick(seed, '218-%s-mb' % i, len(MILESTONE_NAMES)),
        'deliverable': pick(seed, '218-%s-db' % i, len(DELIVERABLE_NAMES)),
    }
    seen = {'milestone': 0, 'deliverable': 0}
    rows = []
    j = 0
    while j < count:
        typ = types[j]
        if j == 0:
            if pick(seed, '218-%s-k0' % i, 2) == 0:
                kind = 'early'
            else:
                kind = 'ontime'
        elif j == 1:
            kind = ('progress', 'zero', 'hundred_open')[pick(seed, '218-%s-k1' % i, 3)]
        elif j == 2:
            kind = 'overdue'
        elif j == 3:
            if pick(seed, '218-%s-k3' % i, 2) == 0:
                kind = 'late'
            else:
                kind = 'partial_done'
        else:
            kind = KIND_CYCLE[pick(seed, '218-%s-kind-%s' % (i, j), len(KIND_CYCLE))]
        a = pick(seed, '218-%s-a-%s' % (i, j), 100000)
        b = pick(seed, '218-%s-b-%s' % (i, j), 100000)
        c = pick(seed, '218-%s-c-%s' % (i, j), 100000)
        due, fin, pct = apply_kind(kind, report_off, a, b, c)
        pool = pools[typ]
        name = pool[name_i[typ]]
        name_i[typ] = (name_i[typ] + 1) % len(pool)
        if seen[typ] < 2:
            cue = CUES[typ][seen[typ]]
        else:
            cue = CUES[typ][pick(seed, '218-%s-cue-%s' % (i, j), 2)]
        seen[typ] += 1
        rows.append({
            'item_type': typ,
            'name': name,
            'due_off': due,
            'fin_off': fin,
            'percent_complete': pct,
            'cue': cue,
            'style': (j + i) % 2,
        })
        j += 1
    return rows


def to_facts(project, report, rows):
    items = []
    for row in rows:
        items.append({
            'item_type': row['item_type'],
            'name': row['name'],
            'due_date': row['due_date'],
            'finished_date': row['finished_date'],
            'percent_complete': row['percent_complete'],
        })
    return {
        'project_name': project,
        'report_date': report,
        'items': items,
    }


def assert_stated(text, facts, rows):
    if 'monitor project milestones and deliverables' not in text:
        raise SystemExit('coverage phrase')
    if not contains_term(text, facts['project_name']):
        raise SystemExit('project missing')
    if not contains_term(text, facts['report_date']):
        raise SystemExit('report missing')
    if facts['report_date'] < '2026-01-01' or facts['report_date'] > '2027-12-31':
        raise SystemExit('report range')
    items = facts['items']
    if len(items) < 4 or len(items) > 12:
        raise SystemExit('count')
    types = set()
    k = 0
    while k < len(items):
        item = items[k]
        row = rows[k]
        types.add(item['item_type'])
        if set(item.keys()) != set(('item_type', 'name', 'due_date', 'finished_date', 'percent_complete')):
            raise SystemExit('item keys')
        if item['item_type'] not in CUES:
            raise SystemExit('type')
        if not item['name'].strip():
            raise SystemExit('empty name')
        if not contains_term(text, item['name']):
            raise SystemExit('name missing')
        if not contains_term(text, item['due_date']):
            raise SystemExit('due missing')
        if item['due_date'] < '2026-01-01' or item['due_date'] > '2027-12-31':
            raise SystemExit('due range')
        if not contains_term(text, item['finished_date']):
            raise SystemExit('fin missing')
        if item['finished_date'] != 'none':
            if item['finished_date'] < '2026-01-01' or item['finished_date'] > facts['report_date']:
                raise SystemExit('fin range')
        if not contains_term(text, row['cue']):
            raise SystemExit('cue missing')
        if row['cue'] not in CUES[item['item_type']]:
            raise SystemExit('cue value')
        pct = item['percent_complete']
        if type(pct) is not int or pct < 0 or pct > 100:
            raise SystemExit('pct type')
        if row['pct_s'] not in (str(pct) + '%', str(pct) + ' percent'):
            raise SystemExit('pct form')
        if not contains_term(text, row['pct_s']):
            raise SystemExit('pct missing')
        k += 1
    if types != set(('milestone', 'deliverable')):
        raise SystemExit('mix')
    if not any(item['finished_date'] == 'none' for item in items):
        raise SystemExit('no open')
    if not any(item['finished_date'] != 'none' for item in items):
        raise SystemExit('no closed')
    if not any(item['percent_complete'] == 100 for item in items):
        raise SystemExit('no hundred')
    if not any(item['percent_complete'] != 100 for item in items):
        raise SystemExit('no partial')


def loose(text):
    return ' '.join(text.lower().split())


def digit_fold(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            while i < n and text[i].isdigit():
                i += 1
            out.append('0')
        elif text[i].isspace():
            while i < n and text[i].isspace():
                i += 1
            out.append(' ')
        else:
            out.append(text[i])
            i += 1
    return ''.join(out).strip()


def id_ok(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    allowed = string.ascii_letters + string.digits + '-'
    for ch in rest:
        if ch not in allowed:
            return False
    return True


def build_case(seed, i):
    report_off = 90 + pick(seed, '218-%s-report' % i, 480)
    report = to_iso(report_off)
    project = PROJECTS[pick(seed, '218-%s-proj' % i, len(PROJECTS))]
    rows = construct(seed, i, report_off)
    specialize(i, rows, report_off)
    ensure_mix(rows, report_off)
    clamp_rows(rows, report_off)
    for row in rows:
        sync_row(row)
    layout = i % 10
    rows = arrange(layout, rows, seed, i)
    facts = to_facts(project, report, rows)
    if set(facts.keys()) != set(('project_name', 'report_date', 'items')):
        raise SystemExit('fact keys')
    text = render(layout, project, report, rows, seed, i)
    assert_stated(text, facts, rows)
    return {
        'id': 'v-t21470-%02d' % i,
        'sample_no': 218,
        'input': text,
        'facts': facts,
    }


def generate(seed, per_task):
    records = []
    seen_ids = set()
    seen_loose = set()
    wording = {}
    i = 0
    while i < per_task:
        record = build_case(seed, i)
        if not id_ok(record['id']) or record['id'] in seen_ids:
            raise SystemExit('id')
        if 'expected' in record:
            raise SystemExit('expected')
        folded = loose(record['input'])
        if folded in seen_loose:
            raise SystemExit('dup input')
        key = digit_fold(record['input'])
        wording[key] = wording.get(key, 0) + 1
        seen_ids.add(record['id'])
        seen_loose.add(folded)
        records.append(record)
        i += 1
    if per_task >= 2 and max(wording.values()) > per_task // 2:
        raise SystemExit('wording')
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for record in generate(args.seed, args.per_task):
        print(json.dumps(record, ensure_ascii=True))


if __name__ == '__main__':
    main()
