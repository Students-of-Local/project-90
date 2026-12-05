import argparse
import hashlib
import json

FAMS = [
    dict(key='ivs', kind='wall_thickness', labels=['IVSd', 'Septum', 'Interventricular Septum', 'IVS Thickness'],
         ranges=[(6, 10), (7, 11), (6, 11)], desc='septal wall thickness',
         cues=['Wall thickness', 'wall thickness', 'septal']),
    dict(key='pw', kind='wall_thickness', labels=['LVPWd', 'Posterior Wall', 'LV Posterior Wall'],
         ranges=[(6, 10), (7, 11), (6, 11)], desc='posterior wall thickness',
         cues=['Wall thickness', 'wall thickness', 'posterior wall']),
    dict(key='lvidd', kind='chamber_size', labels=['LVIDd', 'LV Diastolic Diameter', 'LVEDD'],
         ranges=[(39, 59), (42, 58), (37, 56)], desc='left ventricle chamber size in diastole',
         cues=['Chamber dimensions', 'Chamber size', 'chamber', 'ventricle']),
    dict(key='lvids', kind='chamber_size', labels=['LVIDs', 'LV Systolic Diameter', 'LVESD'],
         ranges=[(22, 40), (25, 40), (20, 36)], desc='left ventricle chamber size in systole',
         cues=['Chamber dimensions', 'Chamber size', 'chamber', 'ventricle']),
    dict(key='la', kind='chamber_size', labels=['Left Atrium Diameter', 'LA Diameter', 'Left Atrium'],
         ranges=[(27, 38), (19, 40), (30, 40)], desc='left atrium chamber size',
         cues=['Chamber dimensions', 'Chamber size', 'chamber', 'atrium']),
    dict(key='ao', kind='chamber_size', labels=['Aortic Root', 'Aortic Root Diameter', 'Ao Root'],
         ranges=[(20, 37), (21, 34), (22, 36)], desc='aortic root chamber size',
         cues=['Chamber dimensions', 'Chamber size', 'chamber']),
    dict(key='rv', kind='chamber_size', labels=['RVIDd', 'RV Basal Diameter', 'Right Ventricle Diameter'],
         ranges=[(25, 41), (20, 42), (24, 40)], desc='right ventricle chamber size',
         cues=['Chamber dimensions', 'Chamber size', 'chamber', 'ventricle']),
]
WALL = [f for f in FAMS if f['kind'] == 'wall_thickness']
CHAM = [f for f in FAMS if f['kind'] == 'chamber_size']

MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
LABS = ['Northfield Echo Lab', 'Riverbend Heart Clinic', 'Cedar Valley Cardiology', 'Harborview Imaging Unit',
        'Maple Ridge Echo Service', 'Lakeside Cardiac Diagnostics']
INDIC = ['dyspnea on exertion', 'murmur follow-up', 'hypertension follow-up', 'palpitations',
         'pre-operative evaluation', 'fatigue and edema', 'routine surveillance']


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def u(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).hexdigest()
        self.k += 1
        return int(d[:12], 16) % m

    def ch(self, seq):
        return seq[self.u(len(seq))]

    def shuffle(self, lst):
        keyed = [(self.u(1000000), i, x) for i, x in enumerate(lst)]
        keyed.sort(key=lambda t: (t[0], t[1]))
        return [t[2] for t in keyed]


def fmt(v10, unit, dec):
    if unit == 'mm':
        w, f = divmod(v10, 10)
        return str(w) if f == 0 else f"{w}.{f}"
    w, f = divmod(v10, 100)
    if dec == 1:
        return f"{w}.{f // 10}"
    return f"{w}.{f:02d}"


def num(s):
    return float(s) if '.' in s else int(s)


def pick_val(r, status, lo10, hi10, step):
    if status == 'at_low':
        return lo10
    if status == 'at_high':
        return hi10
    if status == 'within':
        cnt = max(1, (hi10 - lo10) // step - 1)
        return lo10 + (1 + r.u(cnt)) * step
    if status == 'below':
        maxd = max(1, (lo10 - 20) // step)
        d = 1 + r.u(min(6 if step == 10 else 10, maxd))
        return lo10 - d * step
    d = 1 + r.u(6 if step == 10 else 10)
    return hi10 + d * step


def build(seed, n):
    r = R(seed, n)
    layout = (n + seed) % 3
    all_within = (n % 5 == 3)
    unit = r.ch(['mm', 'mm', 'cm'])
    if unit == 'cm':
        dec = 1 if r.u(2) else 2
        half = (dec == 2 and r.u(2) == 1)
    else:
        dec = 0
        half = (r.u(3) == 0)
    step = 5 if half else 10

    # choose families
    if n % 7 == 5:
        k = 3 + r.u(3)
        fams = r.shuffle(CHAM)[:k]
    elif n % 7 == 6:
        fams = r.shuffle(WALL)
    else:
        k = 3 + r.u(5)
        w = r.ch(WALL)
        c = r.ch(CHAM)
        rest = [f for f in FAMS if f is not w and f is not c]
        fams = [w, c] + r.shuffle(rest)[:k - 2]
        fams = r.shuffle(fams)
    if layout == 2:
        first = r.ch(['wall_thickness', 'chamber_size'])
        fams = sorted(fams, key=lambda f: 0 if f['kind'] == first else 1)

    ms = []
    for f in fams:
        lo, hi = r.ch(f['ranges'])
        label = r.ch(f['labels'])
        if all_within:
            st = r.ch(['within', 'within', 'at_low', 'at_high'])
        else:
            st = r.ch(['within', 'within', 'below', 'above', 'at_low', 'at_high', 'within'])
        ms.append(dict(fam=f, label=label, lo10=lo * 10, hi10=hi * 10, st=st))
    if not all_within and not any(m['st'] in ('below', 'above') for m in ms):
        ms[r.u(len(ms))]['st'] = r.ch(['below', 'above'])
    for m in ms:
        m['v10'] = pick_val(r, m['st'], m['lo10'], m['hi10'], step)
        m['p10'] = max(20, m['v10'] + (r.u(7) - 3) * step)
        m['cue'] = r.ch(m['fam']['cues'])
        m['v'] = fmt(m['v10'], unit, dec)
        m['lo'] = fmt(m['lo10'], unit, dec)
        m['hi'] = fmt(m['hi10'], unit, dec)
        m['p'] = fmt(m['p10'], unit, dec)

    lab = r.ch(LABS)
    date = f"{1 + r.u(28):02d} {r.ch(MONTHS)} 2025"
    date2 = f"{1 + r.u(28):02d} {r.ch(MONTHS)} 2024"
    indic = r.ch(INDIC)
    hr = 52 + r.u(60)
    bp = f"{110 + r.u(50)}/{65 + r.u(25)}"
    acc = 5000 + seed * 100 + n
    other = r.u(10) < 4
    lvef = 40 + r.u(25)
    with_prior = r.u(10) < 4
    other_line = (f"LVEF {lvef}% by visual estimate and heart rate {hr} bpm are listed without a reference range."
                  if other else '')

    if layout == 0:
        text = table_layout(r, ms, unit, lab, date, indic, hr, bp, acc, other_line, with_prior)
    elif layout == 1:
        text = prose_layout(r, ms, unit, lab, date, indic, acc, other_line, with_prior)
    else:
        text = packet_layout(r, ms, unit, lab, date, date2, indic, acc, other_line, with_prior)

    facts = {'measurements': [
        {'label': m['label'], 'kind': m['fam']['kind'], 'value': num(m['v']),
         'ref_low': num(m['lo']), 'ref_high': num(m['hi'])} for m in ms]}
    return text, facts


def table_layout(r, ms, unit, lab, date, indic, hr, bp, acc, other_line, with_prior):
    combined = r.u(10) < 4
    cu = r.u(2) == 1
    H = {
        'label': r.ch(['Parameter', 'Measurement', 'Item', 'Echo parameter']),
        'group': r.ch(['Group', 'Category', 'Type']),
        'value': r.ch(['Measured', 'Result', 'Value', 'Current']),
        'prior': r.ch(['Prior', 'Previous study']),
    }
    pair = r.ch([('Ref low', 'Ref high'), ('Normal min', 'Normal max'), ('Lower limit', 'Upper limit'),
                 ('Min', 'Max (ceiling)')])
    H['low'], H['high'] = pair
    H['range'] = r.ch(['Reference range', 'Normal range', 'Standard'])
    cols = ['label', 'group', 'value'] + (['range'] if combined else ['low', 'high'])
    if with_prior:
        cols.append('prior')
    if r.u(10) < 7:
        cols = [cols[0]] + r.shuffle(cols[1:])
    else:
        cols = r.shuffle(cols)
    sty = r.u(3)
    sep = ' | ' if sty != 2 else '\t'

    def head(c):
        h = H[c]
        if c in ('value', 'low', 'high', 'range', 'prior') and not cu:
            h += f" ({unit})"
        return h

    def line(cells):
        s = sep.join(cells)
        return f"| {s} |" if sty == 0 else s

    u = f" {unit}" if cu else ''
    lines = [f"{lab} - transthoracic echocardiogram, study date {date}",
             f"Indication: {indic}. HR {hr} bpm, BP {bp} mmHg. Accession {acc}.",
             'Measurements and lab reference standards:' if r.u(2) else 'Echo measurement register:']
    lines.append(line([head(c) for c in cols]))
    for m in ms:
        cell = {'label': m['label'], 'group': m['cue'], 'value': m['v'] + u,
                'low': m['lo'] + u, 'high': m['hi'] + u,
                'range': f"{m['lo']} to {m['hi']}{u}", 'prior': m['p'] + u}
        lines.append(line([cell[c] for c in cols]))
    lines.append('Image quality adequate; sinus rhythm.')
    if other_line:
        lines.append(other_line)
    return '\n'.join(lines)


def prose_layout(r, ms, unit, lab, date, indic, acc, other_line, with_prior):
    startlabel = r.u(10) < 4
    parts = []
    if not startlabel:
        parts.append(f"Transthoracic echocardiogram for {indic}, {date}, {lab}.")
    for i, m in enumerate(ms):
        L, d, v, lo, hi = m['label'], m['fam']['desc'], m['v'], m['lo'], m['hi']
        t = r.ch([2, 4]) if (i == 0 and startlabel) else r.ch([1, 2, 3, 4, 5])
        if t == 1:
            s = f"The {d} ({L}) was {v} {unit}, against a reference standard of {lo} to {hi} {unit}."
        elif t == 2:
            s = f"{L} ({d}) came in at {v} {unit}; the lab's reference range runs from {lo} to {hi} {unit}."
        elif t == 3:
            s = f"For {d}, {L} measured {v} {unit} (normal {lo} to {hi} {unit})."
        elif t == 4:
            s = f"{L} measured {v} {unit} ({d}); reference limits are {lo} (lower) and {hi} (upper) {unit}."
        else:
            s = (f"Measured {d} was {v} {unit} ({L}), with a cap of {hi} {unit} and a floor of {lo} {unit} "
                 f"in the reference standard.")
        if with_prior:
            s += f" Prior study: {m['p']} {unit}."
        parts.append(s)
    if other_line:
        parts.append(other_line)
    parts.append(f"Accession {acc}.")
    return ' '.join(parts)


def packet_layout(r, ms, unit, lab, date, date2, indic, acc, other_line, with_prior):
    sty = r.u(3)
    lines = [f"--- Document 1: Echo measurement report ({lab}) ---",
             f"Study date {date}. Indication: {indic}. Accession {acc}."]
    cur = None
    for m in ms:
        k = m['fam']['kind']
        if k != cur:
            cur = k
            if k == 'wall_thickness':
                lines.append(r.ch(['Wall thickness', 'Wall thickness']))
            else:
                lines.append(r.ch(['Chamber dimensions', 'Chamber size']))
        if sty == 0:
            lines.append(f"  {m['label']}: {m['v']} {unit}")
        elif sty == 1:
            lines.append(f"  {m['label']} = {m['v']} {unit}")
        else:
            lines.append(f"  {m['label']}  {m['v']} {unit}")
    lines.append('')
    lines.append(f"--- Document 2: Reference standards ({lab} adult normal limits) ---")
    order = ms[1:] + ms[:1] if r.u(2) else list(reversed(ms))
    rs = r.u(3)
    for m in order:
        if rs == 0:
            lines.append(f"{m['label']}: {m['lo']} to {m['hi']} {unit}")
        elif rs == 1:
            lines.append(f"{m['label']}: lower limit {m['lo']}, upper limit {m['hi']} ({unit})")
        else:
            lines.append(f"{m['label']}: min {m['lo']} / max {m['hi']} {unit}")
    lines.append('')
    lines.append('--- Document 3: Sonographer note ---')
    note = 'Image quality adequate; sinus rhythm.'
    lines.append(note)
    if with_prior:
        pr = '; '.join(f"{m['label']} {m['p']} {unit}" for m in ms)
        lines.append(f"Prior study ({date2}): {pr}.")
    if other_line:
        lines.append(other_line)
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {'id': f"d-s{a.seed}-t831-{n:02d}", 'sample_no': 831, 'input': text, 'facts': facts}
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
