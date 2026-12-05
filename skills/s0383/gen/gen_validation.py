import argparse
import hashlib
import json
import sys

NL = chr(10)

def h(seed, n, label):
    return int.from_bytes(hashlib.sha256((seed + '-' + str(n) + '-' + label).encode()).digest()[:8], 'big')

def fmt_list(xs):
    return ', '.join(str(x) for x in xs)

def cue(study, seed, n):
    cues = {
        'existing': ['existing installation', 'in service', 'as-built'],
        'potential': ['proposed installation', 'planned', 'potential project']
    }
    arr = cues[study]
    return arr[h(seed, n, 'cue') % len(arr)]

def make_facts(seed, n):
    names = [
        'Northgate Pumping Station',
        'Quillon Mill Feeder Addition',
        'Harborview Substation',
        'Cedar Ridge Water Works',
        'Eastline Transit Depot',
        'Marrow Creek Lift Station',
        'Pine Hollow Pump House',
        'Southbank Rail Yard',
        'Alder Point Marina',
        'Westfield Cold Storage',
        'Granite Falls Treatment Plant',
        'Larkspur Data Annex'
    ]
    offset = h(seed, 0, 'names') % len(names)
    project = names[(n + offset) % len(names)]
    study = 'existing' if n % 2 == 0 else 'potential'
    growth = h(seed, n, 'growth') % 26
    ncirc = 1 + h(seed, n, 'ncirc') % 4
    circuits = []
    used = set()
    prefixes = ['F', 'B', 'C', 'D']
    for i in range(ncirc):
        prefix = prefixes[i]
        num = 1 + h(seed, n, 'num' + str(i)) % 40
        cid = prefix + '-' + str(num)
        while cid in used:
            num += 1
            cid = prefix + '-' + str(num)
        used.add(cid)
        rated = [100, 200, 400, 600, 800, 1200][h(seed, n, 'rated' + str(i)) % 6]
        rlen = 2 + h(seed, n, 'rlen' + str(i)) % 3
        readings = []
        for j in range(rlen):
            frac = 35 + h(seed, n, 'read' + str(i) + str(j)) % 60
            val = max(1, int(rated * frac / 100))
            readings.append(val)
        circuits.append({'circuit_id': cid, 'rated_amps': rated, 'readings_amps': readings})
    return {'project_name': project, 'study_type': study, 'growth_percent': growth, 'circuits': circuits}

def t0(f, seed, n):
    p = f['project_name']
    s = f['study_type']
    g = f['growth_percent']
    cs = f['circuits']
    c = cue(s, seed, n)
    rows = []
    for x in cs:
        cid = x['circuit_id']
        rated = x['rated_amps']
        reads = fmt_list(x['readings_amps'])
        rows.append(cid + ' | ' + str(rated) + ' | ' + reads)
    return NL.join([
        'MEMORANDUM',
        'To: Engineering Records',
        'From: Field Engineering',
        'Re: ' + p,
        'Classification: ' + c,
        'Projected load growth: ' + str(g) + '%',
        'Circuit schedule:',
        'Circuit | Rated (A) | Logged readings (A)',
        NL.join(rows)
    ])

def t1(f, seed, n):
    p = f['project_name']
    s = f['study_type']
    g = f['growth_percent']
    cs = f['circuits']
    c = cue(s, seed, n)
    lines = ['WORK ORDER ' + str(100 + n), 'Site: ' + p, 'Scope: ' + c, 'Load growth projection: ' + str(g) + ' percent', 'Meter readings by circuit:']
    for x in cs:
        lines.append('- ' + x['circuit_id'] + ': rating ' + str(x['rated_amps']) + ' A; readings ' + fmt_list(x['readings_amps']))
    return NL.join(lines)

def t2(f, seed, n):
    p = f['project_name']
    s = f['study_type']
    g = f['growth_percent']
    cs = f['circuits']
    c = cue(s, seed, n)
    lines = ['FIELD SURVEY FORM', 'Project/Site: ' + p, 'Growth forecast: ' + str(g) + '%', 'Status: ' + c, 'RATED / LOGGED']
    for x in cs:
        lines.append('Circuit ' + x['circuit_id'] + ' rated ' + str(x['rated_amps']) + ' A, logged ' + fmt_list(x['readings_amps']) + ' A')
    return NL.join(lines)

def t3(f, seed, n):
    p = f['project_name']
    s = f['study_type']
    g = f['growth_percent']
    cs = f['circuits']
    c = cue(s, seed, n)
    lines = ['CAPITAL PLANNING REGISTER', 'Project: ' + p, 'Study basis: ' + c, 'Projected growth: ' + str(g) + ' percent', 'ID | Rating | Readings']
    for x in cs:
        lines.append(x['circuit_id'] + ' | ' + str(x['rated_amps']) + ' | ' + fmt_list(x['readings_amps']))
    return NL.join(lines)

def t4(f, seed, n):
    p = f['project_name']
    s = f['study_type']
    g = f['growth_percent']
    cs = f['circuits']
    c = cue(s, seed, n)
    lines = ['From: engineering@field.example', 'Subject: ' + p + ' load review', 'The ' + c + ' at ' + p + ' is projected to grow ' + str(g) + '%.', 'Attached circuit log:']
    for x in cs:
        lines.append(x['circuit_id'] + ' rated ' + str(x['rated_amps']) + ' A, readings ' + fmt_list(x['readings_amps']) + ' A')
    return NL.join(lines)

def t5(f, seed, n):
    p = f['project_name']
    s = f['study_type']
    g = f['growth_percent']
    cs = f['circuits']
    c = cue(s, seed, n)
    lines = ['SERVICE REQUEST', 'Requestor: Facilities Engineering', 'Location: ' + p, 'Request type: ' + c, 'Forecast growth: ' + str(g) + '%', 'Circuit data:']
    for x in cs:
        lines.append(x['circuit_id'] + ' rating ' + str(x['rated_amps']) + ' A; logged ' + fmt_list(x['readings_amps']) + ' A')
    return NL.join(lines)

def t6(f, seed, n):
    p = f['project_name']
    s = f['study_type']
    g = f['growth_percent']
    cs = f['circuits']
    c = cue(s, seed, n)
    lines = ['LOAD STUDY DATA EXPORT', 'Project: ' + p, 'Basis: ' + c, 'Growth: ' + str(g) + '%', 'Circuits:']
    for x in cs:
        lines.append(x['circuit_id'] + ' | ' + str(x['rated_amps']) + ' | ' + fmt_list(x['readings_amps']))
    return NL.join(lines)

def t7(f, seed, n):
    p = f['project_name']
    s = f['study_type']
    g = f['growth_percent']
    cs = f['circuits']
    c = cue(s, seed, n)
    lines = ['COMMISSIONING PACKET', 'Project: ' + p, 'Installation status: ' + c, 'Projected growth: ' + str(g) + ' percent', 'Circuit schedule (amps):']
    for x in cs:
        lines.append(x['circuit_id'] + ' rated ' + str(x['rated_amps']) + ' A, logged ' + fmt_list(x['readings_amps']) + ' A')
    return NL.join(lines)

def t8(f, seed, n):
    p = f['project_name']
    s = f['study_type']
    g = f['growth_percent']
    cs = f['circuits']
    c = cue(s, seed, n)
    lines = ['MAINTENANCE LOG', 'Asset/Site: ' + p, 'Condition: ' + c, 'Growth projection: ' + str(g) + '%', 'Readings:']
    for x in cs:
        lines.append(x['circuit_id'] + ' rating ' + str(x['rated_amps']) + ' A; readings ' + fmt_list(x['readings_amps']))
    return NL.join(lines)

def t9(f, seed, n):
    p = f['project_name']
    s = f['study_type']
    g = f['growth_percent']
    cs = f['circuits']
    c = cue(s, seed, n)
    lines = ['CAPITAL REQUEST', 'Project title: ' + p, 'Project stage: ' + c, 'Estimated load growth: ' + str(g) + '%', 'Supporting circuit data:']
    for x in cs:
        lines.append(x['circuit_id'] + ' | ' + str(x['rated_amps']) + ' | ' + fmt_list(x['readings_amps']))
    return NL.join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    templates = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]
    out = []
    for n in range(args.per_task):
        f = make_facts(args.seed, n)
        idx = h(args.seed, n, 'template') % len(templates)
        text = templates[idx](f, args.seed, n)
        obj = {'id': 'v-383-' + str(n).zfill(2), 'sample_no': 383, 'input': text, 'facts': f}
        out.append(json.dumps(obj, separators=(',', ':')))
    sys.stdout.write(NL.join(out) + NL)

if __name__ == '__main__':
    main()
