"""Answer key for s0339: subnet plan and device profiles from a work order."""
from __future__ import annotations

import math
from fractions import Fraction

BLOCKS = [4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096]

PROFILES = {
    'hub': 'passive_repeat',
    'switch': 'vlan_trunk',
    'controller': 'controller_adopt',
    'multiplexer': 'channel_map',
}


def _profile(device_type, scope):
    if device_type == 'router':
        return 'wan_uplink' if scope == 'wan' else 'inter_vlan_routing'
    return PROFILES[device_type]


def answer(facts):
    segs = facts['segments']
    blocks = []
    for s in segs:
        g = Fraction(str(s['growth_percent']))
        grown = Fraction(int(s['hosts'])) * (100 + g) / 100
        need = math.ceil(grown) + 1
        block = BLOCKS[-1]
        for b in BLOCKS:
            if b - 2 >= need:
                block = b
                break
        blocks.append(block)
    order = sorted(range(len(segs)), key=lambda i: (-blocks[i], i))
    offsets = [0] * len(segs)
    cur = 0
    for i in order:
        offsets[i] = cur
        cur += blocks[i]
    out_segs = []
    for i, s in enumerate(segs):
        block = blocks[i]
        o3 = offsets[i] // 256
        o4 = offsets[i] - 256 * o3
        out_segs.append({
            'name': s['name'],
            'vlan_id': int(s['vlan_id']),
            'prefix_length': 32 - (block.bit_length() - 1),
            'usable_hosts': block - 2,
            'network_octet2': int(facts['pool_octet2']),
            'network_octet3': o3,
            'network_octet4': o4,
            'gateway_octet4': o4 + 1,
        })
    out_devs = []
    for d in facts['devices']:
        out_devs.append({
            'hostname': d['hostname'],
            'profile': _profile(d['device_type'], d['scope']),
            'step': 'apply_config' if d['mode'] == 'install' else 'run_tests',
            'spare_ports': int(d['ports_total']) - int(d['ports_used']),
        })
    return {'segments': out_segs, 'devices': out_devs}
