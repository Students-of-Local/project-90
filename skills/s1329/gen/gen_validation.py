import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1329
NL = chr(10)
TEST_POOL = ['Seat leakage', 'Actuator stroke', 'Body pressure', 'Response time', 'Leak rate', 'Torque check', 'Position feedback', 'Cycle time']
MATERIAL_POOL = ['Gasket set', 'Packing ring', 'Actuator diaphragm', 'Valve seat', 'Bolts', 'Sealant', 'Filter', 'Lubricant']
REPAIR_POOL = ['Replaced actuator diaphragm', 'Adjusted stem packing', 'Repaired seat ring', 'Replaced positioner', 'Cleaned valve body', 'Tightened flange bolts', 'Replaced solenoid', 'Calibrated controller']
YES_CUES = ['completed', 'done', 'finished']
NO_CUES = ['not completed', 'pending', 'deferred']

def h(seed, n, label):
    data = seed + '-' + str(n) + '-' + label
    return int.from_bytes(hashlib.sha256(data.encode()).digest(), 'big')

def fmt(x):
    return f'{x:.1f}'

def make_facts(seed, n):
    prefixes = ['CV', 'PC', 'VL', 'AC', 'RC']
    prefix = prefixes[h(seed, n, 'up') % len(prefixes)]
    unit_id = prefix + '-' + str(1000 + n * 137 + h(seed, n, 'uid') % 89)
    tests = []
    tcount = 1 + h(seed, n, 'tc') % 3
    tstart = h(seed, n, 'ts') % len(TEST_POOL)
    for i in range(tcount):
        name = TEST_POOL[(tstart + i * 3) % len(TEST_POOL)]
        reading = round(0.5 + (h(seed, n, 'tr' + str(i)) % 90) / 10, 1)
        limit = round(reading + 1.0 + (h(seed, n, 'tl' + str(i)) % 30) / 10, 1)
        tests.append({'test_name': name, 'reading': reading, 'limit': limit})
    materials = []
    mcount = 1 + h(seed, n, 'mc') % 3
    mstart = h(seed, n, 'ms') % len(MATERIAL_POOL)
    for i in range(mcount):
        material = MATERIAL_POOL[(mstart + i * 2) % len(MATERIAL_POOL)]
        quantity = 1 + h(seed, n, 'mq' + str(i)) % 9
        materials.append({'material': material, 'quantity': quantity})
    repairs = []
    cues = []
    rcount = 1 + h(seed, n, 'rc') % 3
    rstart = h(seed, n, 'rs') % len(REPAIR_POOL)
    for i in range(rcount):
        repair = REPAIR_POOL[(rstart + i * 3) % len(REPAIR_POOL)]
        completed = 'yes' if (n + i) % 2 == 0 else 'no'
        pool = YES_CUES if completed == 'yes' else NO_CUES
        cue = pool[h(seed, n, 'rp' + str(i)) % len(pool)]
        repairs.append({'repair': repair, 'completed': completed})
        cues.append(cue)
    facts = {'unit_id': unit_id, 'tests': tests, 'materials': materials, 'repairs': repairs}
    return facts, cues

def layout0(facts, cues):
    lines = ['WORK ORDER / SERVICE RECORD', 'WO: WO-' + facts['unit_id'], 'Unit: ' + facts['unit_id'], 'TEST RESULTS']
    for t in facts['tests']:
        lines.append('- ' + t['test_name'] + ': reading ' + fmt(t['reading']) + ', acceptance limit ' + fmt(t['limit']))
    lines.append('MATERIALS USED')
    for m in facts['materials']:
        lines.append('- ' + m['material'] + ': qty ' + str(m['quantity']))
    lines.append('REPAIRS')
    for i, r in enumerate(facts['repairs']):
        lines.append('- ' + r['repair'] + ': ' + cues[i])
    return NL.join(lines)

def layout1(facts, cues):
    lines = ['CMMS EXPORT - ASSET MAINTENANCE', 'Asset ID | ' + facts['unit_id'], 'Test | Reading | Limit']
    for t in facts['tests']:
        lines.append(t['test_name'] + ' | ' + fmt(t['reading']) + ' | ' + fmt(t['limit']))
    lines.append('Material | Qty')
    for m in facts['materials']:
        lines.append(m['material'] + ' | ' + str(m['quantity']))
    lines.append('Repair | Status')
    for i, r in enumerate(facts['repairs']):
        lines.append(r['repair'] + ' | ' + cues[i])
    return NL.join(lines)

def layout2(facts, cues):
    lines = ['VALVE INSPECTION CHECKLIST', 'Unit tag: ' + facts['unit_id'], 'Checks:']
    for t in facts['tests']:
        lines.append('[ ] ' + t['test_name'] + ' - measured ' + fmt(t['reading']) + '; pass limit ' + fmt(t['limit']))
    lines.append('Consumables:')
    for m in facts['materials']:
        lines.append(m['material'] + ' x ' + str(m['quantity']))
    lines.append('Work performed:')
    for i, r in enumerate(facts['repairs']):
        lines.append(r['repair'] + ' - ' + cues[i])
    return NL.join(lines)

def layout3(facts, cues):
    lines = ['SERVICE REPORT', 'Customer asset: ' + facts['unit_id'], 'Technician notes:']
    for t in facts['tests']:
        lines.append('Test ' + t['test_name'] + ' returned ' + fmt(t['reading']) + ' against limit ' + fmt(t['limit']) + '.')
    lines.append('Parts consumed:')
    for m in facts['materials']:
        lines.append(m['material'] + ' (' + str(m['quantity']) + ').')
    lines.append('Repair line:')
    for i, r in enumerate(facts['repairs']):
        lines.append(r['repair'] + '; status ' + cues[i] + '.')
    return NL.join(lines)

def layout4(facts, cues):
    lines = ['MAINTENANCE LOG', 'Entry for ' + facts['unit_id'], 'Tests recorded:']
    for t in facts['tests']:
        lines.append(t['test_name'] + ': ' + fmt(t['reading']) + ' (limit ' + fmt(t['limit']) + ')')
    lines.append('Materials issued:')
    for m in facts['materials']:
        lines.append(m['material'] + ' - ' + str(m['quantity']))
    lines.append('Repair actions:')
    for i, r in enumerate(facts['repairs']):
        lines.append(r['repair'] + ' - ' + cues[i])
    return NL.join(lines)

def layout5(facts, cues):
    lines = ['MAINTENANCE REGISTER', 'Unit ' + facts['unit_id'], 'Test readings:']
    for t in facts['tests']:
        lines.append(t['test_name'] + '=' + fmt(t['reading']) + '; limit=' + fmt(t['limit']))
    lines.append('Material issue:')
    for m in facts['materials']:
        lines.append(m['material'] + ' qty ' + str(m['quantity']))
    lines.append('Repair status:')
    for i, r in enumerate(facts['repairs']):
        lines.append(r['repair'] + ' ' + cues[i])
    return NL.join(lines)

def layout6(facts, cues):
    lines = ['WORK PACKET', 'Asset: ' + facts['unit_id'], '1. Test record']
    for t in facts['tests']:
        lines.append(t['test_name'] + ': ' + fmt(t['reading']) + '; acceptance ' + fmt(t['limit']))
    lines.append('2. Material usage')
    for m in facts['materials']:
        lines.append(m['material'] + ': ' + str(m['quantity']))
    lines.append('3. Repair record')
    for i, r in enumerate(facts['repairs']):
        lines.append(r['repair'] + ': ' + cues[i])
    return NL.join(lines)

def layout7(facts, cues):
    lines = ['From: maintenance desk', 'Subject: ' + facts['unit_id'] + ' service handover', '', 'Tests:']
    for t in facts['tests']:
        lines.append(t['test_name'] + ' at ' + fmt(t['reading']) + ', limit ' + fmt(t['limit']) + '.')
    lines.append('Materials:')
    for m in facts['materials']:
        lines.append(m['material'] + ' used ' + str(m['quantity']) + '.')
    lines.append('Repair:')
    for i, r in enumerate(facts['repairs']):
        lines.append(r['repair'] + ' ' + cues[i] + '.')
    return NL.join(lines)

def layout8(facts, cues):
    lines = ['ASSET CARD ' + facts['unit_id'], 'TEST / READING / LIMIT']
    for t in facts['tests']:
        lines.append(t['test_name'] + ' / ' + fmt(t['reading']) + ' / ' + fmt(t['limit']))
    lines.append('MATERIAL / QTY')
    for m in facts['materials']:
        lines.append(m['material'] + ' / ' + str(m['quantity']))
    lines.append('REPAIR / COMPLETION')
    for i, r in enumerate(facts['repairs']):
        lines.append(r['repair'] + ' / ' + cues[i])
    return NL.join(lines)

def layout9(facts, cues):
    lines = ['TICKET', 'Unit ' + facts['unit_id'], 'Test results:']
    for t in facts['tests']:
        lines.append('* ' + t['test_name'] + ' -> ' + fmt(t['reading']) + ' (limit ' + fmt(t['limit']) + ')')
    lines.append('Material draw:')
    for m in facts['materials']:
        lines.append('* ' + m['material'] + ' = ' + str(m['quantity']))
    lines.append('Repair disposition:')
    for i, r in enumerate(facts['repairs']):
        lines.append('* ' + r['repair'] + ' => ' + cues[i])
    return NL.join(lines)

LAYOUTS = [layout0, layout1, layout2, layout3, layout4, layout5, layout6, layout7, layout8, layout9]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, default=10)
    args = parser.parse_args()
    rows = []
    for n in range(args.per_task):
        facts, cues = make_facts(args.seed, n)
        text = LAYOUTS[n % len(LAYOUTS)](facts, cues)
        row_id = 'v-t' + str(SAMPLE_NO) + '-' + f'{n:02d}'
        row = {'id': row_id, 'sample_no': SAMPLE_NO, 'input': text, 'facts': facts}
        rows.append(json.dumps(row, separators=(',', ':')))
    sys.stdout.write(NL.join(rows) + NL)

if __name__ == '__main__':
    main()
