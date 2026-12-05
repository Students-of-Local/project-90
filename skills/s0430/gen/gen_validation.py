import argparse
import hashlib
import json
import sys

SAMPLE_NO = 430

def n1(x):
    return f'{x:,.1f}'

def p1(x):
    return f'{x:.1f}%'

def cue_for(d):
    return {
        'soiling': 'soiling loss',
        'temperature': 'temperature loss',
        'wiring': 'wiring loss',
        'mismatch': 'module mismatch',
        'none': 'no dominant loss'
    }[d]

NAMES = [
    'Cedar Ridge Array',
    'Mesa Verde Plant',
    'Harbor Point Array',
    'Juniper Flats Plant',
    'Copper Basin Array',
    'Willow Creek Plant',
    'Granite Mesa Array',
    'Salt Fork Plant',
    'Pine Hollow Array',
    'Red Bluff Plant'
]

ARCHETYPES = [
    {'dc': 480.0, 'inv': 400.0, 'gti': 1650.0, 'soiling': 3.8, 'temp': 2.1, 'wiring': 1.2, 'mismatch': 0.9, 'eff': 96.8, 'dom': 'soiling'},
    {'dc': 620.0, 'inv': 500.0, 'gti': 1780.5, 'soiling': 1.8, 'temp': 6.4, 'wiring': 1.1, 'mismatch': 0.8, 'eff': 97.2, 'dom': 'temperature'},
    {'dc': 315.5, 'inv': 300.0, 'gti': 1520.0, 'soiling': 2.2, 'temp': 3.0, 'wiring': 4.1, 'mismatch': 1.0, 'eff': 96.5, 'dom': 'wiring'},
    {'dc': 750.0, 'inv': 600.0, 'gti': 1890.0, 'soiling': 1.5, 'temp': 2.8, 'wiring': 1.2, 'mismatch': 3.6, 'eff': 97.5, 'dom': 'mismatch'},
    {'dc': 1200.0, 'inv': 1000.0, 'gti': 2050.0, 'soiling': 0.8, 'temp': 0.9, 'wiring': 0.6, 'mismatch': 0.5, 'eff': 98.1, 'dom': 'none'},
    {'dc': 275.0, 'inv': 250.0, 'gti': 1420.0, 'soiling': 4.2, 'temp': 2.5, 'wiring': 1.3, 'mismatch': 1.1, 'eff': 95.9, 'dom': 'soiling'},
    {'dc': 890.0, 'inv': 700.0, 'gti': 1710.0, 'soiling': 2.0, 'temp': 7.1, 'wiring': 1.4, 'mismatch': 0.9, 'eff': 96.9, 'dom': 'temperature'},
    {'dc': 1450.0, 'inv': 1200.0, 'gti': 2100.0, 'soiling': 1.7, 'temp': 2.2, 'wiring': 3.8, 'mismatch': 1.2, 'eff': 97.0, 'dom': 'wiring'},
    {'dc': 540.0, 'inv': 450.0, 'gti': 1580.0, 'soiling': 1.9, 'temp': 2.6, 'wiring': 1.0, 'mismatch': 4.3, 'eff': 96.6, 'dom': 'mismatch'},
    {'dc': 1000.0, 'inv': 800.0, 'gti': 1960.0, 'soiling': 0.7, 'temp': 0.8, 'wiring': 0.5, 'mismatch': 0.6, 'eff': 98.3, 'dom': 'none'}
]

def make_input(t, c):
    name = c['name']
    dc = n1(c['dc'])
    inv = n1(c['inv'])
    gti = n1(c['gti'])
    soil = p1(c['soiling'])
    temp = p1(c['temp'])
    wire = p1(c['wiring'])
    mism = p1(c['mismatch'])
    eff = p1(c['eff'])
    cue = c['cue']
    if t == 0:
        return f'''PV Performance Simulation Request
Site: {name}
Equipment schedule: DC array {dc} kWp; inverter block {inv} kW AC.
Met station annual plane-of-array irradiation: {gti} kWh/m2.
Loss register: Dirt accumulation derate {soil}; Cell heating derate {temp}; Conductor loss {wire}; String variation {mism}.
Inverter conversion efficiency: {eff}.
Reviewer note: {cue} was flagged for the optimization run.'''
    if t == 1:
        return f'''Vendor datasheet excerpt and site addendum
Asset: {name}
Inverter AC rating: {inv} kW. Array DC capacity: {dc} kWp.
Site addendum: annual GTI {gti} kWh/m2; inverter efficiency {eff}.
Derate schedule in order: Cell heating {temp}; Dirt accumulation {soil}; String variation {mism}; Conductor {wire}.
Simulation classification: {cue}.'''
    if t == 2:
        return f'''Work order packet for performance simulation
WO reference: {name}
Line 1: DC nameplate {dc} kWp
Line 2: AC inverter {inv} kW
Line 3: annual POA {gti} kWh/m2
Line 4: conversion {eff}
Line 5: dirt {soil}; heating {temp}; conductor {wire}; string {mism}
Disposition: {cue}.'''
    if t == 3:
        return f'''raw_pv_inputs.txt with codebook
codebook: dc_kwp=DC kWp; ac_kw=AC kW; poa_kwh_m2=POA kWh/m2; dirt_pct=dirt %; heat_pct=heating %; cond_pct=conductor %; string_pct=string %; conv_pct=conversion %
record;{name};{dc};{inv};{gti};{soil};{temp};{wire};{mism};{eff}
classification;{cue}'''
    if t == 4:
        return f'''Capital appropriation summary for performance simulation
Project: {name}
Purchasing register rows:
- PV modules, DC total {dc} kWp
- Inverters, AC total {inv} kW
- Met mast annual POA {gti} kWh/m2
- O and M derate schedule: dirt {soil}; heating {temp}; conductor {wire}; string {mism}
- Inverter efficiency {eff}
Engineering disposition: {cue}.'''
    if t == 5:
        return f'''Delivery and commissioning log
Asset: {name}
Delivered DC capacity {dc} kWp; inverter AC {inv} kW.
Irradiance file: {gti} kWh/m2 annual.
Commissioning checks: conversion {eff}; dirt {soil}; heating {temp}; conductor {wire}; string {mism}.
Log note: {cue}.'''
    if t == 6:
        return f'''Inspection report for PV performance model
Facility: {name}
Nameplate: {dc} kWp DC, {inv} kW AC.
Resource: {gti} kWh/m2/yr.
Measured derates: heating {temp}; dirt {soil}; string {mism}; conductor {wire}.
Efficiency: {eff}.
Finding: {cue}.'''
    if t == 7:
        return f'''Field service report and simulation input sheet
System name: {name}
The service crew recorded {dc} kWp of DC capacity and {inv} kW of inverter capacity.
The annual plane-of-array irradiation is {gti} kWh/m2.
The performance model uses {eff} conversion efficiency with dirt {soil}, heating {temp}, conductor {wire}, and string {mism} derates.
The engineer selected {cue} for the efficiency optimization.'''
    if t == 8:
        return f'''Weather station and meter summary for {name}
The plant has {dc} kWp of DC modules and {inv} kW of inverter capacity.
The annual plane-of-array irradiation at the site is {gti} kWh/m2.
The performance model applies a conversion efficiency of {eff} and the following derates: dirt {soil}; heating {temp}; conductor {wire}; string {mism}.
The reviewer selected {cue} for the energy production optimization.'''
    return f'''Site survey attachment for simulation
Facility: {name}
Surveyed array: {dc} kWp DC; inverter package: {inv} kW AC.
Solar resource: {gti} kWh/m2 per year.
Quote assumptions: inverter efficiency {eff}; dirt {soil}; heating {temp}; conductor {wire}; string {mism}.
Survey conclusion: {cue}.'''

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    n = args.per_task
    off = int(hashlib.sha256(args.seed.encode()).hexdigest()[:8], 16) % 10
    off2 = int(hashlib.sha256((args.seed + '-layout').encode()).hexdigest()[:8], 16) % 10
    for i in range(n):
        a = ARCHETYPES[(i + off) % 10]
        t = (i + off2) % 10
        name = NAMES[i % 10]
        c = dict(a)
        c['name'] = name
        c['cue'] = cue_for(a['dom'])
        inp = make_input(t, c)
        facts = {
            'system': {
                'name': name,
                'dc_kwp': a['dc'],
                'inverter_ac_kw': a['inv']
            },
            'irradiance': {
                'annual_gti_kwh_per_m2': a['gti']
            },
            'losses': {
                'soiling_pct': a['soiling'],
                'temperature_pct': a['temp'],
                'wiring_pct': a['wiring'],
                'mismatch_pct': a['mismatch']
            },
            'inverter_efficiency_pct': a['eff'],
            'dominant_loss': a['dom']
        }
        row = {
            'id': f'v-430-{i:02d}',
            'sample_no': SAMPLE_NO,
            'input': inp,
            'facts': facts
        }
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
