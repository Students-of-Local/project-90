import argparse
import hashlib
import json

NL = chr(10)

def digest(seed, n, i, salt=''):
    return hashlib.sha256((seed + '-' + str(n) + '-' + str(i) + '-' + salt).encode()).digest()

def cue(action, k):
    table = {'installed': ['installed', 'new install'], 'reconfigured': ['reconfigured', 'config change'], 'removed': ['removed', 'decommissioned'], 'inspected': ['inspected', 'no change made']}
    return table[action][k % 2]

def r1(i, f, d):
    t = f['change_ticket']
    r = f['current_revision']
    lines = ['NETWORK CHANGE PACKET', 'Ticket ' + t + ' | Documentation set revision ' + str(r), 'FIELD WORK LOG (in order)']
    for k, dev in enumerate(f['devices']):
        lines.append(dev['hostname'] + ': ' + cue(dev['action'], k) + '; as-built IP ' + dev['as_built_ip'] + '; as-built VLAN ' + dev['as_built_vlan'] + '.')
    lines.append('EXISTING DOCUMENTATION REGISTER')
    for dev in f['devices']:
        lines.append(dev['hostname'] + ' | documented IP ' + dev['documented_ip'] + ' | documented VLAN ' + dev['documented_vlan'])
    return NL.join(lines)

def r2(i, f, d):
    t = f['change_ticket']
    r = f['current_revision']
    lines = ['WORK ORDER PACKET', 'Change ticket number: ' + t, 'Current documentation revision: ' + str(r), 'Technician notes, in log order:']
    for k, dev in enumerate(f['devices']):
        lines.append('- ' + dev['hostname'] + ': ' + cue(dev['action'], k + 1) + '; as-built address ' + dev['as_built_ip'] + ', VLAN ' + dev['as_built_vlan'] + '.')
    lines.append('Documentation register extract:')
    for dev in f['devices']:
        lines.append(dev['hostname'] + ' has register entry IP ' + dev['documented_ip'] + ' and VLAN ' + dev['documented_vlan'] + '.')
    return NL.join(lines)

def r3(i, f, d):
    t = f['change_ticket']
    r = f['current_revision']
    lines = ['CHANGE MANAGEMENT RECORD', 'Ticket: ' + t, 'Documentation set rev: ' + str(r), 'Activity log']
    for k, dev in enumerate(f['devices']):
        lines.append(dev['hostname'] + ' -- ' + cue(dev['action'], k) + ' -- as-built ' + dev['as_built_ip'] + ' / ' + dev['as_built_vlan'])
    lines.append('Baseline documentation')
    for dev in f['devices']:
        lines.append(dev['hostname'] + ' -- documented ' + dev['documented_ip'] + ' / ' + dev['documented_vlan'])
    return NL.join(lines)

def r4(i, f, d):
    t = f['change_ticket']
    r = f['current_revision']
    lines = ['FIELD MEMORANDUM', 'To: Network Documentation', 'Re: change ticket ' + t, 'The documentation set is at revision ' + str(r) + '.', 'The crew log reads:']
    for k, dev in enumerate(f['devices']):
        lines.append('Log entry for ' + dev['hostname'] + ': ' + cue(dev['action'], k) + '; as-built IP ' + dev['as_built_ip'] + '; as-built VLAN ' + dev['as_built_vlan'] + '.')
    lines.append('The existing documentation register currently shows:')
    for dev in f['devices']:
        lines.append(dev['hostname'] + ' with documented IP ' + dev['documented_ip'] + ' and documented VLAN ' + dev['documented_vlan'] + '.')
    return NL.join(lines)

def r5(i, f, d):
    t = f['change_ticket']
    r = f['current_revision']
    lines = ['SERVICE REPORT', 'Ticket ' + t + ' / documentation revision ' + str(r), 'Device | Work performed | As-built IP | As-built VLAN']
    for k, dev in enumerate(f['devices']):
        lines.append(dev['hostname'] + ' | ' + cue(dev['action'], k) + ' | ' + dev['as_built_ip'] + ' | ' + dev['as_built_vlan'])
    lines.append('Register | Device | Documented IP | Documented VLAN')
    for dev in f['devices']:
        lines.append('row | ' + dev['hostname'] + ' | ' + dev['documented_ip'] + ' | ' + dev['documented_vlan'])
    return NL.join(lines)

def r6(i, f, d):
    t = f['change_ticket']
    r = f['current_revision']
    lines = ['INSTALLATION AND CHANGE LOG', 'Control ticket: ' + t, 'Documentation revision: ' + str(r), 'Entries:']
    for k, dev in enumerate(f['devices']):
        lines.append('* ' + dev['hostname'] + ' - ' + cue(dev['action'], k + 1) + ' - as-built ' + dev['as_built_ip'] + ' / ' + dev['as_built_vlan'])
    lines.append('Documentation baseline:')
    for dev in f['devices']:
        lines.append('* ' + dev['hostname'] + ' - documented ' + dev['documented_ip'] + ' / ' + dev['documented_vlan'])
    return NL.join(lines)

def r7(i, f, d):
    t = f['change_ticket']
    r = f['current_revision']
    lines = ['NETWORK WORK PACKET', 'Change control reference: ' + t, 'Documentation set revision: ' + str(r), 'Work log entries']
    for k, dev in enumerate(f['devices']):
        lines.append(dev['hostname'] + ' - ' + cue(dev['action'], k) + ' - as-built IP ' + dev['as_built_ip'] + ', VLAN ' + dev['as_built_vlan'])
    lines.append('Current documentation')
    for dev in f['devices']:
        lines.append(dev['hostname'] + ' - documented IP ' + dev['documented_ip'] + ', VLAN ' + dev['documented_vlan'])
    return NL.join(lines)

def r8(i, f, d):
    t = f['change_ticket']
    r = f['current_revision']
    lines = ['NETWORK OPERATIONS NOTE', 'Ticket ' + t, 'Revision ' + str(r), 'Field log:']
    for k, dev in enumerate(f['devices']):
        lines.append(dev['hostname'] + ': ' + cue(dev['action'], k + 1) + '; as-built ' + dev['as_built_ip'] + ' / ' + dev['as_built_vlan'])
    lines.append('Documentation register:')
    for dev in f['devices']:
        lines.append(dev['hostname'] + ': documented ' + dev['documented_ip'] + ' / ' + dev['documented_vlan'])
    return NL.join(lines)

def r9(i, f, d):
    t = f['change_ticket']
    r = f['current_revision']
    lines = ['CHANGE TICKET ' + t, 'DOC SET REV ' + str(r), 'FIELD LOG']
    for k, dev in enumerate(f['devices']):
        lines.append(dev['hostname'] + ' :: ' + cue(dev['action'], k) + ' :: as-built ' + dev['as_built_ip'] + ' :: vlan ' + dev['as_built_vlan'])
    lines.append('DOC REGISTER')
    for dev in f['devices']:
        lines.append(dev['hostname'] + ' :: documented ' + dev['documented_ip'] + ' :: vlan ' + dev['documented_vlan'])
    return NL.join(lines)

def r10(i, f, d):
    t = f['change_ticket']
    r = f['current_revision']
    lines = ['SERVICE TICKET ' + t, 'Documentation set revision ' + str(r), 'Work performed, in log order:']
    for k, dev in enumerate(f['devices']):
        lines.append('Log: ' + dev['hostname'] + ' - ' + cue(dev['action'], k) + '; as-built IP ' + dev['as_built_ip'] + '; as-built VLAN ' + dev['as_built_vlan'] + '.')
    lines.append('Documentation on file:')
    for dev in f['devices']:
        lines.append(dev['hostname'] + ' has documented IP ' + dev['documented_ip'] + ' and documented VLAN ' + dev['documented_vlan'] + '.')
    return NL.join(lines)

RENDERERS = [r1, r2, r3, r4, r5, r6, r7, r8, r9, r10]

def render(i, f, d):
    return RENDERERS[i % len(RENDERERS)](i, f, d)

def make_row(seed, n, i):
    d = digest(seed, n, i, 'row')
    ticket = 'CHG-' + str(1000 + int.from_bytes(d[0:2], 'big') % 9000)
    rev = 1 + int.from_bytes(d[2:4], 'big') % 40
    count = 1 + d[4] % 3
    prefixes = ['SW-ACC', 'AP-LOBBY', 'RTR-EDGE', 'FW-CORE', 'SW-DIST', 'AP-HALL', 'SW-SEC', 'AP-MEET']
    actions = ['installed', 'reconfigured', 'removed', 'inspected']
    devices = []
    for j in range(count):
        dd = digest(seed, n, i, 'dev' + str(j))
        if j == 0:
            action = actions[i % 4]
        else:
            action = actions[(i + j) % 4]
        prefix = prefixes[(i * 3 + j) % len(prefixes)]
        host = prefix + '-' + str(10 + int.from_bytes(dd[0:2], 'big') % 89)
        if any(x['hostname'] == host for x in devices):
            host = host + '-' + str(j + 1)
        if action == 'removed':
            as_ip = 'none'
            as_vlan = 'none'
        else:
            as_ip = '10.' + str(20 + dd[2] % 10) + '.' + str(dd[3] % 20) + '.' + str(1 + dd[4] % 200)
            as_vlan = str(10 + dd[5] % 200)
        if action == 'installed':
            doc_ip = 'none'
            doc_vlan = 'none'
        elif action == 'removed':
            doc_ip = '10.' + str(20 + dd[6] % 10) + '.' + str(dd[7] % 20) + '.' + str(1 + dd[8] % 200)
            doc_vlan = str(10 + dd[9] % 200)
        elif action == 'reconfigured':
            doc_ip = '10.' + str(20 + dd[6] % 10) + '.' + str(dd[7] % 20) + '.' + str(1 + dd[8] % 200)
            doc_vlan = str(10 + dd[9] % 200)
            if doc_ip == as_ip:
                doc_ip = '172.16.' + str(dd[10] % 10) + '.' + str(1 + dd[11] % 200)
            if doc_vlan == as_vlan:
                doc_vlan = str(10 + (dd[12] % 200 + 1) % 200)
        else:
            doc_ip = as_ip
            doc_vlan = as_vlan
        devices.append({'hostname': host, 'action': action, 'as_built_ip': as_ip, 'as_built_vlan': as_vlan, 'documented_ip': doc_ip, 'documented_vlan': doc_vlan})
    facts = {'change_ticket': ticket, 'current_revision': rev, 'devices': devices}
    text = render(i, facts, d)
    return {'id': 'v-346-' + str(i).zfill(2), 'sample_no': 346, 'input': text, 'facts': facts}

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--seed', required=True)
    p.add_argument('--per-task', type=int, default=10)
    a = p.parse_args()
    for i in range(a.per_task):
        row = make_row(a.seed, a.per_task, i)
        print(json.dumps(row))

main()
