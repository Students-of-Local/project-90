import argparse
import hashlib
import json

CLIENTS = ['Mara Ellison', 'Theo Brandt', 'Priya Nandakumar', 'Jonah Whitfield', 'Elena Vasquez', 'Marcus Okafor', 'Sofia Lindqvist', 'Devon Park', 'Amara Bello', 'Lucas Moreau', 'Nina Petrova', 'Owen Gallagher']

LABELS = ['Produce /s/ in initial position of words', 'Follow two-step directions', 'Name common objects from pictures', 'Use past tense -ed in sentences', 'Answer wh- questions about a short story', 'Produce /r/ in final position of words', 'Request help using a two-word phrase', 'Identify main idea after listening', 'Use spatial concepts in, on, under', 'Complete a 3-step classroom routine', 'Produce /th/ in medial position', 'Retell a story with 3 events']

def digest(seed, n):
    return hashlib.sha256((str(seed) + '-' + str(n)).encode()).digest()

def byte(d, i):
    return d[i % len(d)]

def pct(x, style):
    if style == 0:
        return str(x) + '%'
    return str(x) + ' percent'

def type_phrase(t, style):
    if t == 'full':
        if style == 0:
            return 'full session'
        return 'full'
    if style == 0:
        return 'partial session'
    if style == 1:
        return 'cut short'
    return 'left early'

def make_row(seed, n):
    d = digest(seed, n)
    client = CLIENTS[byte(d, 0) % len(CLIENTS)]
    n_obj = 1 + (byte(d, 1) % 3)
    start = byte(d, 2) % len(LABELS)
    labels = []
    for i in range(n_obj):
        labels.append(LABELS[(start + i * 3 + byte(d, 3)) % len(LABELS)])
    objectives = []
    for oi in range(n_obj):
        label = labels[oi]
        target = 70 + (byte(d, 4 + oi) % 26)
        baseline = 20 + (byte(d, 8 + oi) % 46)
        if baseline >= target:
            baseline = max(0, target - 10)
        n_sess = 2 + (byte(d, 12 + oi) % 3)
        month = 3 + ((byte(d, 16 + oi) + oi) % 3)
        day = 1 + (byte(d, 20 + oi) % 10)
        sessions = []
        for si in range(n_sess):
            if si == 0:
                stype = 'full'
            else:
                stype = 'partial' if (byte(d, 24 + oi * 4 + si) % 3 == 0) else 'full'
            if n % 3 == 0 and oi == 0 and si == 1:
                stype = 'partial'
            cur_day = day + si * 2
            date = format(month, '02d') + '/' + format(cur_day, '02d')
            trials = [5, 10, 12, 20][byte(d, 28 + oi * 4 + si) % 4]
            if stype == 'partial' and trials > 10:
                trials = 5 + (byte(d, 30 + oi * 4 + si) % 6)
            correct = byte(d, 32 + oi * 4 + si) % (trials + 1)
            sessions.append({'date': date, 'session_type': stype, 'correct': correct, 'trials': trials})
        objectives.append({'label': label, 'target_percent': target, 'baseline_percent': baseline, 'sessions': sessions})
    return {'client': client, 'objectives': objectives}

def render(row, n):
    client = row['client']
    objectives = row['objectives']
    style = n % 2
    lines = []
    if n % 10 == 0:
        lines.append('RIVERSIDE PEDIATRIC THERAPY CENTER')
        lines.append('Speech-Language Pathology Assistant - Client Data Sheet')
        lines.append('')
        lines.append('Client: ' + client)
        lines.append('Established treatment objectives (sheet order):')
        for i, o in enumerate(objectives):
            lines.append(str(i + 1) + '. ' + o['label'] + ' - target ' + pct(o['target_percent'], style) + ', baseline ' + pct(o['baseline_percent'], 1 - style))
            lines.append('   Session log (oldest first):')
            for s in o['sessions']:
                lines.append('   ' + s['date'] + '  ' + type_phrase(s['session_type'], (n + i) % 3) + '  score ' + str(s['correct']) + '/' + str(s['trials']))
            lines.append('')
        lines.append('Prepared by: J. Alvarez, SLPA')
    elif n % 10 == 1:
        lines.append('PROGRESS NOTE - ' + client)
        lines.append('Treatment objectives established at the start of the plan:')
        for o in objectives:
            lines.append('- ' + o['label'] + ': mastery ' + pct(o['target_percent'], style) + '; baseline ' + pct(o['baseline_percent'], 1 - style) + '.')
        lines.append('Session documentation:')
        for o in objectives:
            lines.append('Objective: ' + o['label'])
            for s in o['sessions']:
                lines.append('  ' + s['date'] + ': ' + type_phrase(s['session_type'], (n + 1) % 3) + '; ' + str(s['correct']) + ' of ' + str(s['trials']) + ' trials correct.')
    elif n % 10 == 2:
        lines.append('EXPORT: therapy_progress.psv')
        lines.append('client|objective|target_percent|baseline_percent|date|session_type|correct|trials')
        for o in objectives:
            for s in o['sessions']:
                lines.append(client + '|' + o['label'] + '|' + pct(o['target_percent'], 0) + '|' + pct(o['baseline_percent'], 0) + '|' + s['date'] + '|' + type_phrase(s['session_type'], 0) + '|' + str(s['correct']) + '|' + str(s['trials']))
    elif n % 10 == 3:
        lines.append('SLPA DAILY DOCUMENTATION FORM')
        lines.append('Client name: ' + client)
        lines.append('Plan objectives:')
        for o in objectives:
            lines.append('[ ] ' + o['label'] + ' | Criterion: ' + pct(o['target_percent'], style) + ' | Baseline: ' + pct(o['baseline_percent'], 1 - style))
        lines.append('Session entries:')
        for o in objectives:
            lines.append('Objective: ' + o['label'])
            for s in o['sessions']:
                lines.append('Date ' + s['date'] + ' | ' + type_phrase(s['session_type'], (n + 2) % 3) + ' | ' + str(s['correct']) + '/' + str(s['trials']))
    elif n % 10 == 4:
        lines.append('WORK ORDER PACKET - WEEK OF 04/07')
        lines.append('Client: ' + client)
        lines.append('Attached treatment plan excerpts and assistant notes.')
        for o in objectives:
            lines.append('Plan item: ' + o['label'] + '. Target ' + pct(o['target_percent'], style) + '; baseline ' + pct(o['baseline_percent'], 1 - style) + '.')
            lines.append('Notes:')
            for s in o['sessions']:
                lines.append('  ' + s['date'] + ' - ' + type_phrase(s['session_type'], (n + 3) % 3) + '; ' + str(s['correct']) + ' correct out of ' + str(s['trials']) + '.')
    elif n % 10 == 5:
        lines.append('CLIENT PROGRESS CHART')
        lines.append('Name: ' + client)
        for o in objectives:
            lines.append('Objective: ' + o['label'])
            lines.append('Target: ' + pct(o['target_percent'], style) + '   Baseline: ' + pct(o['baseline_percent'], 1 - style))
            for s in o['sessions']:
                lines.append(s['date'] + '  ' + type_phrase(s['session_type'], (n + 4) % 3) + '  ' + str(s['correct']) + '/' + str(s['trials']))
    elif n % 10 == 6:
        lines.append('From: slpa.doc@clinic.example')
        lines.append('To: supervising.slp@clinic.example')
        lines.append('Subject: documentation for ' + client)
        lines.append('Client on the data sheet is ' + client + '.')
        lines.append('Established objectives and session counts:')
        for o in objectives:
            lines.append('* ' + o['label'] + ' - target ' + pct(o['target_percent'], style) + ', baseline ' + pct(o['baseline_percent'], 1 - style) + '.')
            for s in o['sessions']:
                lines.append('  ' + s['date'] + ': ' + type_phrase(s['session_type'], (n + 5) % 3) + ', ' + str(s['correct']) + '/' + str(s['trials']) + '.')
    elif n % 10 == 7:
        lines.append('THERAPY REGISTER - ' + client)
        lines.append('Columns: objective | criterion | baseline | date | type | score')
        for o in objectives:
            for s in o['sessions']:
                lines.append(o['label'] + ' | ' + pct(o['target_percent'], style) + ' | ' + pct(o['baseline_percent'], 1 - style) + ' | ' + s['date'] + ' | ' + type_phrase(s['session_type'], (n + 6) % 3) + ' | ' + str(s['correct']) + '/' + str(s['trials']))
    elif n % 10 == 8:
        lines.append(client + ' - treatment objective review')
        lines.append('Established objectives:')
        for o in objectives:
            lines.append(o['label'] + ' (target ' + pct(o['target_percent'], style) + ', baseline ' + pct(o['baseline_percent'], 1 - style) + ')')
        lines.append('Scored sessions, oldest first:')
        for o in objectives:
            lines.append(o['label'])
            for s in o['sessions']:
                lines.append('  ' + s['date'] + ' ' + type_phrase(s['session_type'], (n + 7) % 3) + ': ' + str(s['correct']) + '/' + str(s['trials']))
    else:
        lines.append('CLINICAL DOCUMENTATION PACKET')
        lines.append('Client identifier: ' + client)
        lines.append('Objective sheet (order preserved):')
        for i, o in enumerate(objectives):
            lines.append(str(i + 1) + ') ' + o['label'] + ' - ' + pct(o['target_percent'], style) + ' mastery, ' + pct(o['baseline_percent'], 1 - style) + ' baseline')
        lines.append('Assistant session log:')
        for o in objectives:
            lines.append('Log for ' + o['label'] + ':')
            for s in o['sessions']:
                lines.append('  ' + s['date'] + ' | ' + type_phrase(s['session_type'], (n + 8) % 3) + ' | ' + str(s['correct']) + ' of ' + str(s['trials']))
    return '\n'.join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = make_row(args.seed, n)
        inp = render(row, n)
        obj = {'id': 'v-872-' + format(n, '02d'), 'sample_no': 872, 'input': inp, 'facts': row}
        print(json.dumps(obj, separators=(',', ':')))

if __name__ == '__main__':
    main()
