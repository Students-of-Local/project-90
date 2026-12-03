#!/usr/bin/env python3
'''Validation cases for s0339 LAN and WAN parameter work orders.'''

import argparse
import hashlib
import json

SAMPLE_NO = 339
NL = chr(10)

SITES = [
    'Northline Freight',
    'Cedar Mill Co',
    'Brightwater Clinic',
    'Pinion Yard',
    'Larkspur Credit Union',
    'Red Mesa School',
    'Oakmont Warehousing',
    'Fieldstone Library',
    'Westbay Transit',
    'Copper Kettle Foods',
    'Elm Street Clinic',
    'Sable Ridge Co',
    'Marigold Bakery',
    'Hollow Brook Co',
    'Quarry Lane Stores',
    'Ivy Court Offices',
]

LAN_NAMES = [
    'Front-Office',
    'Server-Room',
    'Guest-WiFi',
    'Badge-Readers',
    'Camera-Net',
    'Voice-Core',
    'Plant-Floor',
    'Records-Bay',
    'Nurse-Station',
    'Loading-Dock',
    'Kiosk-Zone',
    'Print-Alley',
    'Vault-Admin',
    'Call-Centre',
    'Yard-Cameras',
    'Staff-WiFi',
]

WAN_NAMES = [
    'Core-Link',
    'Branch-Link',
    'Edge-Link',
    'Uplink-A',
    'Uplink-B',
    'Peer-Link',
    'Metro-Link',
]

DEVICES = {
    'router': ['RTR-EDGE-01', 'RTR-EDGE-04', 'RTR-CORE-02', 'RTR-WAN-03'],
    'switch': ['SW-ACC-01', 'SW-ACC-04', 'SW-SRV-02', 'SW-FLR-03'],
    'hub': ['HBX-DOCK', 'HBX-LOBBY', 'HBX-SHOP', 'HBX-YARD'],
    'controller': ['WLC-01', 'WLC-02', 'WLC-03', 'WLC-04'],
    'multiplexer': ['MUX-07', 'MUX-02', 'MUX-11', 'MUX-14'],
}

# kind, role, device_type, hosts. A WAN link host count is forced to 2.
PLANS = [
    [
        ('lan_vlan', 'production', 'switch', 25),
        ('wan_link', 'production', 'router', 2),
        ('lan_vlan', 'test_bench', 'controller', 10),
        ('lan_vlan', 'production', 'hub', 40),
    ],
    [
        ('lan_vlan', 'test_bench', 'multiplexer', 40),
        ('lan_vlan', 'production', 'controller', 180),
        ('wan_link', 'production', 'router', 2),
    ],
    [
        ('lan_vlan', 'production', 'switch', 200),
        ('wan_link', 'production', 'router', 2),
        ('lan_vlan', 'test_bench', 'hub', 8),
    ],
    [
        ('lan_vlan', 'production', 'switch', 180),
        ('lan_vlan', 'production', 'switch', 20),
        ('wan_link', 'production', 'router', 2),
        ('lan_vlan', 'test_bench', 'hub', 8),
    ],
    [
        ('lan_vlan', 'production', 'switch', 20),
        ('wan_link', 'production', 'router', 2),
        ('lan_vlan', 'test_bench', 'controller', 100),
    ],
    [
        ('lan_vlan', 'production', 'multiplexer', 400),
        ('lan_vlan', 'production', 'hub', 6),
        ('wan_link', 'production', 'router', 2),
        ('lan_vlan', 'test_bench', 'switch', 50),
    ],
    [
        ('lan_vlan', 'production', 'switch', 60),
        ('lan_vlan', 'production', 'hub', 6),
        ('wan_link', 'production', 'router', 2),
        ('lan_vlan', 'production', 'multiplexer', 30),
        ('lan_vlan', 'test_bench', 'controller', 15),
    ],
    [
        ('lan_vlan', 'production', 'switch', 5),
        ('lan_vlan', 'production', 'switch', 6),
        ('lan_vlan', 'production', 'switch', 14),
        ('wan_link', 'production', 'router', 2),
        ('lan_vlan', 'test_bench', 'hub', 13),
    ],
    [
        ('wan_link', 'production', 'router', 2),
        ('wan_link', 'production', 'router', 2),
        ('lan_vlan', 'production', 'switch', 30),
        ('lan_vlan', 'test_bench', 'multiplexer', 18),
    ],
    [
        ('lan_vlan', 'production', 'switch', 1500),
        ('wan_link', 'production', 'router', 2),
        ('lan_vlan', 'production', 'switch', 900),
        ('lan_vlan', 'test_bench', 'controller', 1800),
    ],
]

PREFIXES = [24, 22, 24, 23, 24, 21, 20, 24, 24, 20]

BANNERS = [
    'alpha', 'bravo', 'cedar', 'delta', 'ember', 'flint', 'grove', 'hazel',
    'ivory', 'juniper', 'kelp', 'linen', 'maple', 'nimbus', 'onyx', 'pebble',
]

THIRDS = (0, 16, 32, 48, 64, 80, 96, 112, 128, 144, 160, 176, 192, 208, 224, 240)


class Bag:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def take(self):
        raw = hashlib.sha256(f'{self.seed}-{self.n}'.encode()).digest()
        self.n += 1
        return int.from_bytes(raw, 'big')

    def pick(self, seq):
        return seq[self.take() % len(seq)]


def take_unique(bag, pool, used):
    for _ in range(len(pool) * 2):
        cand = bag.pick(pool)
        if cand not in used:
            used.add(cand)
            return cand
    cand = pool[0]
    while cand in used:
        cand = cand + '-X'
    used.add(cand)
    return cand


def kind_cue(kind, i, j):
    slot = (i + j) % 2
    if kind == 'wan_link':
        return ('WAN link', 'point-to-point')[slot]
    return ('user LAN', 'LAN segment')[slot]


def role_cue(role, i):
    if role == 'production':
        return 'production'
    return ('test bench', 'lab test')[i % 2]


def next_vlan(bag, used):
    for _ in range(40):
        cand = 600 + bag.take() % 250
        if cand not in used:
            used.add(cand)
            return cand
    cand = 900 + len(used)
    used.add(cand)
    return cand


def build(bag, i):
    plan = PLANS[i % len(PLANS)]
    prefix = PREFIXES[i % len(PREFIXES)]
    second = 1 + bag.take() % 200
    third = THIRDS[bag.take() % len(THIRDS)]
    base = f'10.{second}.{third}.0'
    site = bag.pick(SITES)
    used_names = set()
    used_devs = set()
    used_vlan = set()
    segments = []
    for kind, role, dtype, hosts in plan:
        pool = WAN_NAMES if kind == 'wan_link' else LAN_NAMES
        segments.append({
            'name': take_unique(bag, pool, used_names),
            'vlan_id': next_vlan(bag, used_vlan),
            'kind': kind,
            'role': role,
            'device': take_unique(bag, DEVICES[dtype], used_devs),
            'device_type': dtype,
            'hosts': 2 if kind == 'wan_link' else hosts,
        })
    return {
        'site': site,
        'base_network': base,
        'base_prefix': prefix,
        'segments': segments,
    }


def view_of(facts, i):
    view = []
    for j, seg in enumerate(facts['segments']):
        view.append({
            'name': seg['name'],
            'vlan_id': seg['vlan_id'],
            'kind_cue': kind_cue(seg['kind'], i, j),
            'role_cue': role_cue(seg['role'], i),
            'device': seg['device'],
            'type_cue': seg['device_type'],
            'hosts': seg['hosts'],
        })
    return view


def type_phrase(view):
    seen = []
    for seg in view:
        word = seg['type_cue']
        if word not in seen:
            seen.append(word)
    if len(seen) == 1:
        return 'the ' + seen[0]
    return 'the ' + ', the '.join(seen[:-1]) + ' and the ' + seen[-1]


def block_line(facts):
    net = facts['base_network']
    prefix = facts['base_prefix']
    return f'{net}/{prefix}'


def ask_line(i, view):
    gear = type_phrase(view)
    asks = [
        f'Ask: configure parameters for installation of the local area network (LAN) and the wide area network (WAN) on {gear}.',
        f'Ask: define parameters for testing of {gear}.',
        f'Ask: configure parameters for installation of {gear}.',
        f'Ask: define parameters for installation of the local area network (LAN) and the wide area network (WAN) using {gear}.',
        f'Ask: configure parameters for testing of the local area network (LAN) and define parameters for testing of the wide area network (WAN) on {gear}.',
        f'Ask: configure and define parameters for installation of {gear} and related networking equipment.',
        f'Ask: configure parameters for installation of the local area network (LAN) and define parameters for installation of the wide area network (WAN) on {gear}.',
        f'Ask: define parameters for testing of {gear} and configure parameters for testing of the wide area network (WAN).',
        f'Ask: configure parameters for installation of the wide area network (WAN) and define parameters for installation of the local area network (LAN) on {gear}.',
        f'Ask: configure parameters for testing of {gear} and define parameters for installation of the wide area network (WAN).',
    ]
    return asks[i % len(asks)]


def banner(i):
    return BANNERS[i % len(BANNERS)]


def _bits(seg):
    return (
        seg['name'], seg['device'], seg['type_cue'], seg['kind_cue'],
        seg['role_cue'], seg['hosts'], seg['vlan_id'],
    )


def t0(facts, i, view):
    lines = [
        f'Closet turn-up {banner(i)}',
        ask_line(i, view),
        'Spare optics stay in the gray bin.',
        'Site',
        facts['site'],
        f'Assignment sheet block {block_line(facts)} for this closet turn-up.',
        'Rows below stay in work-order order.',
    ]
    for seg in view:
        name, device, dtype, kc, rc, hosts, vlan = _bits(seg)
        lines.append(
            f'{name} ended by {device} ({dtype}). It is a {kc} kept for {rc}. Endpoints to serve: {hosts}. VLAN number {vlan}.'
        )
    return NL.join(lines)


def t1(facts, i, view):
    lines = [
        f'Lab test card {banner(i)}',
        ask_line(i, view),
        'The scope sits on the cart beside the rack.',
        f'Bench copy of the assigned block {block_line(facts)}.',
        'The card lists segments in work-order order.',
    ]
    for seg in view:
        name, device, dtype, kc, rc, hosts, vlan = _bits(seg)
        lines.append(
            f'Device {device} is a {dtype} and ends {name}. Classification {kc}. Use {rc}. Host count {hosts}. VLAN number {vlan}.'
        )
    lines.append('Customer name follows.')
    lines.append(facts['site'])
    return NL.join(lines)


def t2(facts, i, view):
    lines = [
        f'Change record {banner(i)}',
        ask_line(i, view),
        'The change window starts after the loading crew leaves.',
        'Office',
        facts['site'],
        'Register order is the work-order order.',
    ]
    for seg in view:
        name, device, dtype, kc, rc, hosts, vlan = _bits(seg)
        lines.append(
            f'{name} has role {rc}, is a {kc}, uses VLAN {vlan}, serves {hosts} endpoints, and is ended by {device} the {dtype}.'
        )
    lines.append(f'Address block copied from the IPAM printout {block_line(facts)} for this change.')
    return NL.join(lines)


def t3(facts, i, view):
    lines = [
        f'Desk note {banner(i)}',
        ask_line(i, view),
        'Reply on the same ticket thread when the sheet is filled in.',
        f'Block on the IP request form is {block_line(facts)}.',
        'Site name',
        facts['site'],
        'The note lists segments in work-order order.',
    ]
    for seg in view:
        name, device, dtype, kc, rc, hosts, vlan = _bits(seg)
        lines.append(
            f'Name {name} / VLAN {vlan} / {kc} / {rc} / {hosts} endpoints / gear {device} ({dtype})'
        )
    return NL.join(lines)


def t4(facts, i, view):
    lines = [
        f'Commissioning checklist {banner(i)}',
        ask_line(i, view),
        'Initials go on the paper copy after the test pass.',
        'Location',
        facts['site'],
        'Checklist order is the work-order order.',
    ]
    for seg in view:
        name, device, dtype, kc, rc, hosts, vlan = _bits(seg)
        lines.append(
            f'[ ] {kc} named {name} on VLAN {vlan}, {rc}, {hosts} hosts, equipment {dtype} hostname {device}'
        )
    lines.append(f'Footer block for the checklist {block_line(facts)}.')
    return NL.join(lines)


def t5(facts, i, view):
    lines = [
        f'Vendor dispatch {banner(i)}',
        ask_line(i, view),
        'The vendor brings a console cable.',
        f'Dispatch site {facts["site"]} with given block {block_line(facts)}.',
        'Dispatch lines follow work-order order.',
    ]
    for seg in view:
        name, device, dtype, kc, rc, hosts, vlan = _bits(seg)
        lines.append(
            f'Hosts {hosts} for VLAN {vlan} on {dtype} {device}. Segment {name} is a {kc} and stays {rc}.'
        )
    return NL.join(lines)


def t6(facts, i, view):
    lines = [
        f'Maintenance window plan {banner(i)}',
        ask_line(i, view),
        'The door code card stays inside the closet.',
        f'The assigned block is recorded as {block_line(facts)} on the IPAM printout for {facts["site"]}.',
        'Paragraph order is the work-order order.',
    ]
    for seg in view:
        name, device, dtype, kc, rc, hosts, vlan = _bits(seg)
        lines.append(
            f'The {dtype} {device} will carry segment {name}. Treat it as a {kc}. Mark it {rc}. It must cover {hosts} endpoints. The VLAN number is {vlan}.'
        )
    return NL.join(lines)


def t7(facts, i, view):
    lines = [
        f'Acceptance test record {banner(i)}',
        ask_line(i, view),
        'Sign the acceptance copy before leaving the room.',
        'Record lines follow work-order order.',
    ]
    for seg in view:
        name, device, dtype, kc, rc, hosts, vlan = _bits(seg)
        lines.append(
            f'endpoint-count={hosts} | vlan-number={vlan} | use={rc} | class={kc} | hostname={device} | gear={dtype} | segment={name}'
        )
    lines.append('Office')
    lines.append(facts['site'])
    lines.append(f'IPAM block on the record {block_line(facts)}.')
    return NL.join(lines)


def t8(facts, i, view):
    lines = [
        f'Parameter worksheet {banner(i)}',
        ask_line(i, view),
        'This worksheet stays with the red binder.',
        'Customer',
        facts['site'],
        'Block',
        block_line(facts),
        'Each stack is one segment, in work-order order.',
    ]
    for seg in view:
        name, device, dtype, kc, rc, hosts, vlan = _bits(seg)
        lines.append('segment')
        lines.append(name)
        lines.append('vlan')
        lines.append(str(vlan))
        lines.append('class')
        lines.append(kc)
        lines.append('use')
        lines.append(rc)
        lines.append('hostname')
        lines.append(device)
        lines.append('gear')
        lines.append(dtype)
        lines.append('endpoints')
        lines.append(str(hosts))
        lines.append(
            f'Read this stack as one segment: {name} on {device} the {dtype}, a {kc} for {rc}, serving {hosts} endpoints at VLAN {vlan}.'
        )
    return NL.join(lines)


def t9(facts, i, view):
    lines = [
        f'Site survey notes {banner(i)}',
        ask_line(i, view),
        'Pencil notes from the walkthrough were copied onto this sheet.',
        'Binder customer',
        facts['site'],
        f'Handwritten block {block_line(facts)}.',
        'Binder order is the work-order order.',
    ]
    for seg in view:
        name, device, dtype, kc, rc, hosts, vlan = _bits(seg)
        lines.append(
            f'On {device} ({dtype}), segment {name} runs as a {kc} for {rc}. Cover {hosts} hosts. VLAN {vlan} is painted on the jack.'
        )
    return NL.join(lines)


TEMPLATES = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]


def render(facts, i):
    return TEMPLATES[i % len(TEMPLATES)](facts, i, view_of(facts, i))


def row_id(seed, i):
    tag = hashlib.sha256(f'{seed}-{8000 + i}'.encode()).hexdigest()[:8]
    return f'v-{tag}-{i:02d}'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    bag = Bag(args.seed)
    for i in range(args.per_task):
        facts = build(bag, i)
        row = {
            'id': row_id(args.seed, i),
            'sample_no': SAMPLE_NO,
            'input': render(facts, i),
            'facts': facts,
        }
        print(json.dumps(row, ensure_ascii=False))


if __name__ == '__main__':
    main()
