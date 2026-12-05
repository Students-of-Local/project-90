import argparse
import hashlib
import json


def hv(seed, n, tag, mod):
    d = hashlib.sha256(f"{seed}-{n}|{tag}".encode()).hexdigest()
    return int(d, 16) % mod


CUES = {
    'mild_steel': ['mild steel', 'carbon steel'],
    'stainless_steel': ['stainless', '304 stainless', '316 stainless'],
    'aluminum': ['aluminum', 'aluminium'],
    'copper': ['copper'],
}
METHOD_CUES = {
    'mig': ['MIG', 'GMAW'],
    'tig': ['TIG', 'GTAW'],
    'stick': ['stick', 'SMAW'],
    'brazing': ['brazing'],
    'soldering': ['soldering'],
}
GAS_CUES = {
    'argon': ['100% argon', 'pure argon', 'argon'],
    'argon_co2': ['argon/CO2', '75/25', 'argon CO2 mix'],
    'none': ['no gas', 'gasless'],
}

COMBOS = [
    ('mig', 'mild_steel', ['argon_co2'], [0.8, 0.9, 1.0, 1.2]),
    ('mig', 'stainless_steel', ['argon', 'argon_co2'], [0.8, 0.9, 1.0]),
    ('mig', 'aluminum', ['argon'], [1.0, 1.2]),
    ('tig', 'stainless_steel', ['argon'], [0, 1.6, 2.4]),
    ('tig', 'aluminum', ['argon'], [2.4, 3.2]),
    ('tig', 'mild_steel', ['argon'], [0, 1.6, 2.4]),
    ('tig', 'copper', ['argon'], [1.6, 2.4, 3.2]),
    ('stick', 'mild_steel', ['none'], [2.5, 3.2, 4]),
    ('stick', 'stainless_steel', ['none'], [2.5, 3.2]),
    ('brazing', 'copper', ['none', 'argon'], [1.6, 2.0]),
    ('brazing', 'mild_steel', ['none'], [1.6, 2.4]),
    ('soldering', 'copper', ['none'], [0.8, 1, 1.6]),
]

AMPS = {
    'mig': [18, 20, 22, 24, 25, 26, 28, 30, 32, 35],
    'tig': [25, 28, 30, 32, 35, 38, 40],
    'stick': [28, 30, 32, 35, 38, 40],
    'brazing': [8, 10, 12, 14, 15],
    'soldering': [4, 5, 6, 8, 10],
}
VBASE = {
    'mig': [14, 15, 16, 17, 18, 19, 20],
    'tig': [10, 11, 12, 13, 14],
    'stick': [18, 20, 22, 24],
    'brazing': [8, 9, 10, 12],
    'soldering': [6, 8, 9, 10],
}
VPER = [0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1]
GFLOW = [1, 1.2, 1.5, 1.8, 2, 2.2, 2.5, 3]
TRAVEL = {
    'mig': [250, 300, 350, 400, 450, 500, 1200, 1500],
    'tig': [120, 150, 180, 200, 240, 1100],
    'stick': [100, 120, 150, 180, 200],
    'brazing': [60, 80, 100, 120, 150],
    'soldering': [40, 60, 80, 100, 200],
}
LOSS = [2, 2.5, 3, 3.5, 4, 5, 6, 7, 8]
THICK = {
    'mig': [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 12],
    'tig': [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10],
    'stick': [2, 3, 4, 5, 6, 8, 10, 12],
    'brazing': [1, 1.5, 2, 3, 4],
    'soldering': [1, 1.5, 2, 3, 4],
}

ADJ = ['Harbor', 'Ridgeline', 'Cedar', 'Summit', 'Delta', 'Northgate', 'Alder', 'Lakeview',
       'Marlow', 'Tamarack', 'Westbrook', 'Orchard', 'Granite', 'Kestrel', 'Larkspur']
NOUN1 = ['Lift', 'Pump', 'Tank', 'Frame', 'Hinge', 'Guard', 'Hopper', 'Rail', 'Drive', 'Mixer']
NOUN2 = ['Bracket', 'Plate', 'Flange', 'Housing', 'Support', 'Manifold', 'Panel', 'Mount']
CUSTS = ['Calder Marine', 'Pinewood Equipment', 'Halvorsen Fabrication', 'Brightwater Systems',
         'Orrin Dairy Machinery', 'Tolliver Rail', 'Marsh Hollow Farms', 'Veldt Packaging',
         'Kinlow Energy', 'Axiom Trailers']
JOINTS = ['square butt joint', 'lap joint', 'T-joint', 'corner joint', 'fillet joint', 'flange edge joint']
SUPS = ['R. Okafor', 'M. Lindqvist', 'T. Banerjee', 'S. Duarte', 'K. Whitlock']
FORMS = ['plate', 'sheet', 'strip', 'plate']


def fmt(x, comma):
    s = '%g' % x
    if comma and float(x).is_integer() and abs(x) >= 1000:
        s = f"{int(x):,}"
    return s


def num(x):
    return int(x) if float(x).is_integer() else float(round(x, 2))


def build(seed, n):
    i = seed * 10 + n

    def h(tag, m):
        return hv(seed, n, tag, m)

    def pick(tag, lst):
        return lst[h(tag, len(lst))]

    method, metal, gas_opts, wires = COMBOS[i % 12]
    gas = pick('gas', gas_opts)
    wire = pick('wire', wires)
    t = pick('thk', THICK[method])
    amps = pick('amps', AMPS[method])
    vb = pick('vb', VBASE[method])
    vp = pick('vp', VPER)
    gf = 0 if gas == 'none' else pick('gf', GFLOW)
    tb = pick('tb', TRAVEL[method])
    tl = pick('tl', LOSS)

    prefix = pick('pre', ['WO-', 'JOB-', 'WO-'])
    wo = f"{prefix}{30000 + seed * 1000 + n * 37 + h('wo', 30)}"
    part = f"{ADJ[(i * 7 + h('a', 3)) % len(ADJ)]} {NOUN1[(i * 3 + h('n1', 3)) % len(NOUN1)]} {NOUN2[(i + h('n2', 2)) % len(NOUN2)]}"
    if h('shortpart', 4) == 0:
        part = f"{ADJ[(i * 5 + 1) % len(ADJ)]} {NOUN2[(i + 3) % len(NOUN2)]}"

    cust = pick('cust', CUSTS)
    qty = 2 + h('qty', 198)
    due = f"2025-{1 + h('mo', 12):02d}-{1 + h('dy', 28):02d}"
    joint = pick('joint', JOINTS)
    lot = f"L{1000 + h('lot', 9000)}"
    dwg = f"DWG-{100 + h('dwg', 900)}-{'ABCDEF'[h('dwgl', 6)]}"
    sup = pick('sup', SUPS)
    ref = f"SG-{10 + h('ref', 80)}"
    form = pick('form', FORMS)

    metal_cue = pick('mc', CUES[metal])
    method_cue = pick('meth', METHOD_CUES[method])
    gas_cue = pick('gc', GAS_CUES[gas])
    comma = h('comma', 2) == 0
    pct = fmt(tl, False) + ('%' if h('pct', 2) == 0 else ' percent')

    S = {
        'a': fmt(amps, False), 'vb': fmt(vb, False), 'vp': fmt(vp, False),
        'gf': fmt(gf, False), 'tb': fmt(tb, comma), 'tl': pct,
    }
    ts = fmt(t, False)
    ws = fmt(wire, False)
    lead = h('lead', 3)
    layout = (i + i // 3) % 3
    lab = h('lab', 3)

    def pipe(cols):
        cols = sorted(cols, key=lambda c: hv(seed, n, 'sh' + c[0], 10 ** 6))
        return '| ' + ' | '.join(c[0] for c in cols) + ' |\n| ' + ' | '.join(c[1] for c in cols) + ' |'

    closing = pick('close', [
        'Compute the machine settings for this job and record them on the settings sheet.',
        'Please work out the settings and log them for the new work.',
        'Settings to be calculated and entered on the setup record before first article.',
    ])

    if layout == 0:
        title = pick('title', ['SHOP TRAVELER', 'WELD CELL ROUTER', 'NEW WORK RELEASE'])
        first = [title, f"{part} - {title}", f"{wo} - {title}"][lead]
        H_wo = ['WO', 'Work order', 'Job no.'][lab]
        H_part = ['Part', 'Description', 'Part name'][lab]
        job = pipe([(H_wo, wo), (H_part, part), ('Qty', str(qty)), ('Due', due),
                    ('Customer', cust), ('Drawing', dwg)])
        mat = pipe([
            (['Material', 'Base metal', 'Mat'][lab], f"{metal_cue} {form}"),
            (['Thk (mm)', 'Thickness mm', 'Plate t (mm)'][lab], ts),
            (['Joint', 'Joint type', 'Jt'][lab], joint),
            (['Process', 'Method', 'Proc'][lab], method_cue),
            (['Wire dia (mm)', 'Filler/electrode dia mm', 'Dia mm'][lab], ws),
            (['Shielding', 'Gas', 'Gas mix'][lab], gas_cue),
        ])
        gcols = [
            (['Amps/mm', 'A per mm', 'Amperes per mm of thickness'][lab], S['a']),
            (['V base', 'Base volts', 'Volts at zero thk'][lab], S['vb']),
            (['V/mm', 'Volts per mm', 'Voltage rise per mm'][lab], S['vp']),
            (['Gas L/min/mm', 'Gas flow L/min per mm', 'Flow lpm per mm'][lab], S['gf']),
            (['Travel mm/min @1mm', 'Base travel (mm/min, 1 mm ref)', 'Reference travel mm/min'][lab], S['tb']),
            (['Travel loss %/mm over 1 mm', 'Speed loss per mm above 1 mm', 'Derate per mm >1 mm'][lab], S['tl']),
        ]
        if h('kv', 2) == 0:
            guide = pipe(gcols)
        else:
            guide = '\n'.join(f"  {a}: {b}" for a, b in gcols)
        text = (f"{first}\n\n{job}\n\nMaterial / process:\n{mat}\n\n"
                f"Shop guide excerpt (ref {ref}):\n{guide}\n\n{closing}")
    elif layout == 1:
        if lead == 1:
            op = f"{part} is the new release under {wo} for {cust}, {qty} pieces due {due}."
        elif lead == 2:
            op = f"{wo} covers {qty} pieces of {part} for {cust}, due {due}."
        else:
            op = f"Customer {cust} released {qty} pieces of {part} as {wo}, due {due}."
        mp = method_cue + (' welding' if method in ('mig', 'tig', 'stick') else '')
        if wire == 0:
            wp = 'no filler wire (wire diameter 0 mm, autogenous)'
        else:
            wp = f"{ws} mm {'electrodes' if method == 'stick' else 'filler'}"
        if gas == 'none':
            gp = 'a gasless setup' if gas_cue == 'gasless' else 'no gas supplied'
        else:
            gp = f"{gas_cue} shielding"
        mv = h('mv', 3)
        if mv == 0:
            mid = f"Each piece is {ts} mm {metal_cue} {form}, joined with a {joint} using {mp}, {wp} and {gp}."
        elif mv == 1:
            mid = f"The joint is a {joint} in {metal_cue} {form} that measures {ts} mm; the process is {mp} with {wp}, and the cell runs {gp}."
        else:
            mid = f"Material on the cut list is {metal_cue} {form}, {ts} mm thick (heat lot {lot}, {dwg}). We will use {mp} on a {joint}, with {wp} and {gp}."
        gv = h('gv', 3)
        if gv == 0:
            gd = (f"Shop guide basis: {S['a']} A per mm of thickness; voltage {S['vb']} V at zero thickness rising {S['vp']} V per mm; "
                  f"gas {S['gf']} L/min per mm; travel {S['tb']} mm/min at the 1 mm reference, losing {S['tl']} for each mm above 1 mm.")
        elif gv == 1:
            gd = (f"From the guide: amperage runs {S['a']} amps/mm, base volts are {S['vb']} with {S['vp']} volts added per mm, "
                  f"flow is {S['gf']} litres per minute per mm, and travel starts at {S['tb']} mm per min for 1 mm material with a {S['tl']} loss per additional mm.")
        else:
            gd = (f"The settings guide ({ref}) gives amps per mm = {S['a']}, volts base = {S['vb']}, volts per mm = {S['vp']}, "
                  f"gas flow = {S['gf']} lpm per mm, base travel = {S['tb']} mm/min and travel loss = {S['tl']} per mm over 1 mm.")
        text = f"{op} {mid} {gd} {closing}"
    else:
        if lead == 1:
            d1h = f"{part} - router sheet"
        elif lead == 2:
            d1h = f"{wo} router sheet"
        else:
            d1h = 'ROUTER SHEET'
        d1 = f"{d1h}\nWork order: {wo}\nPart: {part}\nQty: {qty}   Due: {due}\nCustomer: {cust}"
        d2 = (f"MATERIAL RECEIVING\nReceived {metal_cue} {form}, {ts} mm thick, heat lot {lot}.\n"
              f"Joint to prepare: {joint}. Drawing {dwg}.")
        wl = 'Electrode dia' if method == 'stick' else 'Filler dia'
        d3 = (f"WPS SUMMARY\nProcess: {method_cue}\n{wl}: {ws} mm\nShielding: {gas_cue}")
        if h('pk', 2) == 0:
            d4 = (f"SHOP GUIDE EXCERPT {ref}\nAmps per mm of thickness: {S['a']}\nVolts at zero thickness: {S['vb']}\n"
                  f"Voltage increase per mm: {S['vp']}\nGas flow, L/min per mm: {S['gf']}\n"
                  f"Travel speed at 1 mm reference (mm/min): {S['tb']}\nTravel loss per mm above 1 mm: {S['tl']}")
        else:
            d4 = (f"SHOP GUIDE EXCERPT {ref}\nCurrent {S['a']} A/mm; arc voltage {S['vb']} V + {S['vp']} V/mm; "
                  f"gas {S['gf']} L/min/mm.\nTravel: {S['tb']} mm/min at 1 mm, minus {S['tl']} per extra mm.")
        d5 = f"NOTE from {sup}\n{closing}"
        docs = [d2, d3, d4]
        docs = sorted(docs, key=lambda d: hv(seed, n, 'dk' + d[:6], 10 ** 6))
        text = '\n\n----\n\n'.join([d1] + docs + [d5])

    facts = {
        'job': {'work_order': wo, 'part_name': part},
        'material': {'base_metal': metal, 'thickness_mm': num(t)},
        'process': {'method': method, 'wire_diameter_mm': num(wire), 'gas_mix': gas},
        'settings_basis': {
            'amps_per_mm': num(amps), 'volts_base': num(vb), 'volts_per_mm': num(vp),
            'gas_flow_lpm_per_mm': num(gf), 'travel_mm_per_min_base': num(tb),
            'travel_loss_per_mm_pct': num(tl),
        },
    }
    return {'id': f"d-s{seed}-t1370-{n:02d}", 'sample_no': 1370, 'input': text, 'facts': facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n)))


if __name__ == '__main__':
    main()
