import argparse
import hashlib
import json
import sys

SAMPLE = 723
NL = chr(10)
K = ['channel', 'fidelity_reading', 'fidelity_target', 'fidelity_tolerance', 'fidelity_setting', 'brightness_reading', 'brightness_target', 'brightness_tolerance', 'brightness_setting', 'contrast_reading', 'contrast_target', 'contrast_tolerance', 'contrast_setting']
LABELS = {
'channel': 'Feed under test',
'fidelity_reading': 'Chroma burst reading',
'fidelity_target': 'Chroma spec target',
'fidelity_tolerance': 'Chroma tolerance',
'fidelity_setting': 'Chroma gain panel step',
'brightness_reading': 'Pedestal reading',
'brightness_target': 'Pedestal target',
'brightness_tolerance': 'Pedestal tolerance',
'brightness_setting': 'Black level panel step',
'contrast_reading': 'Peak white reading',
'contrast_target': 'Peak white target',
'contrast_tolerance': 'Peak white tolerance',
'contrast_setting': 'Video gain panel step'
}
HEADERS = ['MASTER CONTROL SHIFT LOG', 'QC CALIBRATION WORKSHEET', 'SERVICE REPORT - VIDEO CONSOLE', 'TRANSMISSION QC PACKET', 'CALIBRATION TICKET', 'SHIFT HANDOVER NOTE', 'VIDEO CONSOLE CONTROL PANEL REPORT', 'BROADCAST LINE-UP SHEET', 'MAINTENANCE ORDER - CHROMA PED WHITE', 'DAILY TRANSMISSION CHECK LOG']
FOOTERS = ['Operator', 'Bench', 'Technician', 'Packet ref', 'Ticket', 'Handover to', 'Panel', 'Line-up ref', 'Order', 'Check ref']
CHANNELS = ['Studio B Feed 2', 'Remote Truck 4', 'Studio A Feed 1', 'Mobile Unit 7', 'Satellite Link 3', 'Studio C Feed 5', 'Remote Truck 9', 'Studio B Feed 1', 'Mobile Unit 2', 'Satellite Link 8']
SETTINGS = [40, 42, 44, 46, 48, 50, 52, 54, 56, 58, 60, 62, 64, 66, 68, 70, 20.5, 18, 22.5, 61, 70.5]
DATES = ['2025-03-04', '2025-03-11', '2025-04-02', '2025-04-19', '2025-05-06', '2025-05-23', '2025-06-08', '2025-06-27', '2025-07-15', '2025-08-01']

def h(seed, n, salt):
    return hashlib.sha256((seed + '-' + str(n) + '-' + salt).encode()).digest()

def pick(seed, n, salt, seq):
    return seq[int.from_bytes(h(seed, n, salt)[:8], 'big') % len(seq)]

def jitter(seed, n, salt, target, tol):
    d = int.from_bytes(h(seed, n, salt)[:8], 'big')
    units = int(round(tol * 10))
    if units == 0:
        v = target
    else:
        v = target + ((d % (2 * units + 1)) - units) / 10.0
    v = round(v, 1)
    if v == int(v):
        return int(v)
    return v

def make_facts(seed, n):
    ch = pick(seed, n, 'ch', CHANNELS)
    ft = pick(seed, n, 'ft', [40, 40, 40, 38, 42])
    ftol = pick(seed, n, 'ftol', [0, 0.5, 1, 1.5, 2, 2.5, 3])
    fr = jitter(seed, n, 'fr', ft, ftol)
    fs = pick(seed, n, 'fs', SETTINGS)
    bt = pick(seed, n, 'bt', [7.5, 7.5, 7.5, 7.0, 8.0])
    btol = pick(seed, n, 'btol', [0, 0.5, 1, 1.5, 2])
    br = jitter(seed, n, 'br', bt, btol)
    bs = pick(seed, n, 'bs', SETTINGS)
    ct = pick(seed, n, 'ct', [100, 100, 100, 98, 102])
    ctol = pick(seed, n, 'ctol', [0, 0.5, 1, 1.5, 2, 2.5, 3])
    cr = jitter(seed, n, 'cr', ct, ctol)
    cs = pick(seed, n, 'cs', SETTINGS)
    return {'channel': ch, 'fidelity_reading': fr, 'fidelity_target': ft, 'fidelity_tolerance': ftol, 'fidelity_setting': fs, 'brightness_reading': br, 'brightness_target': bt, 'brightness_tolerance': btol, 'brightness_setting': bs, 'contrast_reading': cr, 'contrast_target': ct, 'contrast_tolerance': ctol, 'contrast_setting': cs}

def make_meta(seed, n):
    d = h(seed, n, 'meta')
    wo = 'WO-' + str(1000 + int.from_bytes(d[:2], 'big') % 9000)
    date = DATES[int.from_bytes(d[2:4], 'big') % len(DATES)]
    ref = 'REF-' + str(100 + int.from_bytes(d[4:6], 'big') % 900)
    return (wo, date, ref)

def render(style, facts, meta):
    head = HEADERS[style]
    wo = 'Work order: ' + meta[0]
    dt = 'Date: ' + meta[1]
    ch = facts['channel']
    fr = str(facts['fidelity_reading']) + ' IRE'
    ft = str(facts['fidelity_target']) + ' IRE'
    ftol = str(facts['fidelity_tolerance']) + ' IRE'
    fs = str(facts['fidelity_setting']) + ' steps'
    br = str(facts['brightness_reading']) + ' IRE'
    bt = str(facts['brightness_target']) + ' IRE'
    btol = str(facts['brightness_tolerance']) + ' IRE'
    bs = str(facts['brightness_setting']) + ' steps'
    cr = str(facts['contrast_reading']) + ' IRE'
    ct = str(facts['contrast_target']) + ' IRE'
    ctol = str(facts['contrast_tolerance']) + ' IRE'
    cs = str(facts['contrast_setting']) + ' steps'
    if style % 3 == 0:
        lines = [head, wo, dt, 'Feed: ' + ch, '', '| Parameter | Measured | Spec | Tolerance | Panel step |', '| Chroma burst | ' + fr + ' | ' + ft + ' | ' + ftol + ' | ' + fs + ' |', '| Pedestal | ' + br + ' | ' + bt + ' | ' + btol + ' | ' + bs + ' |', '| Peak white | ' + cr + ' | ' + ct + ' | ' + ctol + ' | ' + cs + ' |']
    elif style % 3 == 1:
        lines = [head, wo, dt, 'Feed under test: ' + ch, '', 'During the line-up the chroma burst measured ' + fr + ' against a target of ' + ft + ' with tolerance ' + ftol + '; the chroma gain panel was at ' + fs + '.', 'The pedestal read ' + br + ', target ' + bt + ', tolerance ' + btol + ', with the black level panel at ' + bs + '.', 'Peak white measured ' + cr + ', target ' + ct + ', tolerance ' + ctol + ', with video gain at ' + cs + '.']
    else:
        lines = [head, wo, dt, 'Feed: ' + ch, '', 'Register entries:', '- Chroma burst: reading ' + fr + ', target ' + ft + ', tolerance ' + ftol + ', panel ' + fs, '- Pedestal: reading ' + br + ', target ' + bt + ', tolerance ' + btol + ', panel ' + bs, '- Peak white: reading ' + cr + ', target ' + ct + ', tolerance ' + ctol + ', panel ' + cs]
    lines.append('')
    lines.append(FOOTERS[style] + ': ' + meta[2])
    return NL.join(lines)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--seed', required=True)
    p.add_argument('--per-task', type=int, default=10)
    a = p.parse_args()
    for i in range(a.per_task):
        facts = make_facts(a.seed, i)
        meta = make_meta(a.seed, i)
        inp = render(i % len(HEADERS), facts, meta)
        row = {'id': 'v-' + str(SAMPLE) + '-' + format(i, '02d'), 'sample_no': SAMPLE, 'input': inp, 'facts': facts}
        sys.stdout.write(json.dumps(row, separators=(',', ':')) + NL)

if __name__ == '__main__':
    main()
