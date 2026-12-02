import argparse
import hashlib
import json
import sys

def digest(seed, n, tag):
    return hashlib.sha256(f'{seed}-{n}-{tag}'.encode()).digest()

def pick(seed, n, tag, seq):
    b = digest(seed, n, tag)
    return seq[int.from_bytes(b[:4], 'big') % len(seq)]

def number(seed, n, tag, lo, hi):
    b = digest(seed, n, tag)
    return lo + int.from_bytes(b[:8], 'big') % (hi - lo + 1)

def fmt(x):
    return f'{x:,}'

def make_title(seed, n, used):
    adjs = ['Urban', 'Rural', 'Coastal', 'Northern', 'Southern', 'Eastern', 'Western', 'Central', 'Metro', 'Valley', 'River', 'Lake', 'Forest', 'Desert', 'Island', 'Mountain', 'Plains', 'Bay', 'Harbor', 'Summit']
    nouns = ['Wellbeing', 'Mobility', 'Housing', 'Employment', 'Education', 'Nutrition', 'Safety', 'Connectivity', 'Participation', 'Resilience', 'Outcomes', 'Access', 'Behavior', 'Attitudes', 'Services', 'Networks', 'Transitions', 'Capacity', 'Inclusion', 'Stability']
    suffixes = ['Study', 'Survey', 'Panel', 'Assessment', 'Cohort', 'Review', 'Snapshot', 'Tracking', 'Analysis', 'Report']
    extra = ['Field', 'Wave', 'Site', 'Unit', 'Region', 'District', 'Cluster', 'Sample', 'Frame', 'Protocol']
    for _ in range(100):
        t = pick(seed, n, 'title', adjs) + ' ' + pick(seed, n, 'noun', nouns) + ' ' + pick(seed, n, 'suffix', suffixes)
        if t not in used:
            used.add(t)
            return t
    t = pick(seed, n, 'title', adjs) + ' ' + pick(seed, n, 'noun', nouns) + ' ' + pick(seed, n, 'suffix', suffixes) + ' ' + extra[n % len(extra)]
    used.add(t)
    return t

def build_input(layout, title, resp, decl, unreach, c1, c2, c3):
    a = fmt(c1)
    b = fmt(c2)
    c = fmt(c3)
    if layout == 0:
        return f'''FIELDWORK DISPOSITION LOG
Study: {title}
Wave closeout

Disposition | Cases
{resp} | {a}
{decl} | {b}
{unreach} | {c}

Prepared by the field data unit.'''
    if layout == 1:
        return f'''MEMORANDUM
To: Data Core
From: Field Coordinator
Re: {title}

During the final field period, the team recorded {a} {resp} cases. Another {b} were logged as {decl}. The remaining {c} were logged as {unreach} after six attempts.

Attachment: disposition summary.'''
    if layout == 2:
        return f'''PARTICIPANT CONTACT REGISTER
Project: {title}

Record | Result | N
A-01 | {resp} | {a}
A-02 | {decl} | {b}
A-03 | {unreach} | {c}

Register closed by the survey coordinator.'''
    if layout == 3:
        return f'''CODEBOOK
Study: {title}

Variable DISP: 1={resp}, 2={decl}, 3={unreach}

DATA FILE (counts by DISP)
1 {a}
2 {b}
3 {c}
'''
    if layout == 4:
        return f'''ENROLLMENT AND FOLLOW-UP TALLY
{title}

Category | Cases | Note
{resp} | {a} | final wave
{decl} | {b} | after contact
{unreach} | {c} | six attempts

Tally verified by research assistant.'''
    if layout == 5:
        return f'''EMAIL
From: research.ops@example.org
Subject: {title} closeout

We finished with {a} {resp} cases, {b} logged as {decl}, and {c} logged as {unreach}. The disposition file is attached.

--
Research Operations'''
    if layout == 6:
        return f'''SPREADSHEET EXCERPT
Sheet: Dispositions
Study: {title}

A | B
{resp} | {a}
{decl} | {b}
{unreach} | {c}

Row 4 is the total row.'''
    if layout == 7:
        return f'''FIELD REPORT
{title}

The field report records {a} {resp} cases, {b} {decl} cases, and {c} {unreach} cases.'''
    if layout == 8:
        return f'''RESEARCH PACKET
Study title: {title}

Outcome category | Count
{resp} | {a}
{decl} | {b}
{unreach} | {c}

Packet assembled for the principal investigator.'''
    return f'''DATA COLLECTION SUMMARY
Project: {title}

We have {a} {resp}, {b} {decl}, and {c} {unreach}. These figures come from the final disposition export.

Prepared by the data team.'''

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    nrows = args.per_task
    used_titles = set()
    seen_inputs = set()
    out = []
    for n in range(nrows):
        title = make_title(args.seed, n, used_titles)
        resp = pick(args.seed, n, 'resp', ['responded', 'completed'])
        decl = pick(args.seed, n, 'decl', ['declined', 'refused'])
        unreach = pick(args.seed, n, 'unreach', ['unreachable', 'no contact'])
        c1 = number(args.seed, n, 'c1', 40, 2000)
        c2 = number(args.seed, n, 'c2', 0, 150)
        c3 = number(args.seed, n, 'c3', 0, 500)
        layout = n % 10
        text = build_input(layout, title, resp, decl, unreach, c1, c2, c3)
        key = ' '.join(text.lower().split())
        if key in seen_inputs:
            text = text + chr(10) + chr(10) + 'Ref ' + str(n + 1)
            key = ' '.join(text.lower().split())
        seen_inputs.add(key)
        obj = {
            'id': f'v-528-{n:02d}-{digest(args.seed, n, 'id')[:6].hex()}',
            'sample_no': 528,
            'input': text,
            'facts': {
                'study': {'title': title},
                'outcomes': [
                    {'category': 'responded', 'count': c1},
                    {'category': 'declined', 'count': c2},
                    {'category': 'unreachable', 'count': c3}
                ]
            }
        }
        out.append(json.dumps(obj, separators=(',', ':')))
    nl = chr(10)
    sys.stdout.write(nl.join(out) + nl)

if __name__ == '__main__':
    main()
