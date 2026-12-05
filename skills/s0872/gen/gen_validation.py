import argparse
import hashlib
import json
import datetime

SAMPLE_NO = 872
LABELS = ['Produce /s/ in word-initial position', 'Follow two-step directions', 'Use three-word phrases', 'Name 10 common objects', 'Maintain fluent speech in conversation', 'Answer wh-questions about a short story', 'Retell a story with sequence words', 'Use past tense verbs in sentences', 'Request items using a complete sentence', 'Produce /r/ in word-final position', 'Identify main idea after listening', 'Take turns in a structured game']
STATUS_DATA = ['attended', 'data collected', 'seen']
STATUS_NO = ['cancelled', 'no show', 'client absent', 'not targeted']
TARGETS = [70, 75, 80, 85, 90]
BASELINES = [20, 25, 30, 35, 40, 45, 50, 55, 60]
TOTALS = [10, 12, 15, 20, 25]

def make_hash(seed, n, *parts):
    s = str(seed) + '-' + str(n) + '-' + '-'.join(str(p) for p in parts)
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)

def cue_for(status, oi, si, h):
    if status == 'data_taken':
        return STATUS_DATA[h('yes', oi, si) % len(STATUS_DATA)]
    return STATUS_NO[h('no', oi, si) % len(STATUS_NO)]

def build_facts(seed, n):
    h = lambda *p: make_hash(seed, n, *p)
    cnum = h('client') % 9000 + 1000
    client = 'Client VX-' + str(cnum) + '-' + ('%02d' % n)
    obj_count = 1 + h('objcount') % 3
    objectives = []
    base_label = h('labelbase') % len(LABELS)
    start = datetime.date(2025, 1, 5) + datetime.timedelta(days=(h('start') % 60))
    for oi in range(obj_count):
        label = LABELS[(base_label + oi * 3) % len(LABELS)]
        target = TARGETS[h('target', oi) % len(TARGETS)]
        req = 1 + h('req', oi) % 3
        baseline = BASELINES[h('base', oi) % len(BASELINES)]
        if baseline >= target:
            baseline = target - 20
            if baseline < 10:
                baseline = 10
        sess_count = 2 + h('scount', oi) % 5
        sessions = []
        d = start + datetime.timedelta(days=oi * 2)
        for si in range(sess_count):
            if h('status', oi, si) % 6 == 0:
                status = 'no_data'
                correct = 0
                total = 0
            else:
                status = 'data_taken'
                total = TOTALS[h('tot', oi, si) % len(TOTALS)]
                delta = (h('delta', oi, si) % 7) - 3
                correct = int(round(total * target / 100.0)) + delta
                if correct < 0:
                    correct = 0
                if correct > total:
                    correct = total
            sessions.append({
                'session_date': d.isoformat(),
                'session_status': status,
                'trials_correct': correct,
                'trials_total': total
            })
            d = d + datetime.timedelta(days=2 + h('gap', oi, si) % 3)
        objectives.append({
            'label': label,
            'target_percent': target,
            'required_sessions': req,
            'baseline_percent': baseline,
            'sessions': sessions
        })
    if n % 4 == 0:
        s = objectives[0]['sessions'][0]
        s['session_status'] = 'no_data'
        s['trials_correct'] = 0
        s['trials_total'] = 0
    if n % 4 == 1:
        s = objectives[0]['sessions'][0]
        s['session_status'] = 'data_taken'
        s['trials_correct'] = 15
        s['trials_total'] = 20
    return {'client_id': client, 'objectives': objectives}

def render(facts, layout, seed, n):
    h = lambda *p: make_hash(seed, n, *p)
    c = facts['client_id']
    lines = []
    if layout == 0:
        lines.append('SPEECH-LANGUAGE PATHOLOGY ASSISTANT - SESSION DATA SHEET')
        lines.append('Client: ' + c)
        lines.append('')
        for i, o in enumerate(facts['objectives'], 1):
            lines.append('Objective ' + str(i) + ': ' + o['label'])
            if h('order0', i) % 2 == 0:
                lines.append('Criterion: ' + str(o['target_percent']) + '% accuracy across ' + str(o['required_sessions']) + ' consecutive sessions; baseline ' + str(o['baseline_percent']) + '%.')
            else:
                lines.append('Baseline ' + str(o['baseline_percent']) + '%; target ' + str(o['target_percent']) + '% for ' + str(o['required_sessions']) + ' consecutive sessions.')
            lines.append('Sessions:')
            for si, s in enumerate(o['sessions']):
                cue = cue_for(s['session_status'], i - 1, si, h)
                lines.append('- ' + s['session_date'] + ': ' + cue + '; ' + str(s['trials_correct']) + '/' + str(s['trials_total']) + ' trials.')
    elif layout == 1:
        lines.append('TREATMENT OBJECTIVE PROGRESS REGISTER')
        lines.append('Client ' + c)
        for i, o in enumerate(facts['objectives'], 1):
            lines.append(str(i) + '. ' + o['label'] + ' | target ' + str(o['target_percent']) + '% | required ' + str(o['required_sessions']) + ' sessions | baseline ' + str(o['baseline_percent']) + '%')
            for si, s in enumerate(o['sessions']):
                cue = cue_for(s['session_status'], i - 1, si, h)
                lines.append(s['session_date'] + ' | ' + cue + ' | correct ' + str(s['trials_correct']) + ' | total ' + str(s['trials_total']))
    elif layout == 2:
        lines.append('CLINIC SESSION LOG - WEEKLY EXPORT')
        lines.append('Client ID ' + c)
        for i, o in enumerate(facts['objectives'], 1):
            lines.append('Objective ' + str(i) + ' ' + o['label'])
            lines.append('Target ' + str(o['target_percent']) + '% for ' + str(o['required_sessions']) + ' consecutive sessions (baseline ' + str(o['baseline_percent']) + '%)')
            for si, s in enumerate(o['sessions']):
                cue = cue_for(s['session_status'], i - 1, si, h)
                lines.append(s['session_date'] + ' ' + cue + ' trials ' + str(s['trials_correct']) + '/' + str(s['trials_total']))
    elif layout == 3:
        lines.append('SLP ASSISTANT WORKSHEET')
        lines.append('Client ID: ' + c)
        for i, o in enumerate(facts['objectives'], 1):
            lines.append('Objective ' + str(i) + ': ' + o['label'])
            lines.append('Baseline: ' + str(o['baseline_percent']) + '%')
            lines.append('Required consecutive sessions: ' + str(o['required_sessions']))
            lines.append('Target: ' + str(o['target_percent']) + '%')
            lines.append('Session entries:')
            for si, s in enumerate(o['sessions']):
                cue = cue_for(s['session_status'], i - 1, si, h)
                lines.append(s['session_date'] + ' - ' + cue + ' - ' + str(s['trials_correct']) + ' correct of ' + str(s['trials_total']) + ' total')
    else:
        lines.append('DAILY TREATMENT NOTE ATTACHMENT')
        lines.append('Client ' + c + '.')
        for i, o in enumerate(facts['objectives'], 1):
            lines.append('Objective ' + str(i) + ': ' + o['label'] + ' - criterion ' + str(o['target_percent']) + '% over ' + str(o['required_sessions']) + ' consecutive sessions; baseline was ' + str(o['baseline_percent']) + '%.')
            for si, s in enumerate(o['sessions']):
                cue = cue_for(s['session_status'], i - 1, si, h)
                lines.append('Session ' + s['session_date'] + ': ' + cue + '; trials correct ' + str(s['trials_correct']) + ', trials total ' + str(s['trials_total']) + '.')
    return '\n'.join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    nrows = args.per_task
    for n in range(nrows):
        facts = build_facts(args.seed, n)
        layout = n % 5
        inp = render(facts, layout, args.seed, n)
        row = {'id': 'v-' + str(SAMPLE_NO) + '-' + ('%02d' % n), 'sample_no': SAMPLE_NO, 'input': inp, 'facts': facts}
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()
