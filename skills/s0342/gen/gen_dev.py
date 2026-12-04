import argparse
import hashlib
import json
import sys

NL = chr(10)

KINDS = ['firewall', 'endpoint_security', 'vpn_client', 'monitoring_agent']
KIND_CUES = {
    'firewall': ['firewall', 'packet filter', 'next-gen firewall'],
    'endpoint_security': ['endpoint protection', 'antivirus', 'EDR agent'],
    'vpn_client': ['VPN client', 'remote access client'],
    'monitoring_agent': ['monitoring agent', 'SNMP agent', 'network monitor'],
}
REBOOT_CUES = {
    'windows_only': ['restart required on Windows hosts', 'reboot Windows hosts after install'],
    'none': ['no restart needed', 'no reboot required'],
}
OS_LIST = ['windows_11', 'windows_server_2022', 'ubuntu_22', 'rhel_9', 'macos_14']
OS_CUES = {
    'windows_11': ['Windows 11', 'Win 11 Pro'],
    'windows_server_2022': ['Windows Server 2022', 'WS2022'],
    'ubuntu_22': ['Ubuntu 22.04', 'Ubuntu 22.04 LTS'],
    'rhel_9': ['RHEL 9', 'Red Hat Enterprise Linux 9'],
    'macos_14': ['macOS 14', 'macOS Sonoma'],
}
PROTO_CUES = {'tcp': ['tcp', 'TCP'], 'udp': ['udp', 'UDP']}
DIR_CUES = {'inbound': ['inbound', 'incoming'], 'outbound': ['outbound', 'egress']}
NEC_CUES = {'required': ['required', 'mandatory'], 'optional': ['optional', 'only if feature enabled']}

PRE = {
    'firewall': ['Bastion', 'Gatehouse', 'Ironwall', 'Kestrel', 'Palisade', 'Redoubt'],
    'endpoint_security': ['Sentrix', 'Harbor', 'Corvid', 'Tessel', 'Aegis'],
    'vpn_client': ['Tunnelo', 'Skylane', 'Meridian', 'Orbitly', 'Wayfind'],
    'monitoring_agent': ['Lanwatch', 'Netpulse', 'Probewise', 'Meshview', 'Packetlog'],
}
SUF = {
    'firewall': ['Edge Firewall', 'Perimeter Firewall', 'Packet Guard', 'Filter Suite'],
    'endpoint_security': ['Shield', 'Defender', 'Sentinel', 'Protect'],
    'vpn_client': ['Connect', 'Link', 'Access Portal', 'Tunnel'],
    'monitoring_agent': ['Agent', 'Collector', 'Probe', 'Watch'],
}
SITES = ['hsc', 'north', 'dal', 'reno', 'oak', 'pine', 'lab', 'mdc']
ROLES = ['fw', 'gw', 'edge', 'app', 'db', 'probe', 'mgmt', 'sw', 'ws', 'jump']
CITIES = ['Dallas', 'Reno', 'Tulsa', 'Omaha', 'Boise', 'Akron']
OWNERS = ['netops', 'helpdesk', 'j.alvarez', 'm.okafor', 'finance-it', 'r.lindqvist']
REQS = ['Priya Nair', 'Tom Becker', 'Lena Ortiz', 'Samir Haddad', 'Grace Whitlock']
USES = ['admin console', 'syslog forwarding', 'update check', 'cluster sync', 'telemetry upload',
        'license check', 'status polling', 'tunnel control', 'policy download']
PORT_POOL = [22, 53, 80, 123, 161, 162, 443, 514, 636, 1194, 4500, 5601, 8080, 8443, 8883,
             9100, 9443, 10514, 51820]


class R(object):
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def i(self, m):
        d = hashlib.sha256(('%s-%s-%s' % (self.seed, self.n, self.k)).encode()).digest()
        self.k += 1
        return int.from_bytes(d[:8], 'big') % m

    def pick(self, seq):
        return seq[self.i(len(seq))]

    def chance(self, a, b):
        return self.i(b) < a

    def sample(self, seq, k):
        pool = list(seq)
        out = []
        for _ in range(k):
            out.append(pool.pop(self.i(len(pool))))
        return out


def norm(v):
    v = round(float(v), 1)
    return int(v) if v == int(v) else v


def fnum(v, commas):
    if isinstance(v, int):
        return format(v, ',') if commas else str(v)
    return format(v, ',.1f') if commas else format(v, '.1f')


def make_hosts(r, sup, mind, minr, old, commas):
    unsup = [o for o in OS_LIST if o not in sup]
    m = 2 + r.i(5)
    site = r.pick(SITES)
    style = r.i(3)
    start = 1 + r.i(3) if style == 2 else 1 + r.i(30)
    scs = ['ready', 'ready', 'ready', 'edge', 'edge_r', 'low_disk', 'low_ram', 'low_both',
           'unsupported', 'unsupported']
    hosts = []
    for i in range(m):
        sc = r.pick(scs)
        if i == m - 1 and not any(h['sc'] in ('ready', 'edge', 'edge_r') for h in hosts):
            sc = 'ready'
        role = r.pick(ROLES)
        num = start + i
        if style == 0:
            name = '%s-%s-%02d' % (site.upper(), role.upper(), num)
        elif style == 1:
            name = '%s-%s-%02d' % (site, role, num)
        else:
            name = '%s-%s%d' % (site.capitalize(), role.capitalize(), num)
        if sc.startswith('unsupported'):
            os_ = r.pick(unsup)
        else:
            os_ = r.pick(sup)
        good_disk = mind + r.pick([0.5, 1, 3, 7.5, 15, 40, 120.5, 500, 1250])
        low_opts = [mind * 0.5, mind * 0.9, mind * 0.25]
        if mind >= 2:
            low_opts.append(mind - 0.5)
        low_disk = r.pick(low_opts)
        good_ram = minr * r.pick([1, 2, 2, 4, 8])
        low_opts = [minr / 2.0]
        if minr >= 4:
            low_opts.append(minr - 1)
        low_ram = r.pick(low_opts)
        if sc in ('ready', 'unsupported'):
            disk, ram = good_disk, good_ram
        elif sc == 'edge':
            disk, ram = mind, minr * r.pick([1, 2])
        elif sc == 'edge_r':
            disk, ram = good_disk, minr
        elif sc == 'low_disk':
            disk, ram = low_disk, good_ram
        elif sc == 'low_ram':
            disk, ram = good_disk, low_ram
        else:
            disk, ram = low_disk, low_ram
        if r.chance(2, 5):
            state = 'older_version'
            scue = r.pick(['older version present', 'upgrade from ' + old, 'previous release installed'])
        else:
            state = 'not_installed'
            scue = r.pick(['not installed', 'none', 'no agent'])
        hosts.append({
            'sc': sc, 'host': name, 'os': os_, 'os_cue': r.pick(OS_CUES[os_]),
            'disk': norm(disk), 'ram': norm(ram), 'state': state, 'state_cue': scue,
            'site': r.pick(CITIES), 'owner': r.pick(OWNERS), 'cores': str(r.pick([2, 4, 8, 16])),
            'seen': '2025-%02d-%02d' % (1 + r.i(12), 1 + r.i(28)),
            'tag': 'AT-%d' % (20000 + r.i(9999)),
        })
    return hosts


def make_ports(r):
    n = 2 + r.i(4)
    nums = r.sample(PORT_POOL, n)
    ports = []
    for idx, p in enumerate(nums):
        proto = r.pick(['tcp', 'udp'])
        direc = r.pick(['inbound', 'outbound'])
        nec = 'required' if idx == 0 else ('optional' if r.chance(2, 5) else 'required')
        ports.append({
            'port': p, 'protocol': proto, 'direction': direc, 'necessity': nec,
            'proto_cue': r.pick(PROTO_CUES[proto]), 'dir_cue': r.pick(DIR_CUES[direc]),
            'nec_cue': r.pick(NEC_CUES[nec]), 'use': USES[(p + idx) % len(USES)],
        })
    return ports


def dsp(h, d):
    return fnum(h['disk'], d['commas'])


# ---------------- tickets ----------------

def ticket(r, d, layout):
    name, ver, tid, req, date, cue = d['name'], d['version'], d['tid'], d['req'], d['date'], d['kind_cue']
    gate = 'hosts that fail a vendor check are held and sent back to ' + req
    if layout == 0:
        lines = []
        if d['name_first']:
            lines.append('%s %s - install request %s' % (name, ver, tid))
            lines.append('Requested by %s | Priority P%d' % (req, 1 + r.i(4)))
        else:
            lines.append('Ticket %s | Priority P%d | Requested by %s' % (tid, 1 + r.i(4), req))
            lines.append('Subject: install %s %s on listed hosts' % (name, ver))
        lines.append('%s: %s' % (r.pick(['Category', 'Product type', 'Class']), cue))
        lines.append('Window: %s 22:00-23:30 local' % date)
        lines.append('Scope: every host in the inventory export; ' + gate + '.')
        return NL.join(lines)
    if layout == 1:
        if d['name_first']:
            s = '%s %s has to be installed on the machines in the attached inventory. ' % (name, ver)
            s += 'This is change request %s from %s. ' % (tid, req)
        else:
            s = 'Change request %s from %s asks network support to install %s %s on the machines in the attached inventory. ' % (tid, req, name, ver)
        s += 'The ticket classifies it as %s. The window is %s from 22:00 to 23:30; %s.' % (cue, date, gate)
        return s
    first = req.split(' ')[0]
    s = '=== CHANGE TICKET %s ===' % tid + NL
    s += 'From: %s' % req + NL + 'To: network support' + NL
    s += 'Subject: %s install %s %s' % (tid, name, ver) + NL + NL
    s += 'Hi, please roll out %s %s in the %s window. ' % (name, ver, date)
    s += 'Type of software: %s. %s. Thanks, %s' % (cue, gate[0].upper() + gate[1:], first)
    return s


# ---------------- guide ----------------

DISK_T = ['at least {d} GB of free disk space', '{d} GB free disk minimum',
          'a minimum of {d} GB free on the system volume']
RAM_T = ['at least {m} GB of RAM', '{m} GB RAM minimum', 'a minimum of {m} GB memory']
PACK = 'Installers ship as .msi for Windows, .deb for Ubuntu, .rpm for RHEL and .pkg for macOS.'


def port_table(r, d):
    keys = r.sample(['port', 'proto', 'dir', 'nec', 'use'], 5)
    H = {'port': ['Port', 'Dest port', 'Listener'], 'proto': ['Proto', 'Protocol', 'Transport'],
         'dir': ['Direction', 'Flow', 'Traffic'], 'nec': ['Status', 'Need', 'Requirement'],
         'use': ['Purpose', 'Used for', 'Function']}
    lines = ['| ' + ' | '.join(r.pick(H[k]) for k in keys) + ' |']
    lines.append('| ' + ' | '.join('---' for k in keys) + ' |')
    for p in d['ports']:
        cell = {'port': str(p['port']), 'proto': p['proto_cue'], 'dir': p['dir_cue'],
                'nec': p['nec_cue'], 'use': p['use']}
        lines.append('| ' + ' | '.join(cell[k] for k in keys) + ' |')
    return lines


def guide(r, d, layout):
    disk_t = d['disk_t'].format(d=fnum(d['min_disk'], False))
    ram_t = d['ram_t'].format(m=fnum(d['min_ram'], False))
    sup = ', '.join(d['sup_cues'])
    rb = d['reboot_cue']
    extra = []
    if d['pack']:
        extra.append(PACK)
    if d['size']:
        extra.append('Installer download size is about %d MB.' % (150 + r.i(600)))
    if layout == 0:
        lines = ['VENDOR INSTALL GUIDE - excerpt (rev %s, page %d)' % (r.pick(['A', 'B', 'C', 'D']), 5 + r.i(30)),
                 'System requirements',
                 '- Disk: ' + disk_t,
                 '- Memory: ' + ram_t,
                 '- Supported platforms: ' + sup,
                 '- Restarts: ' + rb]
        for e in extra:
            lines.append('- ' + e)
        lines.append('Network requirements')
        lines.extend(port_table(r, d))
        return NL.join(lines)
    if layout == 1:
        s = 'The vendor install guide excerpt asks for %s and %s. ' % (disk_t, ram_t)
        s += 'Supported platforms are %s. After the installer finishes, the guide says %s. ' % (sup, rb)
        s += ' '.join(extra) + (' ' if extra else '')
        s += 'On the network side it lists these ports. '
        sents = []
        for p in d['ports']:
            if r.chance(1, 2):
                sents.append('The %s uses port %d over %s, %s traffic, %s.' % (p['use'], p['port'], p['proto_cue'], p['dir_cue'], p['nec_cue']))
            else:
                sents.append('Port %d (%s, %s) for %s: %s.' % (p['port'], p['proto_cue'], p['dir_cue'], p['use'], p['nec_cue']))
        return s + ' '.join(sents)
    lines = ['=== VENDOR GUIDE EXCERPT (extract from PDF) ===',
             '* Disk: ' + disk_t,
             '* RAM: ' + ram_t,
             '* Platforms: ' + sup,
             '* Restart policy: ' + rb]
    for e in extra:
        lines.append('* ' + e)
    lines.append('* Ports:')
    for p in d['ports']:
        lines.append('  - %s: port %d/%s, %s, %s' % (p['use'], p['port'], p['proto_cue'], p['dir_cue'], p['nec_cue']))
    return NL.join(lines)


# ---------------- inventory ----------------

def inv(r, d, layout):
    hosts = d['hosts']
    if layout == 0:
        extras = r.sample(['site', 'owner', 'cores', 'seen', 'tag'], 1 + r.i(3))
        cols = r.sample(['host', 'os', 'ram', 'disk', 'state'] + extras, 5 + len(extras))
        H = {'host': ['Hostname', 'Host', 'Node', 'Asset name'], 'os': ['OS', 'Operating system', 'Platform'],
             'ram': ['RAM (GB)', 'Memory GB', 'RAM'], 'disk': ['Free disk (GB)', 'Disk free GB', 'Free space GB'],
             'state': ['Agent state', 'Installed', 'Current install'], 'site': ['Site', 'Location', 'Branch'],
             'owner': ['Owner', 'Team', 'Contact'], 'cores': ['CPU', 'vCPU', 'Cores'],
             'seen': ['Last seen', 'Last check-in', 'Seen'], 'tag': ['Asset tag', 'Tag']}
        hdr = [r.pick(H[c]) for c in cols]
        lines = ['HOST INVENTORY EXPORT', '| ' + ' | '.join(hdr) + ' |', '| ' + ' | '.join('---' for c in cols) + ' |']
        for h in hosts:
            cells = []
            for c, hd in zip(cols, hdr):
                if c == 'host':
                    cells.append(h['host'])
                elif c == 'os':
                    cells.append(h['os_cue'])
                elif c == 'ram':
                    v = fnum(h['ram'], False)
                    cells.append(v if 'GB' in hd else v + ' GB')
                elif c == 'disk':
                    v = dsp(h, d)
                    cells.append(v if 'GB' in hd else v + ' GB')
                elif c == 'state':
                    cells.append(h['state_cue'])
                else:
                    cells.append(h[c])
            lines.append('| ' + ' | '.join(cells) + ' |')
        return NL.join(lines)
    if layout == 1:
        out = [r.pick(['The host inventory export for the rollout lists the following machines.',
                       'The inventory export attached to the ticket covers these machines.'])]
        for h in hosts:
            host, osc, ram, disk, st = h['host'], h['os_cue'], fnum(h['ram'], False), dsp(h, d), h['state_cue']
            t = r.i(3)
            if t == 0:
                out.append('%s is a %s machine with %s GB of RAM and %s GB free on its system volume; its current install status reads %s.' % (host, osc, ram, disk, st))
            elif t == 1:
                out.append('On %s (%s) the export shows %s GB free disk and %s GB RAM, install state: %s.' % (host, osc, disk, ram, st))
            else:
                out.append('Asset %s (owned by %s, site %s) runs %s; free disk %s GB, RAM %s GB, agent status: %s.' % (host, h['owner'], h['site'], osc, disk, ram, st))
        return ' '.join(out)
    lines = ['=== HOST INVENTORY EXPORT (%d rows) ===' % len(hosts)]
    for h in hosts:
        ram = fnum(h['ram'], False)
        disk = dsp(h, d)
        toks = [r.pick(['%s GB RAM' % ram, 'RAM %s GB' % ram, 'mem %s GB' % ram]),
                r.pick(['%s GB free' % disk, 'free disk %s GB' % disk, '%s GB free on system drive' % disk]),
                h['os_cue'],
                r.pick(['agent: %s' % h['state_cue'], 'status %s' % h['state_cue']]),
                r.pick(['site ' + h['site'], 'owner ' + h['owner'], 'tag ' + h['tag'], 'seen ' + h['seen']])]
        toks = r.sample(toks, len(toks))
        lines.append(' :: '.join([h['host']] + toks))
    return NL.join(lines)


def note(r, d):
    opts = ['=== NOTE FROM SHIFT LEAD ===' + NL + 'Window opens at 22:00. Hosts owned by finance-it need a phone call before anything is touched. Keep the change log current.',
            '=== NOTE FROM SHIFT LEAD ===' + NL + 'Remote hands are on site until 23:30. Page the duty manager if a host does not come back.']
    return r.pick(opts)


def build(seed, n, g):
    r = R(seed, n)
    kind = KINDS[g % 4]
    layout = g % 3
    d = {}
    d['name'] = r.pick(PRE[kind]) + ' ' + r.pick(SUF[kind])
    parts = 2 + r.i(2)
    a, b, c = 1 + r.i(9), r.i(10), r.i(10)
    if parts == 3:
        d['version'] = '%d.%d.%d' % (a, b, c)
        old = '%d.%d.%d' % (max(1, a - 1), (b + 5) % 10, (c + 2) % 10)
    else:
        d['version'] = '%d.%d' % (a, b)
        old = '%d.%d' % (max(1, a - 1), (b + 5) % 10)
    d['kind_cue'] = r.pick(KIND_CUES[kind])
    reboot = r.pick(['windows_only', 'none'])
    d['reboot_cue'] = r.pick(REBOOT_CUES[reboot])
    d['min_disk'] = r.pick([1.5, 2, 2.5, 5, 10, 12.5, 20, 25, 40, 50, 100])
    d['min_ram'] = r.pick([1, 2, 4, 8, 16, 32])
    sup = r.sample(OS_LIST, 2 + r.i(3))
    d['sup_cues'] = [r.pick(OS_CUES[o]) for o in sup]
    d['commas'] = r.chance(1, 2)
    d['ports'] = make_ports(r)
    d['hosts'] = make_hosts(r, sup, d['min_disk'], d['min_ram'], old, d['commas'])
    d['tid'] = 'CHG-%d' % (10000 + r.i(89999))
    d['req'] = r.pick(REQS)
    d['date'] = '2025-%02d-%02d' % (1 + r.i(12), 1 + r.i(28))
    d['name_first'] = r.chance(2, 5)
    d['disk_t'] = r.pick(DISK_T)
    d['ram_t'] = r.pick(RAM_T)
    d['pack'] = r.chance(2, 3)
    d['size'] = r.chance(1, 2)

    tk = ticket(r, d, layout)
    gd = guide(r, d, layout)
    iv = inv(r, d, layout)
    secs = [tk, gd, iv]
    if not d['name_first']:
        secs = r.sample(secs, 3)
    if layout == 1:
        text = (NL + NL).join(secs)
    elif layout == 0:
        text = (NL + NL).join(secs)
        if d['name_first']:
            pass
    else:
        if d['name_first']:
            secs = [tk, gd, iv]
            text = '%s %s rollout packet' % (d['name'], d['version']) + NL + NL + (NL + NL).join(secs)
        else:
            text = (NL + NL).join(secs)
        text += NL + NL + note(r, d)
    facts = {
        'software_name': d['name'],
        'version': d['version'],
        'kind': kind,
        'min_disk_gb': norm(d['min_disk']),
        'min_ram_gb': norm(d['min_ram']),
        'reboot_policy': reboot,
        'supported_os': sup,
        'ports': [{'port': p['port'], 'protocol': p['protocol'], 'direction': p['direction'],
                   'necessity': p['necessity']} for p in d['ports']],
        'hosts': [{'hostname': h['host'], 'os': h['os'], 'free_disk_gb': h['disk'], 'ram_gb': h['ram'],
                   'installed_state': h['state']} for h in d['hosts']],
    }
    return {'id': 'd-s%d-t342-%02d' % (seed, n), 'sample_no': 342, 'input': text, 'facts': facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        row = build(a.seed, n, a.seed * 10 + n)
        sys.stdout.write(json.dumps(row) + NL)


if __name__ == '__main__':
    main()
