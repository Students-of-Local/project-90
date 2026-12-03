import argparse
import hashlib
import json
import sys


def H(s):
    return int(hashlib.sha256(s.encode()).hexdigest()[:12], 16)


M = [
    dict(cat='operational', cue='uptime', unit='pct', lb=False, d=2,
         names=['Primary site uptime', 'Core platform uptime', 'Secondary data center uptime'],
         targets=[9900, 9950, 9990], good=[1, 2, 4, 5], bad=[2, 5, 10, 30]),
    dict(cat='operational', cue='throughput', unit='units/day', lb=False, d=0,
         names=['Order throughput per day', 'Claims throughput', 'Warehouse throughput'],
         targets=[1200, 2400, 3500, 8000], good=[20, 60, 150, 300], bad=[30, 100, 250, 600]),
    dict(cat='operational', cue='cycle time', unit='hours', lb=True, d=1,
         names=['Incident cycle time', 'Recovery ticket cycle time', 'Change approval cycle time'],
         targets=[480, 720, 360, 240], good=[20, 40, 60], bad=[30, 60, 120]),
    dict(cat='operational', cue='backlog', unit='items', lb=True, d=0,
         names=['Open ticket backlog', 'Vendor onboarding backlog', 'Backlog of open audit findings'],
         targets=[150, 300, 80, 1200], good=[10, 20, 45], bad=[15, 40, 90]),
    dict(cat='operational', cue='service level', unit='pct', lb=False, d=1,
         names=['Help desk service level', 'Call center service level', 'Supplier service level'],
         targets=[900, 950, 850], good=[5, 10, 20, 30], bad=[5, 10, 25, 60]),
    dict(cat='financial', cue='revenue', unit='$', lb=False, d=0,
         names=['Recovery services revenue', 'Contract renewal revenue', 'Retained customer revenue'],
         targets=[1200000, 850000, 465000, 2300000], good=[15000, 40000, 95000], bad=[20000, 60000, 140000]),
    dict(cat='financial', cue='cost', unit='$', lb=True, d=0,
         names=['Failover site cost', 'Quarterly testing cost', 'Alternate facility cost'],
         targets=[90000, 64000, 125000, 48500], good=[2000, 5500, 12000], bad=[3500, 9000, 14500]),
    dict(cat='financial', cue='margin', unit='pts', lb=False, d=1,
         names=['Program margin', 'Operating margin', 'Service line margin'],
         targets=[180, 240, 120], good=[5, 10, 20], bad=[10, 30, 100, 260]),
    dict(cat='financial', cue='spend', unit='$', lb=True, d=0,
         names=['Backup vendor spend', 'Travel and training spend', 'Cloud storage spend'],
         targets=[32000, 18500, 76000], good=[1000, 2500, 4000], bad=[1500, 3200, 6000]),
    dict(cat='financial', cue='budget', unit='$', lb=False, d=0,
         names=['Budget savings realized', 'Budget reallocated to resilience', 'Budget recovered from vendors'],
         targets=[50000, 120000, 36000], good=[4000, 9000, 15000], bad=[5000, 12000, 30000]),
    dict(cat='accomplishment', cue='completed', unit='exercises', lb=False, d=0,
         names=['Recovery drills completed', 'Tabletop exercises completed', 'Site walkthroughs completed'],
         targets=[4, 6, 12, 3, 8], good=[1, 2], bad=[1, 2]),
    dict(cat='accomplishment', cue='delivered', unit='items', lb=False, d=0,
         names=['Business impact analyses delivered', 'Plan updates delivered', 'Training modules delivered'],
         targets=[14, 22, 30, 45], good=[1, 3, 5], bad=[2, 4, 8]),
    dict(cat='accomplishment', cue='certified', unit='people', lb=False, d=0,
         names=['Plan owners certified', 'Incident leads certified', 'Staff certified in ICS'],
         targets=[20, 35, 60, 120], good=[2, 5, 10], bad=[3, 8, 15]),
    dict(cat='accomplishment', cue='launched', unit='sites', lb=False, d=0,
         names=['Regional sites launched on alert tool', 'Backup portals launched', 'Pilot sites launched'],
         targets=[3, 5, 9], good=[1, 2], bad=[1, 2]),
]

PHR = {
    (False, 'met'): ['met target', 'on target'],
    (False, 'exceeded'): ['exceeded', 'above target'],
    (False, 'missed'): ['missed', 'below target', 'short of target'],
    (True, 'met'): ['met target', 'on target'],
    (True, 'exceeded'): ['exceeded'],
    (True, 'missed'): ['missed', 'short of target'],
}

PERIODS = ['Q1 2026', 'Q2 2026', 'Q3 2026', 'Q4 2025', 'FY2025', 'FY2026 Q1', 'H1 2026',
           'March 2026', 'October 2025', 'Q3 FY2026', '2025 annual', 'Jan 2026']
ORGS = ['Harbor Point Logistics', 'Cedar Ridge Health Network', 'Northgate Credit Union',
        'Alder Freight', 'Linden Mutual', 'Brightwater Utilities', 'Kestrel Manufacturing',
        'Marlow County Transit']
COMMENTS = [
    'Open risk: alternate site lease renewal is pending legal review.',
    'Note: the tabletop schedule was reshuffled after the regional storm advisory.',
    'Owner follow-ups are tracked in the BC action log.',
    'Vendor attestations are due before the next steering committee.',
    'No changes to the recovery time objectives were approved this period.',
    'Audit has asked for supporting evidence on the items flagged by the program office.',
]
PREP = ['Business Continuity Planner', 'Program Office', 'BC Reporting Desk']
NOTES = [
    'Scoring rule: for cost, spend, backlog and cycle time lines the stated cap is a ceiling. Finishing under it is exceeded, exactly at it is met target, and over it is missed.',
    'Reading guide: on cost, spend, backlog and cycle time items lower is better, so the cap is a limit: under the limit counts as exceeded, at the limit as met target, over the limit as missed.',
]
MODES = ['mixed', 'mixed', 'all_met', 'mixed', 'all_exceeded', 'met_exceeded', 'all_missed', 'mixed',
         'met_exceeded', 'mixed']


def numtxt(s, d, commas):
    sign = '-' if s < 0 else ''
    a = abs(s)
    ip = a // (10 ** d)
    fp = a % (10 ** d)
    ips = f'{ip:,}' if commas else str(ip)
    if d and fp:
        frac = str(fp).zfill(d).rstrip('0')
        return sign + ips + '.' + frac
    return sign + ips


def tonum(s, d):
    if s % (10 ** d) == 0:
        return s // (10 ** d)
    return round(s / (10 ** d), d)


def build(seed, n):
    K = lambda l: f'{seed}-{n}-{l}'
    pick = lambda l, seq: seq[H(K(l)) % len(seq)]
    mode = MODES[(n + seed * 4) % 10]
    if mode in ('all_met', 'all_exceeded', 'all_missed') and H(K('cnt')) % 5 == 0:
        count = 1
    else:
        count = 2 + H(K('cnt')) % 4
    order = sorted(range(len(M)), key=lambda i: H(K(f'm{i}')))[:count]
    if mode == 'all_met':
        sts = ['met'] * count
    elif mode == 'all_exceeded':
        sts = ['exceeded'] * count
    elif mode == 'all_missed':
        sts = ['missed'] * count
    elif mode == 'met_exceeded':
        sts = [pick(f's{i}', ['met', 'exceeded']) for i in range(count)]
        sts[0] = 'met'
        sts[1] = 'exceeded'
    else:
        sts = [pick(f's{i}', ['met', 'exceeded', 'missed']) for i in range(count)]
        sts[0] = 'missed'
        sts[1] = pick('s1x', ['met', 'exceeded'])
    commas = H(K('c')) % 2 == 0
    abbr = H(K('ab')) % 3 == 0
    period = pick('per', PERIODS)
    org = pick('org', ORGS)
    objs = []
    for i, mi in enumerate(order):
        m = M[mi]
        name = pick(f'nm{i}', m['names'])
        T = pick(f't{i}', m['targets'])
        st = sts[i]
        if st == 'met':
            A = T
        elif st == 'exceeded':
            g = pick(f'g{i}', m['good'])
            A = T - g if m['lb'] else T + g
        else:
            b = pick(f'b{i}', m['bad'])
            A = T + b if m['lb'] else T - b
        phrase = pick(f'ph{i}', PHR[(m['lb'], st)])
        if abbr:
            tl = 'cap' if m['lb'] else 'tgt'
        else:
            tl = pick(f'tl{i}', ['cap', 'ceiling', 'limit', 'maximum'] if m['lb'] else ['target', 'goal', 'plan'])
        objs.append(dict(m=m, name=name, T=T, A=A, st=st, phrase=phrase, tl=tl))
    anylb = any(o['m']['lb'] for o in objs)
    note = pick('note', NOTES) if anylb else ''
    comment = pick('cm', COMMENTS)
    if H(K('cm2')) % 2 == 0:
        comment += ' ' + pick('cm3', COMMENTS)
    prep = pick('prep', PREP)
    actl = 'act' if abbr else pick('actl', ['actual', 'result'])

    def vt(o, s, table=False):
        m = o['m']
        num = numtxt(s, m['d'], commas)
        if table:
            return num
        if m['unit'] == '$':
            return '$' + num
        return f"{num} {m['unit']}"

    tp = (n + seed * 3) % 5
    lines = []
    if tp == 0:
        v = H(K('hv')) % 3
        if v == 0:
            lines.append(f'{period} Business Continuity Results Review - {org}')
        elif v == 1:
            lines.append(f'{org} - Business Continuity Program Results Review')
            lines.append(f'Reporting period: {period}')
        else:
            lines.append('BC OFFICE SCORECARD EXPORT')
            lines.append(f'Organization: {org}')
            lines.append(f'Period covered: {period}')
        lines.append(f'Prepared by: {prep}')
        lines.append('')
        lines.append('Ref | Objective | Measure type | ' + ('Tgt/Cap' if abbr else 'Target / cap') + ' | ' +
                     ('Act' if abbr else 'Actual') + ' | Unit | Status')
        for i, o in enumerate(objs):
            u = 'USD' if o['m']['unit'] == '$' else o['m']['unit']
            lines.append(f"R{i+1} | {o['name']} | {o['m']['cue']} | {vt(o, o['T'], True)} | {vt(o, o['A'], True)} | {u} | {o['phrase']}")
        lines.append('')
        if note:
            lines.append(note)
        lines.append(comment)
    elif tp == 1:
        lines.append(f'Subject: {period} continuity program scorecard ({org})')
        lines.append('')
        lines.append('Hi all,')
        lines.append('')
        lines.append('Here is how each plan item landed for the period. Figures are pulled from the program tracker at close.')
        lines.append('')
        for o in objs:
            lines.append(f"- {o['name']} [{o['m']['cue']}]: {o['tl']} {vt(o, o['T'])}; {actl} {vt(o, o['A'])}; {o['phrase']}.")
        lines.append('')
        if note:
            lines.append(note)
        lines.append(comment)
        lines.append('')
        lines.append(f'Thanks,\n{prep}')
    elif tp == 2:
        for o in objs:
            lines.append(f"{o['name']} ({o['m']['cue']}) - {o['tl']} was {vt(o, o['T'])}, and the {actl} was {vt(o, o['A'])}; status {o['phrase']}.")
            lines.append('')
        lines.append(f'Figures above are the {period} close-out for {org}, per the {prep}.')
        if note:
            lines.append(note)
        lines.append(comment)
    elif tp == 3:
        if H(K('hv')) % 2 == 0:
            lines.append(f'{period} objective register export')
        else:
            lines.append(f'Objective register export for {period}')
        lines.append(f'# org: {org}; owner: {prep}')
        lines.append('objective;measure;unit;target;actual;result')
        for o in objs:
            u = 'USD' if o['m']['unit'] == '$' else o['m']['unit']
            lines.append(f"{o['name']};{o['m']['cue']};{u};{vt(o, o['T'], True)};{vt(o, o['A'], True)};{o['phrase']}")
        if note:
            lines.append('# ' + note)
        lines.append('# ' + comment)
    else:
        if H(K('hv')) % 2 == 0:
            lines.append(f'{period} close-out from the business continuity office at {org}.')
        else:
            lines.append(f'The business continuity office at {org} closed out the {period} plan items as follows.')
        lines.append('')
        for i, o in enumerate(objs):
            if H(K(f'sf{i}')) % 2 == 0:
                lines.append(f"{o['name']} ({o['m']['cue']}) had a {o['tl']} of {vt(o, o['T'])} and came in at {vt(o, o['A'])}; outcome: {o['phrase']}.")
            else:
                lines.append(f"For {o['name']}, the {o['m']['cue']} line was set at {vt(o, o['T'])} and the {actl} was {vt(o, o['A'])}. Status: {o['phrase']}.")
        lines.append('')
        if note:
            lines.append(note)
        lines.append(comment)
    text = '\n'.join(lines).strip()
    facts = {
        'period': period,
        'objectives': [
            {'name': o['name'], 'category': o['m']['cat'], 'target': tonum(o['T'], o['m']['d']),
             'actual': tonum(o['A'], o['m']['d']), 'status': o['st']}
            for o in objs
        ],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        k = 0
        while ' '.join(text.lower().split()) in seen:
            k += 1
            text += f'\nRef: {k}'
        seen.add(' '.join(text.lower().split()))
        row = {'id': f'd-s{a.seed}-t170-{n:02d}', 'sample_no': 170, 'input': text, 'facts': facts}
        sys.stdout.write(json.dumps(row) + '\n')


if __name__ == '__main__':
    main()
