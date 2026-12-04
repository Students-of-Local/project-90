import argparse, hashlib, json

CUES = {
    'installed': ['installed', 'new install'],
    'reconfigured': ['reconfigured', 'config change'],
    'removed': ['removed', 'decommissioned'],
    'inspected': ['inspected', 'no change made'],
}
ACTS = ['installed', 'reconfigured', 'removed', 'inspected']
PRE = ['SW-ACC', 'AP-LOBBY', 'RTR-EDGE', 'FW-core', 'sw-dist', 'AP-WH', 'RTR-BR', 'Sw-Lab', 'SW-IDF']
DIST = [('PDU-RACK-07', '10.9.1.7', '15'), ('UPS-MDF-01', '10.9.2.1', '15'), ('CAM-DOCK-03', '10.30.5.3', '310'), ('PRN-HR-02', '10.40.2.12', '410')]
SITES = ['Harbor Point office', 'Elm Street clinic', 'North Annex', 'Granite Falls depot', 'Willow Creek school', 'Pier 4 warehouse']
TECHS = ['R. Okafor', 'M. Lindqvist', 'T. Baptiste', 'S. Varga', 'J. Moreau']
NOTES = ['patch cables relabelled', 'rack photo taken', 'uplink light levels checked', 'port descriptions refreshed', 'spare optics returned to stock', 'no alarms during the window']


def mk(seed, i):
    def R(k, m):
        return int(hashlib.sha256(f'{seed}-{i}-{k}'.encode()).hexdigest(), 16) % m
    ticket = ['CHG', 'CHG', 'CR', 'RFC'][R('tp', 4)] + '-' + str(1000 + R('t', 9000))
    rev = 2 + R('r', 40)
    if R('rb', 6) == 0:
        rev = 1000 + R('rc', 400)
    revs = f'{rev:,}' if rev >= 1000 and R('rf', 2) else str(rev)
    nd = 1 + R('n', 6)
    devs = []
    for j in range(nd):
        host = PRE[R(f'p{j}', len(PRE))] + '-' + f'{R(f"h{j}", 9) + 1 + 10 * (j % 5):02d}'
        a = ACTS[R(f'a{j}', 4)]
        if j == 0 and i % 2 == 0:
            a = ACTS[(i // 2 + seed) % 4]
        ip = f'10.{R(f"x{j}", 200) + 1}.{R(f"y{j}", 250)}.{R(f"z{j}", 240) + 1}'
        vl = str(R(f'v{j}', 990) + 10)
        ip2 = ip.rsplit('.', 1)[0] + '.' + str((int(ip.rsplit('.', 1)[1]) + 7) % 240 + 1)
        vl2 = str((int(vl) + 10 * (1 + R(f'w{j}', 5))) % 4000 + 2)
        d = dict(hostname=host, action=a, as_built_ip=ip, as_built_vlan=vl, documented_ip=ip, documented_vlan=vl)
        if a == 'installed':
            d['documented_ip'] = d['documented_vlan'] = 'none'
        elif a == 'removed':
            d['as_built_ip'] = d['as_built_vlan'] = 'none'
        elif a == 'reconfigured':
            c = R(f'c{j}', 5)
            if c in (0, 2):
                d['documented_ip'] = ip2
            if c in (1, 2, 3):
                d['documented_vlan'] = vl2
        else:
            if R(f'd{j}', 6) == 0:
                d['documented_vlan'] = vl2
        d['cue'] = CUES[a][R(f'q{j}', 2)]
        devs.append(d)
    site = SITES[R('s', len(SITES))]
    tech = TECHS[R('te', len(TECHS))]
    lay = (i + seed) % 3
    swap = R('sw', 2)
    ipl = ['IP', 'address', 'mgmt IP'][R('il', 3)]
    vll = ['VLAN', 'vlan id', 'VLAN'][R('vl', 3)]
    revl = ['revision', 'rev', 'revision'][R('rl', 3)]
    ds = [DIST[(R('ds', 4) + k) % 4] for k in range(1 + R('dn', 2))]
    mo = 1 + R('mo', 9)
    L = []
    if lay == 0:
        L.append(f'{ticket} documentation close-out, {site}. Technician {tech}.')
        L.append(f'Documentation set is currently at {revl} {revs}.')
        L.append('')
        L.append('REGISTER EXTRACT')
        cols = [ipl, vll] if not swap else [vll, ipl]
        L.append(f'host | {cols[0]} | {cols[1]} | owner | last verified')
        rows = []
        for k, d in enumerate(devs):
            if d['documented_ip'] == 'none':
                vals = ['none', 'none']
                rest = '- | no register row'
            else:
                vals = [d['documented_ip'], d['documented_vlan']]
                rest = f'netops | 2024-0{mo}-{1 + R(f"dd{k}", 27):02d}'
            if swap:
                vals.reverse()
            rows.append(f'{d["hostname"]} | {vals[0]} | {vals[1]} | {rest}')
        for h, p, v in ds:
            vals = [p, v] if not swap else [v, p]
            rows.append(f'{h} | {vals[0]} | {vals[1]} | facilities | 2024-0{mo}-11')
        k = R('ro', len(rows))
        rows = rows[k:] + rows[:k]
        L += rows
        L.append('')
        L.append('FIELD WORK LOG')
        L.append(f'host | action | as-built {ipl} | as-built {vll} | note')
        for k, d in enumerate(devs):
            L.append(f'{d["hostname"]} | {d["cue"]} | {d["as_built_ip"]} | {d["as_built_vlan"]} | {NOTES[R(f"nt{k}", 6)]}')
    elif lay == 1:
        first = R('fi', 2)
        s = f'{tech} closed out {ticket} at {site}. ' if first else f'At {site}, {tech} closed out ticket {ticket}. '
        s += f'The documentation set stands at {revl} {revs}. '
        L.append(s)
        for k, d in enumerate(devs):
            if d['documented_ip'] == 'none':
                reg = f'the register has no row for it (documented {ipl} none, {vll} none)'
            else:
                reg = f'the register lists {ipl} {d["documented_ip"]} and {vll} {d["documented_vlan"]}'
            if d['as_built_ip'] == 'none':
                ab = f'as-built {ipl} none and {vll} none'
            else:
                ab = f'as-built {ipl} {d["as_built_ip"]} on {vll} {d["as_built_vlan"]}'
            if R(f'o{k}', 2):
                L.append(f'{d["hostname"]} is marked as {d["cue"]} in the log, {ab}; {reg}.')
            else:
                L.append(f'For {d["hostname"]} the log says {d["cue"]} ({ab}), while {reg}.')
        h, p, v = ds[0]
        L.append(f'Unrelated rows such as {h} ({p}, {vll} {v}) were not touched; {NOTES[R("nn", 6)]}.')
        L = [' '.join(L)]
    else:
        L.append('== TICKET ==')
        L.append(f'{ticket} | site: {site} | status: closed | tech: {tech}')
        L.append(f'Documentation {revl}: {revs} (before this change)')
        L.append('')
        L.append('== REGISTER EXPORT ==')
        for k, d in enumerate(devs):
            if d['documented_ip'] == 'none':
                L.append(f'host={d["hostname"]}; {ipl.lower()}=none; {vll.lower()}=none; row missing')
            else:
                pr = [f'{ipl.lower()}={d["documented_ip"]}', f'{vll.lower()}={d["documented_vlan"]}']
                if swap:
                    pr.reverse()
                L.append(f'host={d["hostname"]}; ' + '; '.join(pr) + '; status=active')
        for h, p, v in ds:
            L.append(f'host={h}; {ipl.lower()}={p}; {vll.lower()}={v}; status=active')
        L.append('')
        L.append('== FIELD NOTES ==')
        for k, d in enumerate(devs):
            t = f'{8 + k:02d}:{R(f"tm{k}", 6)}0'
            L.append(f'[{t}] {d["hostname"]} -> {d["cue"]}; {ipl.lower()} {d["as_built_ip"]}; {vll.lower()} {d["as_built_vlan"]}; {NOTES[R(f"nt{k}", 6)]}')
    text = '\n'.join(L)
    for d in devs:
        d.pop('cue')
    facts = dict(change_ticket=ticket, current_revision=rev, devices=devs)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        text, facts = mk(a.seed, i)
        key = ' '.join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        print(json.dumps({'id': f'd-s{a.seed}-t346-{i:02d}', 'sample_no': 346, 'input': text, 'facts': facts}))


main()
