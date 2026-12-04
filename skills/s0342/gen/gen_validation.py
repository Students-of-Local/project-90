#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 342

CATS = [
    'firewall',
    'antivirus',
    'vpn_client',
    'monitoring_agent',
    'network_utility',
]
OSES = ['windows', 'linux', 'macos']

CAT_CUES = {
    'firewall': ('firewall',),
    'antivirus': ('antivirus', 'anti-malware'),
    'vpn_client': ('VPN client',),
    'monitoring_agent': ('monitoring agent',),
    'network_utility': ('network utility',),
}
OS_CUE = {'windows': 'Windows', 'linux': 'Linux', 'macos': 'macOS'}
BUILD_CUE = {
    'windows': 'Windows build',
    'linux': 'Linux build',
    'macos': 'macOS build',
}

HOSTS = [
    'Harbor Supply Co Front PC',
    'Pike County badge station',
    'Lakeside intake counter',
    'Orchard teller window',
    'Redwood catalog mac',
    'Summit dispatch bench',
    'Blue Heron analyzer',
    'Gray Harbor chart desk',
    'North mill operator',
    'Cedar radio position',
    'Maple branch laptop',
    'Ivy court records',
    'Quarry jump host',
    'Linden backup console',
    'Spruce gate kiosk',
    'Alder mail relay',
    'Birch print server',
    'Cinder noc station',
    'Dover file node',
    'Elm scan point',
    'Flint wireless controller',
    'Grove camera recorder',
    'Holly time clock',
    'Iron library catalog',
    'Juniper badge reader',
    'Kelp terminal desk',
    'Lotus imaging unit',
    'Moss handheld unit',
    'Osprey dock scale',
    'Plover gate workstation',
    'Quill lab workstation',
    'Rowan clinic tablet',
]

PACKAGES = {
    'firewall': [
        'Northgate Edge Shield',
        'Bramble Perimeter',
        'Ashline Gate',
        'Copper Rim Guard',
        'Keelson Barrier',
        'Tinderbox Perimeter',
    ],
    'antivirus': [
        'ClearGuard Endpoint',
        'Sentry Byte',
        'Larkspur Screen',
        'Moss Byte Guard',
        'Briar Scan',
        'Clover Byte Screen',
    ],
    'vpn_client': [
        'Lantern Remote Access',
        'Oakline Tunnel',
        'Pebble Link',
        'Cedar Pass',
        'Quay Rope',
        'Nimbus Passage',
    ],
    'monitoring_agent': [
        'NetPulse Collector',
        'Yardline Watcher',
        'Hearth Signal',
        'Quill Beacon',
        'Fathom Listener',
        'Barrow Scope',
    ],
    'network_utility': [
        'RouteCheck Toolkit',
        'PacketPath Helper',
        'Milemarker Probe',
        'Switchback Mapper',
        'Lodestone Finder',
        'Waybill Checker',
    ],
}

OPENERS = [
    'Inland warehouse closet, change advisory packet.',
    'East clinic front office, deployment mail.',
    'North mill control room, overnight checklist.',
    'Transit dispatch bay, software queue export.',
    'Credit branch counter, endpoint sheet.',
    'Library circulation office, install runbook.',
    'Municipal yard shed, maintenance board.',
    'Research lab annex, image bench notes.',
    'School network room, service desk parent.',
    'Pilot house loft, vendor media log.',
]

TECHS = [
    'A. Cole',
    'R. Singh',
    'M. Ortega',
    'P. Nguyen',
    'L. Brooks',
    'S. Patel',
    'J. Okonkwo',
    'C. Alvarez',
    'D. Berg',
    'H. Ibarra',
]

SITES = [
    'WH-INLAND',
    'CL-EAST',
    'ML-NORTH',
    'TR-BAY',
    'CR-COUNTER',
    'LB-CIRC',
    'YD-SHED',
    'RS-ANNEX',
    'SC-ROOM',
    'PH-LOFT',
]

TOKENS = [
    'alpha',
    'bravo',
    'charlie',
    'delta',
    'echo',
    'foxtrot',
    'golf',
    'hotel',
    'india',
    'juliet',
    'kilo',
    'lima',
    'mike',
    'november',
    'oscar',
    'papa',
    'quebec',
    'romeo',
    'sierra',
    'tango',
    'uniform',
    'victor',
    'whiskey',
    'xray',
    'yankee',
    'zulu',
]

ITEM_COUNTS = [1, 2, 2, 3, 1, 4, 1, 2, 3, 2]


def sha_unit(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Draw:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def randint(self, lo, hi):
        digest = sha_unit(self.seed, self.n)
        self.n += 1
        span = hi - lo + 1
        return lo + (int.from_bytes(digest[:8], 'big') % span)


def shuffled(draw, items):
    items = list(items)
    for i in range(len(items) - 1, 0, -1):
        j = draw.randint(0, i)
        items[i], items[j] = items[j], items[i]
    return items


def pick_free(draw, pool, blocked):
    start = draw.randint(0, len(pool) - 1)
    for step in range(len(pool)):
        cand = pool[(start + step) % len(pool)]
        if cand not in blocked:
            return cand
    raise RuntimeError('name pool exhausted')


def gen_version(draw, parts):
    nums = [str(draw.randint(1, 14))]
    for _ in range(parts - 1):
        nums.append(str(draw.randint(0, 14)))
    return '.'.join(nums)


def pair_ok(left, right):
    return left != right and left not in right and right not in left


def make_versions(draw, mode, salt):
    if mode == 'none':
        parts = 2 + draw.randint(0, 1)
        return 'none', gen_version(draw, parts)
    if mode == 'same':
        parts = 2 + draw.randint(0, 1)
        version = gen_version(draw, parts)
        return version, version
    if mode == 'prefix':
        base = gen_version(draw, 2)
        longer = base + '.' + str(draw.randint(0, 9))
        if salt % 2 == 0:
            return base, longer
        return longer, base
    parts_a = 2 + draw.randint(0, 1)
    parts_b = 2 + draw.randint(0, 1)
    left = gen_version(draw, parts_a)
    right = None
    for _ in range(24):
        cand = gen_version(draw, parts_b)
        if pair_ok(left, cand):
            right = cand
            break
    if right is None:
        for major in range(3, 40):
            for minor in range(0, 10):
                cand = str(major) + '.' + str(minor) + '.9'
                if pair_ok(left, cand):
                    right = cand
                    break
            if right is not None:
                break
    if right is None:
        raise RuntimeError('version pair')
    return left, right


def next_ticket(draw, used):
    for _ in range(80):
        cand = 'CHG-' + str(draw.randint(1000, 9999))
        if cand not in used:
            used.add(cand)
            return cand
    for num in range(1000, 10000):
        cand = 'CHG-' + str(num)
        if cand not in used:
            used.add(cand)
            return cand
    raise RuntimeError('ticket')


def opener_for(index):
    base = OPENERS[index % len(OPENERS)]
    cycle = index // len(OPENERS)
    if cycle == 0:
        return base
    extra = TOKENS[cycle % len(TOKENS)]
    side = TOKENS[(index + 3) % len(TOKENS)]
    return base + ' Series ' + extra + ' ' + side + '.'


def cat_cue(index, k, category):
    choices = CAT_CUES[category]
    return choices[(index + k) % len(choices)]


def build_facts(draw, index, used_tickets):
    count = ITEM_COUNTS[index % len(ITEM_COUNTS)]
    blocked = set()
    items = []
    modes = ('none', 'older', 'same', 'prefix')
    for k in range(count):
        cat = CATS[(index + k) % len(CATS)]
        hos = OSES[(index + k) % len(OSES)]
        if (index + k) % 2 == 0:
            plat = hos
        else:
            plat = OSES[(index + k + 1) % len(OSES)]
        host = pick_free(draw, HOSTS, blocked)
        blocked.add(host)
        package = pick_free(draw, PACKAGES[cat], blocked)
        blocked.add(package)
        mode = modes[(index + k) % len(modes)]
        installed, required = make_versions(draw, mode, index + k)
        items.append({
            'host': host,
            'package': package,
            'category': cat,
            'host_os': hos,
            'installer_platform': plat,
            'installed_version': installed,
            'required_version': required,
        })
    ticket = next_ticket(draw, used_tickets)
    return {'ticket': ticket, 'items': items}


def views_for(facts, index):
    views = []
    for k, item in enumerate(facts['items']):
        views.append({
            'host': item['host'],
            'package': item['package'],
            'cat': cat_cue(index, k, item['category']),
            'os': OS_CUE[item['host_os']],
            'build': BUILD_CUE[item['installer_platform']],
            'inst': item['installed_version'],
            'req': item['required_version'],
        })
    return views


def pipe_table(headers, rows):
    lines = [' | '.join(headers)]
    lines.append(' | '.join('---' for _ in headers))
    for row in rows:
        lines.append(' | '.join(row))
    return NL.join(lines)


def render_0(facts, views, tech, site):
    headers = [
        'Host',
        'Host operating system',
        'Package',
        'Software kind',
        'Installer',
        'Installed version',
        'Required version',
    ]
    rows = []
    for v in views:
        rows.append([
            v['host'],
            v['os'],
            v['package'],
            v['cat'],
            v['build'],
            v['inst'],
            v['req'],
        ])
    ticket = facts['ticket']
    return NL.join([
        f'Site code {site}. Technician {tech}.',
        f'Change ticket {ticket} is the record for this closet.',
        'Window: overnight, after the last shift leaves.',
        'The closet serves the night receivers.',
        'Install the network software listed in the register before the morning shift.',
        'Users of this closet will be offline while each package is installed.',
        'Register',
        pipe_table(headers, rows),
        'Hand the finished register back to the warehouse lead.',
    ])


def render_1(facts, views, tech, site):
    blocks = []
    for v in views:
        package = v['package']
        cat = v['cat']
        req = v['req']
        host = v['host']
        os_name = v['os']
        build = v['build']
        inst = v['inst']
        blocks.append(' '.join([
            f'Install package {package} ({cat}) on this pass.',
            f'Bring the host to required version {req} during the window.',
            f'The computer is {host} and it runs {os_name}.',
            f'Media to use is the {build} from the share.',
            f'Version currently installed is {inst} on that computer.',
        ]))
    ticket = facts['ticket']
    return NL.join([
        f'From the deployment desk. Technician {tech}. Site code {site}.',
        'Window: early morning, before patients arrive.',
        'The clinic front desk sent this note.',
        'Please install the network software in the items below on the clinic machines.',
        'Leave every unrelated program as it stands.',
        NL.join(blocks),
        f'Approved change {ticket} is the parent for this work.',
        'Reply to the clinic lead when the install window ends.',
    ])


def render_2(facts, views, tech, site):
    steps = []
    for n, v in enumerate(views, 1):
        req = v['req']
        inst = v['inst']
        build = v['build']
        os_name = v['os']
        cat = v['cat']
        package = v['package']
        host = v['host']
        steps.append(' '.join([
            f'Step {n} lists required version {req} and installed version {inst} for this pass.',
            f'Share media is the {build} and the host runs {os_name}.',
            f'Software kind is {cat} for package {package} on host {host}.',
        ]))
    ticket = facts['ticket']
    return NL.join([
        f'Technician {tech}. Site code {site}.',
        'Window: between shifts.',
        'The mill supervisor left the console unlocked for this window.',
        'Install each listed network software package while the mill is between shifts.',
        'Mark the step only after that package is on the host.',
        NL.join(steps),
        f'Work the rows, then close ticket {ticket} with the mill supervisor.',
        'Return the console key to the mill supervisor.',
    ])


def render_3(facts, views, tech, site):
    lines = ['required, present, media, machine_os, kind, software, machine']
    for v in views:
        lines.append(', '.join([
            v['req'],
            v['inst'],
            v['build'],
            v['os'],
            v['cat'],
            v['package'],
            v['host'],
        ]))
    ticket = facts['ticket']
    return NL.join([
        f'Ticket {ticket} authorizes this install.',
        f'Site code {site}. Technician {tech}.',
        'Window: before the first bus leaves.',
        'Dispatch printed this queue at the end of the route sheet.',
        'Install the network software named in the export before dispatch starts.',
        'Columns stay in the header order. One machine, one package, one line.',
        NL.join(lines),
        'The export above is the only install scope for this queue.',
    ])


def render_4(facts, views, tech, site):
    blocks = []
    for n, v in enumerate(views, 1):
        host = v['host']
        inst = v['inst']
        req = v['req']
        os_name = v['os']
        build = v['build']
        cat = v['cat']
        package = v['package']
        blocks.append(NL.join([
            f'Line {n}',
            f'Machine {host}',
            f'Present version {inst}',
            f'Version the work order requires {req}',
            f'Machine operating system {os_name}',
            f'Installer media {build}',
            f'Kind of software {cat}',
            f'Software title {package}',
        ]))
    ticket = facts['ticket']
    return NL.join([
        f'Prepared by {tech}. Site code {site}.',
        'Window: after the branch closes.',
        'Tellers will be signed out before the work starts.',
        'Install the network software on the branch machines listed on this sheet.',
        'Count the machines against the lines below.',
        NL.join(blocks),
        f'File the result under {ticket} in the branch drawer.',
        'Lock the sheet in the branch drawer when the install is finished.',
    ])


def render_5(facts, views, tech, site):
    lines = []
    for v in views:
        package = v['package']
        cat = v['cat']
        host = v['host']
        os_name = v['os']
        build = v['build']
        inst = v['inst']
        req = v['req']
        lines.append(' '.join([
            f'Put {package}, marked {cat}, onto {host} in the office.',
            f'That machine runs {os_name} every day.',
            f'The shelf media is the {build} from circulation.',
            f'It currently shows {inst} today.',
            f'The work order asks for {req} exactly.',
        ]))
    ticket = facts['ticket']
    return NL.join([
        f'Circulation desk copy. Technician {tech}. Site code {site}.',
        'Window: before the doors open for readers.',
        'Readers are still outside.',
        'Install the network software in the runbook list before the library begins.',
        f'Parent {ticket} stays open until every row is done.',
        NL.join(lines),
        'Shelve the media case when the last package is installed.',
    ])


def render_6(facts, views, tech, site):
    headers = [
        'Package',
        'Kind',
        'Required version',
        'Host',
        'Operating system',
        'Installer media',
        'Installed version',
    ]
    rows = []
    for v in views:
        rows.append([
            v['package'],
            v['cat'],
            v['req'],
            v['host'],
            v['os'],
            v['build'],
            v['inst'],
        ])
    ticket = facts['ticket']
    return NL.join([
        f'Board owner {tech}. Site code {site}.',
        'Window: while the yard radios are quiet.',
        'Radios stay quiet during this window.',
        'Install the network software posted on this board while the yard is quiet.',
        'Copy the notes to the ticket before wiping the board.',
        pipe_table(headers, rows),
        f'Board id {ticket} is the yard record.',
        'Hang the closed board back in the yard office.',
    ])


def render_7(facts, views, tech, site):
    lines = []
    for v in views:
        host = v['host']
        os_name = v['os']
        package = v['package']
        cat = v['cat']
        build = v['build']
        inst = v['inst']
        req = v['req']
        lines.append(' '.join([
            f'Host {host} runs {os_name} on the bench.',
            f'Install {package} on it.',
            f'Class is {cat} for this sheet.',
            f'The package file is the {build} in the drawer.',
            f'Reported version is {inst} on the bench.',
            f'Required version is {req} for the image.',
        ]))
    ticket = facts['ticket']
    return NL.join([
        f'Image job {ticket} is the bench record.',
        f'Bench tech {tech}. Site code {site}.',
        'Window: during the lab dark hour.',
        'The golden image stays on the side bench.',
        'Install the network software named on this bench sheet.',
        'The side bench stays clear until these packages are on the host.',
        NL.join(lines),
        'Roll the bench back if a package will not sit on the host.',
    ])


def render_8(facts, views, tech, site):
    chunks = []
    for n, v in enumerate(views, 1):
        inst = v['inst']
        host = v['host']
        req = v['req']
        package = v['package']
        os_name = v['os']
        cat = v['cat']
        build = v['build']
        chunks.append(' '.join([
            f'Child {n} shows present {inst} on {host} after class.',
            f'Reach {req} for {package} before the bell.',
            f'The computer runs {os_name} and is marked {cat} in the parent.',
            f'Load the {build} from the school share.',
        ]))
    ticket = facts['ticket']
    return NL.join([
        f'Owner {tech}. Site code {site}.',
        'Window: after classes end.',
        'Students stay off these machines until the morning bell.',
        'Install the network software under this parent and no other package.',
        NL.join(chunks),
        f'Parent ticket {ticket} is the only scope.',
        'Send the parent back to the school office when the children are done.',
    ])


def render_9(facts, views, tech, site):
    rows = []
    for v in views:
        build = v['build']
        cat = v['cat']
        req = v['req']
        os_name = v['os']
        host = v['host']
        inst = v['inst']
        package = v['package']
        rows.append('; '.join([
            f'media {build}',
            f'kind {cat}',
            f'target {req}',
            f'machine {os_name}',
            f'computer {host}',
            f'present {inst}',
            f'software {package}',
        ]))
    ticket = facts['ticket']
    return NL.join([
        f'Received by {tech}. Site code {site}.',
        'Window: while the boat is docked.',
        'The crate is on the chart table.',
        'Install the network software named in the vendor log.',
        'The crate list below is the install list for this stop.',
        NL.join(rows),
        f'Log the result against {ticket} before the boat leaves.',
        'Return unused media to the crate before the boat leaves.',
    ])


RENDERERS = [
    render_0,
    render_1,
    render_2,
    render_3,
    render_4,
    render_5,
    render_6,
    render_7,
    render_8,
    render_9,
]


def compose(index, template_id, facts):
    views = views_for(facts, index)
    body = RENDERERS[template_id](
        facts,
        views,
        TECHS[index % len(TECHS)],
        SITES[index % len(SITES)],
    )
    return opener_for(index) + NL + body + NL


def fold_input(text):
    return ' '.join(text.lower().split())


def fold_wording(text):
    chars = []
    in_digit = False
    in_ws = False
    for ch in text:
        if ch.isdigit():
            if not in_digit:
                chars.append('0')
            in_digit = True
            in_ws = False
        elif ch.isspace():
            if not in_ws:
                chars.append(' ')
            in_ws = True
            in_digit = False
        else:
            chars.append(ch)
            in_digit = False
            in_ws = False
    return ''.join(chars).strip()


def normalized_tokens(text):
    toks = []
    for raw in text.split():
        tok = raw.strip('|,;:()[].')
        if tok:
            toks.append(tok)
    return ' '.join(toks)


def has_fact(text, phrase):
    if not isinstance(phrase, str) or phrase.strip() == '':
        return False
    padded = ' ' + normalized_tokens(text) + ' '
    return (' ' + phrase + ' ') in padded


def phrase_pos(text, phrase):
    padded = ' ' + normalized_tokens(text) + ' '
    return padded.find(' ' + phrase + ' ')


def valid_id(value):
    if not isinstance(value, str) or not value.startswith('v-'):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def valid_dotted(value, allow_none):
    if allow_none and value == 'none':
        return True
    if not isinstance(value, str) or '.' not in value:
        return False
    parts = value.split('.')
    if len(parts) < 2:
        return False
    for part in parts:
        if not part.isdigit():
            return False
        if len(part) > 1 and part.startswith('0'):
            return False
    return True


def build_rows(seed, per_task):
    draw = Draw(seed)
    templates = shuffled(draw, list(range(len(RENDERERS))))
    rows = []
    used_tickets = set()
    for index in range(per_task):
        facts = build_facts(draw, index, used_tickets)
        text = compose(index, templates[index % len(templates)], facts)
        rows.append({
            'id': 'v-t342-' + f'{index:02d}',
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        })
    return rows


def validate(rows, per_task):
    if len(rows) != per_task:
        raise RuntimeError('row count')
    ids = set()
    folded = set()
    wording = {}
    categories = set()
    host_oses = set()
    platforms = set()
    item_fields = {
        'host',
        'package',
        'category',
        'host_os',
        'installer_platform',
        'installed_version',
        'required_version',
    }
    for index, row in enumerate(rows):
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            raise RuntimeError('row keys')
        if row['sample_no'] != SAMPLE_NO:
            raise RuntimeError('sample')
        if not valid_id(row['id']) or row['id'] in ids:
            raise RuntimeError('id')
        ids.add(row['id'])
        text = row['input']
        if not isinstance(text, str) or text.strip() == '':
            raise RuntimeError('input')
        key = fold_input(text)
        if key in folded:
            raise RuntimeError('duplicate input')
        folded.add(key)
        word = fold_wording(text)
        wording[word] = wording.get(word, 0) + 1
        facts = row['facts']
        if set(facts) != {'ticket', 'items'}:
            raise RuntimeError('facts keys')
        ticket = facts['ticket']
        if not isinstance(ticket, str) or ticket.strip() == '' or not has_fact(text, ticket):
            raise RuntimeError('ticket')
        items = facts['items']
        if not isinstance(items, list) or len(items) == 0:
            raise RuntimeError('items')
        cursor = -1
        for k, item in enumerate(items):
            if set(item) != item_fields:
                raise RuntimeError('item keys')
            if item['category'] not in CATS:
                raise RuntimeError('category')
            if item['host_os'] not in OSES or item['installer_platform'] not in OSES:
                raise RuntimeError('os')
            if not valid_dotted(item['installed_version'], True):
                raise RuntimeError('installed')
            if not valid_dotted(item['required_version'], False):
                raise RuntimeError('required')
            for field in ('host', 'package', 'installed_version', 'required_version'):
                if not isinstance(item[field], str) or item[field].strip() == '':
                    raise RuntimeError('blank fact')
                if not has_fact(text, item[field]):
                    raise RuntimeError('missing ' + field)
            spot = phrase_pos(text, item['host'])
            if spot < 0 or spot < cursor:
                raise RuntimeError('order')
            cursor = spot
            phrases = [
                cat_cue(index, k, item['category']),
                OS_CUE[item['host_os']],
                BUILD_CUE[item['installer_platform']],
            ]
            for phrase in phrases:
                if not has_fact(text, phrase):
                    raise RuntimeError('missing cue')
            categories.add(item['category'])
            host_oses.add(item['host_os'])
            platforms.add(item['installer_platform'])
    if rows and max(wording.values()) * 2 > len(rows):
        raise RuntimeError('wording')
    if per_task >= 2:
        if len(categories) < 2 or len(host_oses) < 2 or len(platforms) < 2:
            raise RuntimeError('enum variety')
    if per_task >= 10:
        if set(categories) != set(CATS):
            raise RuntimeError('category coverage')
        if set(host_oses) != set(OSES) or set(platforms) != set(OSES):
            raise RuntimeError('os coverage')


def parse_args(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.per_task < 0:
        raise SystemExit(2)
    rows = build_rows(args.seed, args.per_task)
    validate(rows, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + NL)


if __name__ == '__main__':
    main()
