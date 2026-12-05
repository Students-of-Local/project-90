import argparse, hashlib, json

STUDIES = [
    ('eeg', ['EEG', 'electroencephalogram'], [
        ('Posterior dominant rhythm (Hz)', 8.0, 12.0, 1), ('Beta activity (uV)', 5.0, 25.0, 1),
        ('Theta power (uV)', 10.0, 40.0, 1), ('Background amplitude (uV)', 20.0, 100.0, 1),
        ('Sleep spindle frequency (Hz)', 11.0, 15.0, 1), ('Delta activity (uV)', 8.0, 30.0, 1)]),
    ('nerve_conduction', ['nerve conduction', 'NCS/EMG', 'EMG'], [
        ('Median motor distal latency (ms)', 3.0, 4.5, 1), ('Median motor amplitude (mV)', 4.0, 15.0, 1),
        ('Ulnar F-wave latency (ms)', 24.0, 32.0, 1), ('Median motor conduction velocity (m/s)', 50.0, 70.0, 1),
        ('Peroneal motor distal latency (ms)', 2.5, 6.0, 1), ('Sural sensory amplitude (uV)', 6.0, 30.0, 1)]),
    ('evoked_potential', ['evoked potential', 'SSEP', 'BAEP', 'VEP'], [
        ('P100 latency (ms)', 90.0, 115.0, 1), ('N20 latency (ms)', 17.0, 22.0, 1),
        ('Wave V latency (ms)', 5.4, 6.2, 1), ('Interpeak I-V latency (ms)', 3.5, 4.5, 1),
        ('N20 amplitude (uV)', 1.0, 5.0, 1), ('P100 amplitude (uV)', 5.0, 20.0, 1)]),
    ('sleep_study', ['polysomnography', 'PSG', 'sleep study'], [
        ('Total sleep time (min)', 360, 480, 0), ('Sleep latency (min)', 5, 30, 0),
        ('Apnea-hypopnea index (events/h)', 0, 5, 0), ('REM latency (min)', 70, 120, 0),
        ('Arousal index (events/h)', 0, 15, 0), ('Periodic limb movement index (events/h)', 0, 15, 0)]),
]
DCUE = {'portal': ['Send report by: portal', 'EHR inbox'], 'fax': ['Send report by: fax', 'fax to office']}
CCUE = {'yes': ['Critical finding: yes', 'critical finding present'], 'no': ['Critical finding: no', 'no critical finding']}
LAST = ['Alvarez', 'Okafor Reyes', 'Lindqvist', 'Nakamura', 'Brandt', 'Haddad', 'Moreau', 'Castellano', 'Iyer', 'Whitfield', 'Osei', 'Petrov']
PFX = ['P-', 'PT-', 'NDX-']
PIDL = ['Patient ID', 'Pt ID', 'MRN', 'Patient']
MDL = ['Referring physician', 'Ref MD', 'Requested by', 'Ordering provider']


class R:
    def __init__(self, seed, n):
        self.s = hashlib.sha256(f'{seed}-{n}'.encode()).hexdigest()

    def r(self, m):
        self.s = hashlib.sha256(self.s.encode()).hexdigest()
        return int(self.s[:12], 16) % m

    def shuffle(self, a):
        a = list(a)
        for i in range(len(a) - 1, 0, -1):
            j = self.r(i + 1)
            a[i], a[j] = a[j], a[i]
        return a


def fmt(v, d):
    if d == 0:
        return str(v), v
    p = 10 ** d
    s = f'{v // p}.{v % p:0{d}d}'
    return s, float(s)


def make_findings(g, pool):
    k = 3 + g.r(4)
    items = g.shuffle(pool)[:k]
    allok = g.r(4) == 0
    out = []
    for name, low, high, d in items:
        p = 10 ** d
        lo, hi = round(low * p), round(high * p)
        x = g.r(20)
        if allok:
            x = 0 if x < 14 else 8
        if x < 10:
            kind = 'within'
        elif x < 13:
            kind = 'edge'
        elif x < 16:
            kind = 'below'
        else:
            kind = 'above'
        if kind == 'below' and lo < 1:
            kind = 'above'
        if kind == 'within':
            v = lo + g.r(hi - lo + 1)
        elif kind == 'edge':
            v = lo if g.r(2) else hi
        elif kind == 'below':
            v = lo - (1 + g.r(min(lo, max(1, (hi - lo) // 4))))
        else:
            v = hi + 1 + g.r(max(1, (hi - lo) // 4))
        vs, vf = fmt(v, d)
        ls, lf = fmt(lo, d)
        hs, hf = fmt(hi, d)
        out.append(((name, vs, ls, hs), {'parameter': name, 'value': vf, 'low': lf, 'high': hf}))
    return out


def build(seed, n):
    g = R(seed, n)
    stype, cues, pool = STUDIES[(n + seed) % 4]
    cue = cues[g.r(len(cues))]
    pid = PFX[g.r(3)] + str(10000 + g.r(89999))
    md = 'Dr. ' + LAST[g.r(len(LAST))]
    dp = 'portal' if g.r(2) else 'fax'
    cf = 'yes' if g.r(10) < 4 else 'no'
    dc = DCUE[dp][g.r(2)]
    cc = CCUE[cf][g.r(2)]
    fl = make_findings(g, pool)
    rows = [a for a, b in fl]
    facts = {'study_type': stype, 'patient_id': pid, 'physician': md, 'delivery_preference': dp,
             'critical_finding': cf, 'findings': [b for a, b in fl]}
    pl, ml = PIDL[g.r(4)], MDL[g.r(4)]
    acc = f'ACC-{1000 + g.r(8999)}'
    date = f'2024-{1 + g.r(12):02d}-{1 + g.r(28):02d}'
    layout = (n // 2 + seed) % 3
    if layout == 0:
        head = [f'{pl}: {pid}', f'{ml}: {md}', f'Procedure: {cue}',
                ['Note: ', 'Routing - ', ''][g.r(3)] + dc, ['Tech flag - ', 'QA: ', ''][g.r(3)] + cc,
                f'Accession: {acc}', f'Date: {date}']
        lines = ['NEURODIAGNOSTIC WORKSHEET'] + g.shuffle(head) + ['']
        sites = ['C3-C4', 'Fz', 'Right', 'Left', 'O1-O2', 'Cz']
        if g.r(2):
            lines.append('Parameter | Result | Ref low | Ref high | Site')
            for a in rows:
                lines.append(f'{a[0]} | {a[1]} | {a[2]} | {a[3]} | {sites[g.r(6)]}')
        else:
            lines.append('Site | Parameter | Ref low | Ref high | Result')
            for a in rows:
                lines.append(f'{sites[g.r(6)]} | {a[0]} | {a[2]} | {a[3]} | {a[1]}')
        text = '\n'.join(lines)
    elif layout == 1:
        s = [f'{cue} worksheet completed on {date} (accession {acc}).',
             f'{pl} {pid} was referred by {md}.',
             f'For routine results: {dc}.', f'Technologist note: {cc}.']
        if g.r(2):
            s = [s[1], s[0], s[2], s[3]]
        for a in rows:
            if g.r(2):
                s.append(f'{a[0]} measured {a[1]} against a reference of {a[2]} to {a[3]}.')
            else:
                s.append(f'Reference limits for {a[0]} are {a[2]} to {a[3]}; the recorded value was {a[1]}.')
        text = ' '.join(s)
    else:
        sep = g.r(2)
        res = []
        for a in rows:
            if sep:
                res.append(f'{a[0]}: {a[1]} (ref {a[2]} to {a[3]})')
            else:
                res.append(f'{a[0]} = {a[1]} [ref {a[2]}-{a[3]}]')
        text = ('=== Referral slip ===\n' + f'{ml}: {md}\n{pl}: {pid}\n{dc}\nDate: {date}\n\n'
                '=== Technologist worksheet ===\n' + f'Exam: {cue}\nAccession: {acc}\n{cc}\n\n'
                '=== Results log ===\n' + '\n'.join(res))
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        k = n
        while True:
            text, facts = build(a.seed, k)
            key = ' '.join(text.lower().split())
            if key not in seen:
                seen.add(key)
                break
            k += 1000
        print(json.dumps({'id': f'd-s{a.seed}-t800-{n:02d}', 'sample_no': 800, 'input': text, 'facts': facts}))


main()
