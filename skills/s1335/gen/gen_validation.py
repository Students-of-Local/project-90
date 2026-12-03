import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1335
SITES = ['Harbor Supply Co', 'Northgate Library', 'Cedar Ridge Clinic', 'Lakeside Hotel', 'Municipal Annex', 'Westfield School', 'Orchard Business Park', 'Summit Fitness Center', 'Riverbend Museum', 'Pinecrest Offices', 'Eastport Terminal', 'Maple Grove Church']
EQUIP = ['Projector PJ-220', 'Display Screen DS-14', 'Conference Speaker CS-8', 'Wireless Mic WM-3', 'Control Panel CP-9', 'Video Wall VW-6', 'Audio Mixer AM-12', 'Camera CAM-4', 'Laptop Cart LC-2', 'Sound Bar SB-5']
PARAMS = ['Lamp hours', 'Audio level', 'Signal strength', 'Voltage', 'Temperature', 'Humidity', 'Frame rate', 'Latency', 'Battery level', 'Network speed']
UNITS = ['h', 'dB', 'dBm', 'V', 'C', '%', 'fps', 'ms', '%', 'Mbps']
ACTIONS = ['Cleaned air filter', 'Replaced lamp cooling fan', 'Tightened cable connectors', 'Updated firmware', 'Adjusted focus ring', 'Replaced HDMI cable', 'Calibrated color settings', 'Cleaned lens', 'Re-seated input card', 'Replaced remote batteries', 'Checked grounding', 'Aligned speaker grille']
SERVICES = ['installation', 'repair', 'maintenance', 'test']
CUES = {'installation': ['installed', 'installation'], 'repair': ['repaired', 'repair'], 'maintenance': ['serviced', 'maintenance'], 'test': ['tested', 'test only']}
RESULTS = ['pass', 'fail']
RCUES = {'pass': ['passed', 'pass'], 'fail': ['failed', 'fail']}
NL = chr(10)

def h(seed, i, salt):
    return hashlib.sha256(f'{seed}-{i}-{salt}'.encode()).digest()

def fmt_num(v):
    if isinstance(v, int):
        return str(v)
    if v == int(v):
        return str(int(v))
    return str(v)

def make_readings(d):
    n = 1 + d[2] % 3
    out = []
    for k in range(n):
        p = PARAMS[(d[3+k] + k*2) % len(PARAMS)]
        base = d[10+k]
        if base % 5 == 0:
            val = -(base % 20 + 1)
        else:
            val = (base % 2000) / 10.0
            if val == int(val):
                val = int(val)
        u = UNITS[(d[11+k] + k) % len(UNITS)]
        out.append({'parameter': p, 'value': val, 'unit': u})
    return out

def make_items(d):
    n = 1 + d[4] % 3
    out = []
    for k in range(n):
        out.append(ACTIONS[(d[20+k] + k) % len(ACTIONS)])
    return out

def t0(f, sp, rp):
    L = ['WORK ORDER PACKET', 'Work order: '+f['work_order_id'], 'Site: '+f['site'], 'Equipment: '+f['equipment'], 'Service: '+sp, 'Result: '+rp, 'Readings', 'Parameter | Value | Unit']
    for r in f['readings']:
        L.append(r['parameter']+' | '+fmt_num(r['value'])+' | '+r['unit'])
    L.append('Actions taken')
    for a in f['maintenance_items']:
        L.append('- '+a)
    return NL.join(L)

def t1(f, sp, rp):
    L = ['FIELD SERVICE REPORT', 'Order '+f['work_order_id']+' for '+f['site'], 'Asset: '+f['equipment'], 'Work category: '+sp, 'Outcome: '+rp, 'Measurement schedule', 'Parameter / Value / Unit']
    for r in f['readings']:
        L.append(r['parameter']+' / '+fmt_num(r['value'])+' / '+r['unit'])
    L.append('Actions')
    for k,a in enumerate(f['maintenance_items'],1):
        L.append(str(k)+'. '+a)
    return NL.join(L)

def t2(f, sp, rp):
    L = ['JOB TICKET', 'Ticket '+f['work_order_id'], 'Location '+f['site'], 'Unit '+f['equipment'], 'Activity '+sp, 'Disposition '+rp, 'Instrument log']
    for r in f['readings']:
        L.append(r['parameter']+': '+fmt_num(r['value'])+' '+r['unit'])
    L.append('Work notes')
    for a in f['maintenance_items']:
        L.append('* '+a)
    return NL.join(L)

def t3(f, sp, rp):
    rs = []
    for r in f['readings']:
        rs.append(r['parameter']+' '+fmt_num(r['value'])+' '+r['unit'])
    row = f['work_order_id']+' | '+f['site']+' | '+f['equipment']+' | '+sp+' | '+rp+' | '+'; '.join(rs)+' | '+' / '.join(f['maintenance_items'])
    return 'SERVICE REGISTER'+NL+'WO | Site | Equipment | Service | Result | Readings | Actions'+NL+row

def t4(f, sp, rp):
    L = ['DELIVERY AND SERVICE LOG', 'Date block: '+f['work_order_id'], 'Consignee: '+f['site'], 'Item: '+f['equipment'], 'Service note: '+sp, 'Test note: '+rp, 'Readings recorded']
    for r in f['readings']:
        L.append(r['parameter']+' = '+fmt_num(r['value'])+' '+r['unit'])
    L.append('Action notes')
    for a in f['maintenance_items']:
        L.append('> '+a)
    return NL.join(L)

def t5(f, sp, rp):
    L = ['TEST REPORT', 'Report for '+f['work_order_id']+' at '+f['site'], 'Device under test: '+f['equipment'], 'Test scope: '+sp, 'Outcome: '+rp, 'Measured values', 'Parameter :: Value :: Unit']
    for r in f['readings']:
        L.append(r['parameter']+' :: '+fmt_num(r['value'])+' :: '+r['unit'])
    L.append('Actions completed')
    for a in f['maintenance_items']:
        L.append('- '+a)
    return NL.join(L)

def t6(f, sp, rp):
    L = ['WORK ORDER', 'ID '+f['work_order_id'], 'Facility '+f['site'], 'Equipment '+f['equipment'], 'Scope '+sp, 'Status '+rp, 'Scope measurements']
    for r in f['readings']:
        L.append(r['parameter']+' -> '+fmt_num(r['value'])+' '+r['unit'])
    L.append('Labor actions')
    for a in f['maintenance_items']:
        L.append(a)
    return NL.join(L)

def t7(f, sp, rp):
    L = ['SERVICE RECORD', 'Equipment: '+f['equipment'], 'Work order: '+f['work_order_id'], 'Site: '+f['site'], 'Category: '+sp, 'Test result: '+rp, 'Readings']
    for r in f['readings']:
        L.append(r['parameter']+': '+fmt_num(r['value'])+' '+r['unit'])
    L.append('Actions performed')
    for a in f['maintenance_items']:
        L.append('; '+a)
    return NL.join(L)

def t8(f, sp, rp):
    L = ['SERVICE REPORT', 'Header: '+f['work_order_id']+' / '+f['site']+' / '+f['equipment'], 'Service type: '+sp, 'Test outcome: '+rp, 'Reading table', 'Parameter  Value  Unit']
    for r in f['readings']:
        L.append(r['parameter']+'  '+fmt_num(r['value'])+'  '+r['unit'])
    L.append('Action list')
    for a in f['maintenance_items']:
        L.append('['+a+']')
    return NL.join(L)

def t9(f, sp, rp):
    L = ['JOB PACKET', 'Cover sheet for '+f['work_order_id'], 'Site name: '+f['site'], 'Equipment name: '+f['equipment'], 'Service performed: '+sp, 'Test result: '+rp, 'Continuation: readings']
    for r in f['readings']:
        L.append(r['parameter']+' / '+fmt_num(r['value'])+' '+r['unit'])
    L.append('Continuation: actions')
    for a in f['maintenance_items']:
        L.append('- '+a)
    return NL.join(L)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    n = args.per_task
    templates = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]
    for i in range(n):
        d = h(seed, i, 'row')
        st = SERVICES[(i + d[0]) % 4]
        tr = RESULTS[(i + d[1]) % 2]
        sp = CUES[st][d[5] % len(CUES[st])]
        rp = RCUES[tr][d[6] % 2]
        wo = 'WO-'+str(40000 + i*37 + d[9] % 30)
        site = SITES[d[7] % len(SITES)]
        equip = EQUIP[d[8] % len(EQUIP)]
        readings = make_readings(d)
        items = make_items(d)
        facts = {'work_order_id': wo, 'site': site, 'equipment': equip, 'service_type': st, 'test_result': tr, 'readings': readings, 'maintenance_items': items}
        inp = templates[i % len(templates)](facts, sp, rp)
        rid = 'v-'+f'{i:02d}'+'-'+d.hex()[:6]
        row = {'id': rid, 'sample_no': SAMPLE_NO, 'input': inp, 'facts': facts}
        sys.stdout.write(json.dumps(row, ensure_ascii=False, separators=(',', ':'))+chr(10))

if __name__ == '__main__':
    main()
