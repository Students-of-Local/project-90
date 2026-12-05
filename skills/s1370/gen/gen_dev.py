import argparse
import hashlib
import json
import sys
import datetime


class Rng:
    def __init__(self, tag):
        self.tag = tag
        self.i = 0

    def u(self):
        d = hashlib.sha256(f"{self.tag}-{self.i}".encode()).digest()
        self.i += 1
        return int.from_bytes(d[:8], 'big')

    def pick(self, seq):
        return seq[self.u() % len(seq)]

    def rint(self, a, b):
        return a + self.u() % (b - a + 1)

    def chance(self, k, n):
        return self.u() % n < k

    def shuffle(self, seq):
        a = list(seq)
        for i in range(len(a) - 1, 0, -1):
            j = self.u() % (i + 1)
            a[i], a[j] = a[j], a[i]
        return a


METALS = {
    'mild_steel': ['mild steel', 'carbon steel', 'A36'],
    'stainless_304': ['304 stainless', 'stainless 304', 'SS304'],
    'aluminum_6061': ['6061 aluminum', 'aluminium 6061', '6061'],
    'copper': ['copper', 'Cu'],
}
KEYS = ['mild_steel', 'stainless_304', 'aluminum_6061', 'copper']
PROCS = {'mig': ['MIG', 'GMAW'], 'tig': ['TIG', 'GTAW'], 'stick': ['stick', 'SMAW']}
JOINTS = {
    'butt': ['butt joint', 'butt'],
    'fillet': ['fillet', 'fillet weld'],
    'lap': ['lap joint', 'lap'],
}
POPTS = {
    'mild_steel': ['mig', 'tig', 'stick', 'stick'],
    'stainless_304': ['mig', 'tig', 'stick'],
    'aluminum_6061': ['mig', 'tig'],
    'copper': ['tig', 'mig'],
}
PARTS = ['Bracket Assembly', 'Hydraulic Manifold Frame', 'Exhaust Flange', 'Tank Baffle',
         'Pump Housing Cover', 'Gusset Plate', 'Handrail Post', 'Heat Sink Base',
         'Bus Bar Support', 'Conveyor Side Rail', 'Cable Tray Hanger', 'Axle Mount',
         'Skid Frame Corner', 'Bumper Reinforcement', 'Battery Tray', 'Valve Body Cap',
         'Hopper Chute', 'Motor Base Plate', 'Fuel Rail Bracket', 'Door Hinge Leaf',
         'Lifting Lug', 'Sample Rack', 'Boiler Access Panel', 'Trailer Tongue',
         'Duct Transition', 'Support Arm', 'Mixer Paddle Mount', 'Frame Cross Member']
SUFFIX = ['', '', '', ' Left', ' Right', ' Type B', ' Short', ' Heavy']
THK = {
    'mig': [1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 6.35],
    'tig': [1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 3.2],
    'stick': [3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 16.0, 20.0, 25.0, 9.5, 12.7],
}
WIRE = {
    'mig': [0.8, 0.9, 1.0, 1.2, 1.6],
    'tig': [1.6, 2.4, 3.2, 4.0],
    'stick': [2.5, 3.2, 4.0, 5.0],
}
TITLES = ['NEW WORK JOB SHEET - weld {cell}', 'Weld setup request - {cell}', 'Job sheet / new work - {cell}']
NOUNS = ['plate', 'sheet', 'stock']

L_OPTS = {
    'job': ['Job No', 'Job #', 'Job number', 'WO'],
    'part': ['Part', 'Part name', 'Description'],
    'metal': ['Base metal', 'Material', 'Stock'],
    'thk': ['Thickness', 'Thk', 'Plate thk', 'Material thickness'],
    'proc': ['Process', 'Weld process', 'Proc'],
    'joint': ['Joint', 'Joint type', 'Jt'],
    'wire': ['Wire dia', 'Electrode dia', 'Filler diameter', 'Wire size'],
    'gas': ['Shielding gas', 'Gas mix', 'Gas'],
    'heat': ['Target heat input', 'HI target', 'Heat input (target)'],
    'travel': ['Target travel', 'Travel speed target', 'TS target'],
    'flow': ['Gas flow', 'Flow rate', 'Flow'],
    'qty': ['Qty', 'Quantity', 'Pcs'],
}


def gas_for(r, mk, pr):
    if pr == 'stick':
        return 'Flux shielded'
    if pr == 'tig':
        return r.pick(['Argon 100', 'Argon 99.99', 'Argon 75/He 25'])
    if mk == 'mild_steel':
        return r.pick(['Argon 75/CO2 25', 'Argon 80/CO2 20', 'CO2 100', 'Argon 90/CO2 10'])
    if mk == 'stainless_304':
        return r.pick(['Argon 98/CO2 2', 'Argon 98/O2 2'])
    return r.pick(['Argon 100', 'Argon 75/He 25'])


def nt(r, v):
    if v == int(v):
        i = int(v)
        if i >= 1000:
            return f"{i:,}" if r.chance(1, 2) else str(i)
        if r.chance(1, 3):
            return f"{i}.0"
        return str(i)
    return repr(float(v))


def table(r, c):
    L = c['L']
    d = r.pick([' | ', '\t', ' ; '])
    cols = [(L['job'], c['job']), (L['part'], c['part']), (L['metal'], c['metal']),
            (L['thk'], c['thk'] + ' mm'), (L['proc'], c['proc']), (L['joint'], c['joint']),
            (L['wire'], c['wire'] + ' mm'), (L['gas'], c['gas']),
            (L['heat'], c['heat'] + ' kJ/mm'), (L['travel'], c['travel'] + ' mm/min'),
            (L['flow'], c['flow'] + ' L/min'), (L['qty'], c['qty']), ('Rev', c['rev']),
            ('Due', c['due']), ('Machine', c['mach'])]
    cols = r.shuffle(cols)
    k = r.rint(5, 9)
    out = [r.pick(TITLES).format(cell=c['cell'])]
    for b in (cols[:k], cols[k:]):
        out.append(d.join(x[0] for x in b))
        out.append(d.join(x[1] for x in b))
        out.append('')
    notes = []
    notes.append(f"Shop conversions: 1 in = 25.4 mm. Thickness {c['thk_in']} in; travel {c['ipm']} in/min.")
    notes.append(r.pick([
        'Compute and record the machine settings (current, voltage, wire feed, travel speed, gas flow, heat input) for this new work.',
        'Setter: work out the settings for this new job and record them on the settings record.',
        'Please calculate and log the welding machine settings for the new work.']))
    out.extend(notes)
    return '\n'.join(out)


def prose(r, c):
    intros = [
        f"{c['part']} is new work on {c['mach']} this week, tracked as job {c['job']}: {c['qty']} pieces to {c['dwg']}, due {c['due']}.",
        f"Job {c['job']} is the {c['part']} order, {c['qty']} pieces, drawing {c['dwg']}, rev {c['rev']}, due {c['due']}.",
        f"Weld cell lead's note - set up the {c['part']} under {c['job']} for {c['qty']} pieces ({c['mach']}, due {c['due']}).",
        f"Setup request for {c['mach']}: {c['job']}, {c['part']}, qty {c['qty']}, due {c['due']}.",
    ]
    inch = f" ({c['thk_in']} in)" if r.chance(1, 2) else ''
    noun = r.pick(NOUNS)
    mats = [
        f"The parts are cut from {c['thk']} mm {c['metal']} {noun}{inch}.",
        f"Base metal is {c['metal']}, {c['thk']} mm thick{inch}.",
        f"Material on the cut list: {c['thk']} mm {c['metal']} {noun}{inch}, deburred and cleaned.",
    ]
    procs = [
        f"Process: {c['proc']}. Joint: {c['joint']}. Electrode diameter {c['wire']} mm, gas {c['gas']}.",
        f"The welder will run {c['proc']} with {c['wire']} mm filler, gas {c['gas']}, and the joint is {c['joint']}.",
        f"Joint type {c['joint']}; run it with the {c['proc']} setup, {c['wire']} mm wire, shield with {c['gas']}.",
    ]
    ipmt = f" ({c['ipm']} in/min)" if r.chance(1, 2) else ''
    tars = [
        f"Targets are {c['heat']} kJ/mm heat input, {c['travel']} mm/min travel speed{ipmt} and {c['flow']} L/min gas flow.",
        f"Engineering wants heat input held to about {c['heat']} kJ/mm (target), travel near {c['travel']} mm/min{ipmt}, gas at {c['flow']} L/min.",
        f"Gas flow {c['flow']} L/min; target travel {c['travel']} mm/min{ipmt}; heat input target {c['heat']} kJ/mm.",
    ]
    closes = [
        'Please compute and record the machine settings for this new work.',
        'Work out current, voltage, wire feed, travel speed, gas flow and heat input and record them.',
        'Setter to calculate the settings and write up the settings record before the first part is run.',
    ]
    mid = [r.pick(mats), r.pick(procs), r.pick(tars)]
    if r.chance(1, 2):
        mid = r.shuffle(mid)
    sep = r.pick([' ', '\n'])
    return sep.join([r.pick(intros)] + mid + [r.pick(closes)])


def packet(r, c):
    L = c['L']
    noun = r.pick(NOUNS)
    trav = r.pick([
        f"TRAVELER - Job {c['job']}: {c['part']}, {c['qty']} pieces, drawing {c['dwg']} rev {c['rev']}, due {c['due']}. Route: saw, fit, weld on {c['mach']}, inspect.",
        f"Router for {c['part']} (order {c['job']}). Release qty {c['qty']}; ship {c['due']}; drawing {c['dwg']}, rev {c['rev']}. Weld op assigned to {c['mach']}.",
    ])
    mat = r.pick([
        f"MATERIAL RELEASE - Issued {c['metal']} {noun}, {c['thk']} mm thick, heat lot {c['lot']}, {c['qty']} blanks cut and deburred. Stock bin {c['bin']}.",
        f"Stores ticket: {L['metal']} {c['metal']}; {L['thk']} {c['thk']} mm; lot {c['lot']}; blanks cut to the cut list ({c['thk_in']} in).",
    ])
    wps = r.pick([
        f"WPS EXCERPT {c['wps']} - {L['proc']}: {c['proc']}; {L['joint']}: {c['joint']}; {L['wire']} {c['wire']} mm; {L['gas']} {c['gas']}; {L['flow']} {c['flow']} L/min. Clean the joint by wire brush before welding.",
        f"Weld procedure {c['wps']}: run {c['proc']} on a {c['joint']} with {c['wire']} mm filler or electrode. Gas {c['gas']} at {c['flow']} L/min. Clean the joint before welding.",
    ])
    ipmt = f" ({c['ipm']} in/min)" if r.chance(1, 2) else ''
    eng = r.pick([
        f"ENGINEERING NOTE - Keep to {c['heat']} kJ/mm heat input and about {c['travel']} mm/min travel speed{ipmt} to control distortion. Setter to compute and record the machine settings.",
        f"Eng note on {c['job']}: {L['heat']} {c['heat']} kJ/mm, {L['travel']} {c['travel']} mm/min{ipmt}. Compute current, voltage and wire feed from these and record them on the settings record.",
    ])
    docs = [trav, mat, wps, eng]
    if r.chance(1, 2):
        docs = r.shuffle(docs)
    if r.chance(1, 3):
        docs = [f"{c['part']} - new work packet"] + docs
    return '\n\n'.join(docs)


def build(seed, idx):
    r = Rng(f"{seed}-{idx}")
    mk = KEYS[(idx + 2 * seed) % 4]
    pr = r.pick(POPTS[mk])
    jk = r.pick(['butt', 'fillet', 'lap'])
    thk = r.pick(THK[pr])
    wire = r.pick(WIRE[pr])
    gas = gas_for(r, mk, pr)
    hund = int(round((0.25 + 0.08 * thk) * 20)) * 5 + r.rint(-2, 2) * 5
    hund = max(hund, 30)
    heat = hund / 100.0
    if pr == 'mig':
        travel = r.rint(25, 140) * 10
        flow = float(r.rint(12, 20))
        if r.chance(1, 3):
            flow += 0.5
    elif pr == 'tig':
        travel = r.rint(8, 35) * 10
        flow = float(r.rint(6, 14))
    else:
        travel = r.rint(8, 25) * 10
        flow = 0.0
    travel = float(travel)
    job = r.pick(['JB-', 'WO-', 'J', 'JOB-']) + str(r.rint(1000, 99999))
    part = r.pick(PARTS) + r.pick(SUFFIX)
    shielding = gas
    metal_cue = r.pick(METALS[mk])
    proc_cue = r.pick(PROCS[pr])
    joint_cue = r.pick(JOINTS[jk])
    qty = r.rint(4, 1500)
    due = (datetime.date(2025, 1, 6) + datetime.timedelta(days=r.rint(0, 360))).isoformat()
    c = {
        'job': job, 'part': part, 'metal': metal_cue, 'proc': proc_cue, 'joint': joint_cue,
        'thk': nt(r, thk), 'wire': nt(r, wire), 'gas': shielding, 'heat': nt(r, heat),
        'travel': nt(r, travel), 'flow': nt(r, flow),
        'qty': f"{qty:,}" if qty >= 1000 and r.chance(1, 2) else str(qty),
        'rev': r.pick(['A', 'B', 'C', 'D']), 'due': due,
        'mach': 'WM-' + str(r.rint(11, 98)), 'dwg': 'DWG-' + str(r.rint(10000, 99999)),
        'lot': 'L' + str(r.rint(10000, 99999)), 'bin': str(r.rint(1, 60)),
        'wps': 'WPS-' + str(r.rint(100, 299)), 'cell': 'cell ' + str(r.rint(1, 12)),
        'thk_in': f"{thk / 25.4:.3f}", 'ipm': f"{travel / 25.4:.1f}",
        'L': {k: r.pick(v) for k, v in L_OPTS.items()},
    }
    layout = (idx + seed) % 3
    if layout == 0:
        text = table(r, c)
    elif layout == 1:
        text = prose(r, c)
    else:
        text = packet(r, c)
    facts = {
        'job': {'job_number': job, 'part_name': part},
        'material': {'base_metal': mk, 'thickness_mm': float(thk)},
        'process': {'welding_process': pr, 'joint_type': jk,
                    'wire_diameter_mm': float(wire), 'shielding_gas': shielding},
        'targets': {'heat_input_kj_per_mm': float(heat),
                    'travel_speed_mm_per_min_target': float(travel),
                    'gas_flow_l_per_min': float(flow)},
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    for idx in range(a.per_task):
        text, facts = build(a.seed, idx)
        row = {'id': f"d-s{a.seed}-t1370-{idx:02d}", 'sample_no': 1370,
               'input': text, 'facts': facts}
        sys.stdout.write(json.dumps(row) + '\n')


if __name__ == '__main__':
    main()
