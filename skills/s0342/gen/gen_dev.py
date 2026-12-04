import argparse
import hashlib
import json
import sys

FAMILY = "s0342"
TASK_ID = "18997"
SAMPLES = [342]

PACKAGES = [
    ("Northgate Edge Firewall", "firewall"),
    ("ClearGuard AV", "antivirus"),
    ("TunnelLink VPN", "vpn_client"),
    ("NetPulse Agent", "monitoring_agent"),
    ("PacketScope Utility", "network_utility"),
]
CATEGORY_CUE = {
    "firewall": "firewall",
    "antivirus": "antivirus",
    "vpn_client": "VPN client",
    "monitoring_agent": "monitoring agent",
    "network_utility": "network utility",
}
OS_NAMES = ["windows", "linux", "macos"]
OS_CUE = {"windows": "Windows", "linux": "Linux", "macos": "macOS"}
BUILD_CUE = {"windows": "Windows build", "linux": "Linux build", "macos": "macOS build"}
HOST_PREFIX = {"windows": "ws", "linux": "srv", "macos": "mac"}
SECURITY_CATS = {"firewall", "antivirus", "vpn_client"}


def draw(seed, n, mod):
    h = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()
    return int(h, 16) % mod


def version(seed, n, salt, major_base):
    a = draw(seed, n * 7 + salt, 3) + major_base
    b = draw(seed, n * 11 + salt, 10)
    c = draw(seed, n * 13 + salt, 10)
    return f"{a}.{b}.{c}"


def make_case(seed, n):
    ticket = f"CHG-{4000 + draw(seed, n, 900)}"
    count = 2 + draw(seed, n * 3, 3)
    items = []
    for i in range(count):
        pkg, cat = PACKAGES[draw(seed, n * 17 + i, len(PACKAGES))]
        host_os = OS_NAMES[draw(seed, n * 19 + i, 3)]
        build_os = host_os if draw(seed, n * 23 + i, 4) != 0 else OS_NAMES[(OS_NAMES.index(host_os) + 1) % 3]
        host = f"{HOST_PREFIX[host_os]}-{draw(seed, n * 29 + i, 90) + 10}"
        req = version(seed, n, 100 + i, 3)
        if draw(seed, n * 31 + i, 3) == 0:
            inst = "none"
        else:
            inst = version(seed, n, 200 + i, 3)
        items.append({
            "host": host,
            "package": pkg,
            "category": cat,
            "host_os": host_os,
            "installer_platform": build_os,
            "installed_version": inst,
            "required_version": req,
        })
    facts = {"ticket": ticket, "items": items}
    return facts


def render(facts, style):
    lines = []
    if style == 0:
        lines.append(f"Change ticket {facts['ticket']} - software install work order.")
        lines.append("Host | Package | Kind | Host OS | Installer | Installed | Required")
        for it in facts["items"]:
            lines.append(
                f"{it['host']} | {it['package']} | {CATEGORY_CUE[it['category']]} | "
                f"{OS_CUE[it['host_os']]} | {BUILD_CUE[it['installer_platform']]} | "
                f"installed {it['installed_version']} | required {it['required_version']}"
            )
    elif style == 1:
        lines.append(f"Work order for {facts['ticket']}. Please deploy the following packages.")
        for it in facts["items"]:
            lines.append(
                f"On host {it['host']} (running {OS_CUE[it['host_os']]}), install the "
                f"{CATEGORY_CUE[it['category']]} package {it['package']} built as "
                f"{BUILD_CUE[it['installer_platform']]}. Installed version: {it['installed_version']}. "
                f"Required version: {it['required_version']}."
            )
    else:
        lines.append(f"Packet ref {facts['ticket']}")
        for it in facts["items"]:
            lines.append(f"-- Item --")
            lines.append(f"Host: {it['host']}")
            lines.append(f"OS: {OS_CUE[it['host_os']]}")
            lines.append(f"Package: {it['package']} ({CATEGORY_CUE[it['category']]})")
            lines.append(f"Installer build: {BUILD_CUE[it['installer_platform']]}")
            lines.append(f"Current: {it['installed_version']}  Target: {it['required_version']}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    for sn in SAMPLES:
        for n in range(args.per_task):
            facts = make_case(args.seed, n)
            style = draw(args.seed, n * 37, 3)
            text = render(facts, style)
            row = {
                "id": f"d-s{args.seed}-t{TASK_ID}-{n:02d}",
                "sample_no": sn,
                "input": text,
                "facts": facts,
            }
            out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
