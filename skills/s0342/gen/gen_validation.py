import argparse
import hashlib
import json

SAMPLE_NO = 342

KIND_CUES = {
    "firewall": ["firewall", "packet filter", "next-gen firewall"],
    "endpoint_security": ["endpoint protection", "antivirus", "EDR agent"],
    "vpn_client": ["VPN client", "remote access client"],
    "monitoring_agent": ["monitoring agent", "SNMP agent", "network monitor"],
}
REBOOT_CUES = {
    "windows_only": ["reboot Windows hosts after install", "restart required on Windows hosts"],
    "none": ["no restart needed", "no reboot required"],
}
OS_CUES = {
    "windows_11": ["Windows 11", "Win 11 Pro"],
    "windows_server_2022": ["Windows Server 2022", "WS2022"],
    "ubuntu_22": ["Ubuntu 22.04", "Ubuntu 22.04 LTS"],
    "rhel_9": ["RHEL 9", "Red Hat Enterprise Linux 9"],
    "macos_14": ["macOS 14", "macOS Sonoma"],
}
PROTO_CUES = {"tcp": ["tcp", "TCP"], "udp": ["udp", "UDP"]}
DIR_CUES = {
    "inbound": ["inbound", "incoming"],
    "outbound": ["outbound", "egress"],
}
NEC_CUES = {
    "required": ["required", "mandatory"],
    "optional": ["optional", "only if feature enabled"],
}
STATE_CUES = {
    "not_installed": ["not installed", "none", "no agent"],
    "older_version": ["older version present", "upgrade from", "previous release installed"],
}
WHAT = {
    "firewall": "firewall software",
    "endpoint_security": "security software",
    "vpn_client": "network software",
    "monitoring_agent": "network software",
}
NAMES = [
    "Northline Gate", "Cedar Span", "Sable Ridge", "Lumen Shelf", "Bramble Path",
    "Orchard Link", "Quarry Bench", "Harbor Dock", "Pine Relay", "Ash Window",
    "Copper Lantern", "Reed Field",
]
SITES = [
    "Red Oak Annex", "Blue Heron Lab", "Copper Yard", "Elm Closet", "Granite Plant",
    "Hill Library", "Ivy Clinic", "Juniper Warehouse", "Kirk Offices", "Lark Depot",
]
PEOPLE = [
    "Jordan Hale", "Riley Cho", "Avery Singh", "Quinn Parker", "Morgan Ellis",
    "Casey Brooks", "Drew Alvarez", "Skyler Nguyen", "Reese Patel", "Jamie Ortiz",
]
TAGS = [
    "amber", "birch", "cobalt", "drift", "elm", "flint", "grove", "hazel", "iris", "juniper",
]
SERIAL = [
    "amber", "birch", "cobalt", "drift", "elm", "flint", "grove", "hazel", "iris", "juniper",
    "kelp", "lark", "moss", "north", "olive", "pebble", "quartz", "raven", "sage", "thyme",
]
BANNED = (9, 11, 14, 22, 2022)

# Fixed scenarios keep every enum value and the install edge cases on every seed.
SCENARIOS = [
    {
        "kind": "firewall",
        "reboot": "none",
        "min_disk": 20,
        "min_ram": 8,
        "oses": ["windows_server_2022", "ubuntu_22", "rhel_9"],
        "ports": [(443, "tcp", "inbound", "required"), (514, "udp", "inbound", "optional"), (8081, "tcp", "outbound", "required")],
        "hosts": [
            ("Oak-Edge", "ubuntu_22", "above", "above", "not_installed"),
            ("Oak-Win", "windows_server_2022", "under", "above", "older_version"),
            ("Oak-Mac", "macos_14", "above", "above", "not_installed"),
            ("Oak-Rhel", "rhel_9", "above", "under", "not_installed"),
        ],
    },
    {
        "kind": "endpoint_security",
        "reboot": "windows_only",
        "min_disk": 3.5,
        "min_ram": 4,
        "oses": ["windows_11", "windows_server_2022", "ubuntu_22", "macos_14"],
        "ports": [(8443, "tcp", "outbound", "required"), (5353, "udp", "inbound", "optional")],
        "hosts": [
            ("Elm-Lap", "windows_11", "eq", "above", "older_version"),
            ("Elm-Srv", "ubuntu_22", "above", "eq", "not_installed"),
        ],
    },
    {
        "kind": "vpn_client",
        "reboot": "none",
        "min_disk": 8,
        "min_ram": 4,
        "oses": ["ubuntu_22", "rhel_9"],
        "ports": [(1194, "udp", "outbound", "required")],
        "hosts": [
            ("Pier-Nix", "ubuntu_22", "eq", "above", "not_installed"),
            ("Pier-Hat", "rhel_9", "above", "under", "older_version"),
            ("Pier-Win", "windows_11", "above", "above", "not_installed"),
        ],
    },
    {
        "kind": "monitoring_agent",
        "reboot": "windows_only",
        "min_disk": 4,
        "min_ram": 2,
        "oses": ["windows_server_2022", "rhel_9", "ubuntu_22"],
        "ports": [
            (161, "udp", "inbound", "required"),
            (9090, "tcp", "outbound", "optional"),
            (2222, "tcp", "inbound", "required"),
            (7301, "udp", "outbound", "optional"),
        ],
        "hosts": [
            ("Mill-Srv", "windows_server_2022", "above", "above", "not_installed"),
            ("Mill-Hat", "rhel_9", "under", "above", "older_version"),
        ],
    },
    {
        "kind": "firewall",
        "reboot": "windows_only",
        "min_disk": 18,
        "min_ram": 8,
        "oses": ["windows_11", "windows_server_2022"],
        "ports": [(990, "tcp", "inbound", "required"), (6200, "udp", "outbound", "optional")],
        "hosts": [
            ("Bay-Lap", "windows_11", "above", "eq", "older_version"),
        ],
    },
    {
        "kind": "endpoint_security",
        "reboot": "none",
        "min_disk": 12.5,
        "min_ram": 6,
        "oses": ["windows_11", "windows_server_2022", "ubuntu_22", "rhel_9", "macos_14"],
        "ports": [(4500, "tcp", "inbound", "optional"), (1812, "udp", "outbound", "required"), (8444, "tcp", "outbound", "required")],
        "hosts": [
            ("Dale-Lap", "windows_11", "above", "above", "not_installed"),
            ("Dale-Srv", "windows_server_2022", "eq", "above", "older_version"),
            ("Dale-Nix", "ubuntu_22", "under", "above", "not_installed"),
            ("Dale-Hat", "rhel_9", "above", "under", "not_installed"),
            ("Dale-Mac", "macos_14", "above", "eq", "older_version"),
        ],
    },
    {
        "kind": "vpn_client",
        "reboot": "windows_only",
        "min_disk": 6.5,
        "min_ram": 4,
        "oses": ["macos_14", "windows_11"],
        "ports": [(51820, "udp", "inbound", "required"), (2221, "tcp", "outbound", "optional")],
        "hosts": [
            ("Glen-Mac", "macos_14", "above", "above", "not_installed"),
            ("Glen-Lap", "windows_11", "under", "eq", "older_version"),
            ("Glen-Nix", "ubuntu_22", "above", "above", "not_installed"),
        ],
    },
    {
        "kind": "monitoring_agent",
        "reboot": "none",
        "min_disk": 1.5,
        "min_ram": 1,
        "oses": ["rhel_9"],
        "ports": [(162, "udp", "inbound", "required")],
        "hosts": [
            ("Holt-Hat", "rhel_9", "eq", "eq", "older_version"),
            ("Holt-Lap", "windows_11", "above", "above", "not_installed"),
        ],
    },
    {
        "kind": "firewall",
        "reboot": "none",
        "min_disk": 32,
        "min_ram": 16,
        "oses": ["ubuntu_22", "rhel_9", "windows_server_2022"],
        "ports": [(853, "tcp", "outbound", "required"), (5144, "udp", "inbound", "optional"), (1195, "tcp", "inbound", "optional")],
        "hosts": [
            ("Iris-Nix", "ubuntu_22", "above", "eq", "not_installed"),
            ("Iris-Hat", "rhel_9", "under", "under", "older_version"),
            ("Iris-Srv", "windows_server_2022", "eq", "above", "not_installed"),
            ("Iris-Mac", "macos_14", "above", "above", "older_version"),
        ],
    },
    {
        "kind": "endpoint_security",
        "reboot": "windows_only",
        "min_disk": 10,
        "min_ram": 8,
        "oses": ["windows_11", "macos_14", "ubuntu_22"],
        "ports": [(9440, "tcp", "inbound", "required"), (9091, "udp", "outbound", "required")],
        "hosts": [
            ("June-Lap", "windows_11", "above", "above", "not_installed"),
            ("June-Mac", "macos_14", "eq", "above", "older_version"),
            ("June-Nix", "ubuntu_22", "above", "under", "not_installed"),
        ],
    },
]

HEADINGS = [
    "MAIL FROM THE CHANGE DESK",
    "WORK ORDER PACKET",
    "FIELD RUNBOOK SHEET",
    "MAINTENANCE MEMO",
    "HANDOFF TRANSCRIPT",
    "CABINET CHECKLIST",
    "CMDB EXPORT NOTE",
    "VENDOR PAGE PASTE PLUS ROSTER",
    "NIGHT BRIDGE FOLLOW UP",
    "INSTALL PACKET COVER SHEET",
]
SITE = [
    "From the change desk at {site}. Change {chg}. Approver {person}. Tag {tag}.",
    "Location {site}; record {chg}; signed {person}; marker {tag}.",
    "Where: {site}. Paper number: {chg}. Name on the form: {person}. Marker: {tag}.",
    "Building {site} holds this job. Reference {chg}. Owner {person}. Marker {tag}.",
    "Sam: {person} writes from {site} under record {chg} and marker {tag}.",
    "Floor location {site}. Ticket {chg}. Contact {person}. Marker {tag}.",
    "Inventory site {site} / record {chg} / contact {person} / marker {tag}.",
    "Posted at {site} by {person}. Record {chg}. Marker {tag}.",
    "Bridge note for {site}. Record {chg} sits with {person}. Marker {tag}.",
    "Cover page site {site}, record {chg}, contact {person}, marker {tag}.",
]
OPEN = [
    "Hello crew. Install the {what} on the listed machines during this window.",
    "Install the {what} on the machines named in this packet.",
    "Install the {what} onto the roster machines before the window closes.",
    "Install the {what} while the maintenance window is open.",
    "Blair: Install the {what} on the roster discussed below.",
    "Install the {what} and compare each machine with the guide in this packet.",
    "Install the {what} using the pasted guide and the roster.",
    "Install the {what} from the retyped vendor page and the roster.",
    "Install the {what} when the day crew picks up this bridge note.",
    "Install the {what} on the roster attached to this cover sheet.",
]
MEDIA = [
    "Media label reads {name} build {version}.",
    "Sleeve text is {name} and the build string is {version}.",
    "The disk face shows {name} with build {version}.",
    "Box end print: {name}, build {version}.",
    "Blair: The media name is {name} and the build is {version}.",
    "Item on the cart: {name}, build {version}.",
    "Package title {name} with build {version} is the one on the cart.",
    "Pasted header names the product {name} and build {version}.",
    "Bridge log names the media {name} build {version}.",
    "Cover names the media {name}, build {version}.",
]
KIND = [
    "The package is catalogued as {kind_cue}.",
    "Catalog text for the package reads {kind_cue}.",
    "Guide banner calls the package {kind_cue}.",
    "Category line on the box: {kind_cue}.",
    "Noel: They agreed the catalog text is {kind_cue}.",
    "Category box on the checklist: {kind_cue}.",
    "Export category text: {kind_cue}.",
    "Vendor banner: {kind_cue}.",
    "Bridge entry for the category: {kind_cue}.",
    "Cover category: {kind_cue}.",
]
MINS = [
    "Before the installer will run, the volume must show {disk} GB free and the machine must have {ram} GB of memory, per the printed guide.",
    "Vendor page lists volume free space as {disk} GB and fitted memory as {ram} GB.",
    "Resource lines from the guide: volume free space {disk} GB; fitted memory {ram} GB.",
    "The guide expects the volume to have {disk} GB free, and it expects fitted memory of {ram} GB, before setup starts.",
    "Pat: From the vendor page the free space figure is {disk} GB and the memory figure is {ram} GB.",
    "Setup refuses to start unless free space is at least {disk} GB and fitted memory is at least {ram} GB on the machine.",
    "Guide figures for this package: {disk} GB free on the volume, and {ram} GB of memory fitted in the machine.",
    "Retyped resource row shows {disk} GB free on the volume and shows {ram} GB of memory in the machine.",
    "Night note copies the guide figures {disk} GB free and {ram} GB of memory.",
    "Cover repeats the guide: {disk} GB free on the volume, with {ram} GB of memory fitted.",
]
REBOOT = [
    "The vendor guide says {reboot_cue}.",
    "Guide sentence on restarts: {reboot_cue}.",
    "Restart section of the guide reads {reboot_cue}.",
    "The printed restart line is {reboot_cue}.",
    "Blair: They quoted the guide as {reboot_cue}.",
    "Restart box quotes {reboot_cue}.",
    "Guide restart text: {reboot_cue}.",
    "Vendor restart line: {reboot_cue}.",
    "Bridge copies this guide sentence: {reboot_cue}.",
    "Cover quotes the guide: {reboot_cue}.",
]
OSES = [
    "Supported platforms, printed from top to bottom, are {os_line}.",
    "Platforms the guide lists, in print order: {os_line}.",
    "Compatibility block print order is {os_line}.",
    "The guide platform order reads {os_line}.",
    "Noel: Quoted platform order: {os_line}.",
    "Platform box, top to bottom: {os_line}.",
    "Pasted platform order: {os_line}.",
    "Vendor platform lines in order: {os_line}.",
    "Bridge copies platform order {os_line}.",
    "Cover lists platforms in print order: {os_line}.",
]
PORT = [
    "Guide row lists socket {port} as {proto} {direction}, and the mark on that row is {mark}.",
    "Socket {port} carries {proto} traffic that is {direction}; the guide mark is {mark}.",
    "Row text: socket {port}, transport {proto}, path {direction}, mark {mark}.",
    "One printed socket line has number {port}, transport word {proto}, path word {direction}, and mark {mark}.",
    "Pat: Quoted socket {port} with transport {proto}, path {direction}, mark {mark}.",
    "Checklist socket {port} / transport {proto} / path {direction} / mark {mark}.",
    "Pasted socket {port} uses transport {proto}, path {direction}, and mark {mark}.",
    "Vendor socket line {port} ({proto}, {direction}) mark {mark}.",
    "Copied socket line number {port} transport {proto} path {direction} mark {mark}.",
    "Cover socket {port} is transport {proto} and path {direction}, with mark {mark}.",
]
HOST = [
    "Asset {name} is recorded as {os} with {disk} GB free and {ram} GB of memory, and the copy status reads {state} on that machine.",
    "Roster name {name} runs {os}; volume free space {disk} GB; fitted memory {ram} GB; copy status reads {state} on that machine.",
    "Machine {name}: platform {os}, volume free space {disk} GB, fitted memory {ram} GB, copy status reads {state} on that machine.",
    "Inventory {name} / {os} / {disk} GB free / {ram} GB memory / copy status reads {state} on that machine.",
    "Sam: Host mention {name}, platform {os}, {disk} GB free, {ram} GB memory, copy status reads {state} on that machine.",
    "Check {name} on platform {os}. Free space on the volume for {name} is {disk} GB. Memory fitted for {name} is {ram} GB. Copy status for {name} reads {state} on that machine.",
    "Export row {name} has platform {os}, shows {disk} GB free, shows {ram} GB of memory, and copy status reads {state} on that machine.",
    "Retyped asset {name} platform {os}; free space {disk} GB; memory {ram} GB; copy status reads {state} on that machine.",
    "Bridge saw {name} as {os} with {disk} GB free and {ram} GB of memory. Copy status for {name} reads {state} on that machine.",
    "Cover roster {name} ({os}) volume {disk} GB free, memory {ram} GB, copy status reads {state} on that machine.",
]
ASIDE = [
    "An earlier request for a printer driver was dropped and is not part of this packet.",
    "The spare console cable stays in the drawer for the next visit.",
    "Badge access is the west door, and the cabinet key is on the hook.",
    "Unrelated patching of the storage array waits for another window.",
    "The call dropped once; the notes above are the retyped portion.",
    "Leave the spare blank panel in the rack.",
    "The export was saved by the night operator before the window.",
    "The vendor page was crooked, so the lines above were retyped by hand.",
    "Day crew can ignore the loose cable on the console cart.",
    "The cover does not replace the vendor page; both are in this packet.",
]
MESS = [
    "Scanned from a paper copy, and a coffee stain covers the corner.",
    "The second page was blank and is omitted.",
    "Handwriting in the margin says see the roster.",
    "Someone paper-clipped a sticky note saying call the owner first.",
    "Audio on the recording was muddy, so this text is the retype.",
    "A box on the form was left empty on purpose.",
    "The export timestamp was stripped by the operator.",
    "A crooked staple was removed before retyping.",
    "The bridge phone cut out near the end.",
    "A duplicate cover was shredded and this one remains.",
]
ORDERS = [
    ["heading", "site", "open", "hosts", "media", "kind", "mins", "reboot", "oses", "ports", "aside"],
    ["heading", "open", "ports", "reboot", "oses", "mins", "kind", "media", "site", "hosts", "aside"],
    ["heading", "site", "media", "kind", "open", "mins", "oses", "reboot", "hosts", "ports", "aside"],
    ["heading", "aside", "hosts", "ports", "oses", "reboot", "mins", "kind", "media", "open", "site"],
    ["heading", "site", "open", "kind", "media", "ports", "hosts", "mins", "reboot", "oses", "aside"],
    ["heading", "open", "site", "oses", "ports", "reboot", "hosts", "mins", "media", "kind", "aside"],
    ["heading", "media", "open", "kind", "hosts", "ports", "mins", "oses", "reboot", "site", "aside"],
    ["heading", "site", "ports", "hosts", "reboot", "oses", "mins", "open", "media", "kind", "aside"],
    ["heading", "open", "aside", "kind", "media", "reboot", "mins", "oses", "ports", "hosts", "site"],
    ["heading", "site", "hosts", "open", "ports", "media", "kind", "oses", "mins", "reboot", "aside"],
]


def blob(seed, n):
    first = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    out = bytearray(first)
    c = 1
    while len(out) < 160:
        out += hashlib.sha256(f"{seed}-{n}-{c}".encode()).digest()
        c += 1
    return bytes(out)


def pick(options, buf, off):
    return options[buf[off] % len(options)]


def shuffled(seed, items):
    arr = list(items)
    buf = blob(seed, 0)
    for i in range(len(arr) - 1, 0, -1):
        j = buf[i] % (i + 1)
        arr[i], arr[j] = arr[j], arr[i]
    return arr


def from_t(tenths):
    if tenths % 10 == 0:
        return tenths // 10
    return tenths / 10


def base_tenths(value):
    return int(round(value * 10))


def under_num(min_v, buf, off):
    base = base_tenths(min_v)
    found = []
    for delta in (5, 10, 15, 25):
        tenths = base - delta
        if tenths <= 0:
            continue
        value = from_t(tenths)
        if value > 0 and value < min_v and value not in BANNED:
            found.append(value)
    if not found:
        return 0.5
    return found[buf[off] % len(found)]


def above_num(min_v, buf, off):
    base = base_tenths(min_v)
    start = 6 + (buf[off] % 20)
    for bump in range(start, start + 15):
        value = from_t(base + bump * 10)
        if value > min_v and value not in BANNED:
            return value
    return from_t(base + 70)


def rel_num(min_v, rel, buf, off):
    if rel == "eq":
        return min_v
    if rel == "above":
        return above_num(min_v, buf, off)
    return under_num(min_v, buf, off)


def fmt(value):
    return json.dumps(value)


def marker_word(index):
    if index < len(SERIAL):
        return SERIAL[index]
    return SERIAL[index % len(SERIAL)] + " " + SERIAL[(index // len(SERIAL)) % len(SERIAL)]


def render(style, view):
    parts = {
        "heading": HEADINGS[style] + " marker " + view["marker"],
        "site": SITE[style].format(site=view["site"], chg=view["chg"], person=view["person"], tag=view["tag"]),
        "open": OPEN[style].format(what=view["what"]),
        "media": MEDIA[style].format(name=view["name"], version=view["version"]),
        "kind": KIND[style].format(kind_cue=view["kind_cue"]),
        "mins": MINS[style].format(disk=view["disk"], ram=view["ram"]),
        "reboot": REBOOT[style].format(reboot_cue=view["reboot_cue"]),
        "oses": OSES[style].format(os_line=view["os_line"]),
        "ports": "\n".join(PORT[style].format(**row) for row in view["ports"]),
        "hosts": "\n".join(HOST[style].format(**row) for row in view["hosts"]),
        "aside": ASIDE[style] + "\n" + MESS[style],
    }
    return "\n\n".join(parts[key] for key in ORDERS[style])


def make_row(seed, index, names):
    buf = blob(seed, index)
    scenario = SCENARIOS[index % len(SCENARIOS)]
    kind = scenario["kind"]
    reboot = scenario["reboot"]
    kind_cue = pick(KIND_CUES[kind], buf, 20)
    reboot_cue = pick(REBOOT_CUES[reboot], buf, 21)
    name = names[index % len(names)]
    version = "%d.%d.%d" % (1 + (buf[0] + index) % 8, buf[1] % 9, (buf[2] + index) % 9)
    min_disk = scenario["min_disk"]
    min_ram = scenario["min_ram"]
    supported = []
    os_cues = []
    for slot, os_name in enumerate(scenario["oses"]):
        supported.append(os_name)
        os_cues.append(pick(OS_CUES[os_name], buf, 40 + slot))
    port_view = []
    port_facts = []
    for slot, (port, proto, direction, necessity) in enumerate(scenario["ports"]):
        port_view.append({
            "port": fmt(port),
            "proto": pick(PROTO_CUES[proto], buf, 60 + slot),
            "direction": pick(DIR_CUES[direction], buf, 70 + slot),
            "mark": pick(NEC_CUES[necessity], buf, 80 + slot),
        })
        port_facts.append({
            "port": port,
            "protocol": proto,
            "direction": direction,
            "necessity": necessity,
        })
    host_view = []
    host_facts = []
    letters = "abcde"
    for slot, (stem, os_name, disk_rel, ram_rel, state) in enumerate(scenario["hosts"]):
        disk = rel_num(min_disk, disk_rel, buf, 90 + slot)
        ram = rel_num(min_ram, ram_rel, buf, 110 + slot)
        hostname = "%s-%s" % (stem, letters[slot])
        host_view.append({
            "name": hostname,
            "os": pick(OS_CUES[os_name], buf, 120 + slot),
            "disk": fmt(disk),
            "ram": fmt(ram),
            "state": pick(STATE_CUES[state], buf, 130 + slot),
        })
        host_facts.append({
            "hostname": hostname,
            "os": os_name,
            "free_disk_gb": disk,
            "ram_gb": ram,
            "installed_state": state,
        })
    change = 20000 + ((buf[8] << 8) | buf[9]) % 30000
    used_ports = {item["port"] for item in port_facts}
    while change in used_ports:
        change += 1
    view = {
        "marker": marker_word(index),
        "site": SITES[(buf[4] + index) % len(SITES)],
        "person": PEOPLE[(buf[5] + index) % len(PEOPLE)],
        "tag": TAGS[(buf[6] + index) % len(TAGS)],
        "chg": "CHG-%d" % change,
        "what": WHAT[kind],
        "name": name,
        "version": version,
        "kind_cue": kind_cue,
        "disk": fmt(min_disk),
        "ram": fmt(min_ram),
        "reboot_cue": reboot_cue,
        "os_line": " then ".join(os_cues),
        "ports": port_view,
        "hosts": host_view,
    }
    facts = {
        "software_name": name,
        "version": version,
        "kind": kind,
        "min_disk_gb": min_disk,
        "min_ram_gb": min_ram,
        "reboot_policy": reboot,
        "supported_os": supported,
        "ports": port_facts,
        "hosts": host_facts,
    }
    text = render(index % 10, view)
    return {
        "id": "v-t342-%02d" % index,
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    names = shuffled(args.seed, NAMES)
    for index in range(args.per_task):
        row = make_row(args.seed, index, names)
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
