import argparse
import hashlib
import json

def digest(seed, n, tag):
    return hashlib.sha256((seed + '|' + str(n) + '|' + tag).encode()).digest()

def pick(d, values):
    return values[d[0] % len(values)]

sites = ['Alder Point Depot', 'Bracken Yard', 'Cedar Hollow Annex', 'Dunlin Freight Hub', 'Elm Street Relay', 'Fenwick Data Shed', 'Granite Row Office', 'Harbor Lane Clinic', 'Ivy Creek Warehouse', 'Juniper Field Station', 'Kestrel Mill', 'Larchmont Depot', 'Mossgate Terminal', 'North Quarry Office', 'Orchard View Lab', 'Pinehurst Annex', 'Quarry Bend Depot', 'Rookery Yard', 'Sable Creek Office', 'Tarn Hill Station']
segments = ['Core-A', 'Edge-2', 'Spine-B', 'Access-7', 'Uplink-C', 'Floor-3', 'Ring-D', 'Branch-9', 'Trunk-E', 'Lab-4', 'Yard-6', 'Mezz-8']
host_choices = [1, 7, 12, 24, 33, 36, 48, 60, 64, 72, 96, 120, 128, 150, 200, 254]
vlan_choices = [1, 7, 10, 20, 30, 42, 77, 100, 200, 300, 400, 500, 999, 1000, 2000, 4094]
install_cues = ['new installation', 'install and configure', 'installation']
test_cues = ['acceptance testing', 'test and verify', 'testing']
purpose_values = ['installation', 'testing']
device_values = ['router', 'switch', 'hub', 'controller', 'multiplexer']
scope_values = ['LAN', 'WAN']

templates = [
'''WORK ORDER {wo}
Site: {site}
Job scope: {purpose_phrase}
Segment schedule
Segment | Equipment | Link | Hosts | VLAN
{segment} | {device} | {scope} | {hosts} | {vlan}''',
'''Service dispatch sheet {wo}
Customer/site: {site}
Work type: {purpose_phrase}
Line item: {segment}; {device}; {scope}; host count {hosts}; VLAN {vlan}''',
'''INSTALLATION PACKET {wo}
Location: {site}
Objective: {purpose_phrase}
Schedule cell A1 segment {segment}
Equipment class: {device}
Network span: {scope}
Addressable hosts: {hosts}
VLAN assignment: {vlan}''',
'''Field test record {wo}
Site name: {site}
Activity: {purpose_phrase}
Register row: {segment} / {device} / {scope} / {hosts} hosts / VLAN {vlan}''',
'''Project schedule {wo}
Project site: {site}
Task: {purpose_phrase}
Row {segment}: {device}, {scope}, {hosts} hosts, VLAN {vlan}''',
'''Network build ticket {wo}
Account site: {site}
Requested work: {purpose_phrase}
Segment table (name, type, span, hosts, vlan)
{segment}, {device}, {scope}, {hosts}, {vlan}''',
'''Acceptance packet {wo}
Facility: {site}
Purpose line: {purpose_phrase}
Item {segment} -- {device} -- {scope} -- {hosts} hosts -- VLAN {vlan}''',
'''Work order {wo}
Site as written: {site}
Scope note: {purpose_phrase}
Segment {segment}
  device: {device}
  link: {scope}
  hosts_required: {hosts}
  vlan_id: {vlan}''',
'''Dispatch packet {wo}
Site: {site}
Job class: {purpose_phrase}
Line 1: {segment}, {device}, {scope}, {hosts} hosts, VLAN {vlan}''',
'''Site work packet {wo}
Customer: {site}
Work order purpose: {purpose_phrase}
Table row {segment} | {device} | {scope} | {hosts} | {vlan}'''
]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, default=10)
    args = parser.parse_args()
    n = args.per_task
    for i in range(n):
        d_site = digest(args.seed, i, 'site')
        d_seg = digest(args.seed, i, 'seg')
        d_host = digest(args.seed, i, 'host')
        d_vlan = digest(args.seed, i, 'vlan')
        d_purpose = digest(args.seed, i, 'purpose')
        d_wo = digest(args.seed, i, 'wo')
        site = pick(d_site, sites) + ' ' + str(100 + i)
        segment = pick(d_seg, segments) + '-' + str(i + 1)
        hosts = pick(d_host, host_choices)
        vlan = pick(d_vlan, vlan_choices)
        purpose = purpose_values[i % 2]
        device = device_values[i % 5]
        scope = scope_values[i % 2]
        if purpose == 'installation':
            purpose_phrase = install_cues[d_purpose[0] % len(install_cues)]
        else:
            purpose_phrase = test_cues[d_purpose[0] % len(test_cues)]
        wo = str(4000 + d_wo[0] % 5000)
        tpl = templates[i % len(templates)]
        text = tpl.format(wo=wo, site=site, purpose_phrase=purpose_phrase, segment=segment, device=device, scope=scope, hosts=hosts, vlan=vlan)
        facts = {'site': site, 'purpose': purpose, 'segments': [{'segment_name': segment, 'device_type': device, 'link_scope': scope, 'hosts_required': hosts, 'vlan_id': vlan}]}
        row = {'id': 'v-339-' + str(i).zfill(2), 'sample_no': 339, 'input': text, 'facts': facts}
        print(json.dumps(row, ensure_ascii=False, separators=(',', ':')))

if __name__ == '__main__':
    main()
