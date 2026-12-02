import argparse
import hashlib
import json

FAMILY = "s0346"
TASK_SAMPLE = 346

CHANGE_TYPES = [
    ("new_installation", ["new installation", "installed new", "newly installed"]),
    ("configuration_change", ["configuration change", "reconfigured", "config change"]),
    ("hardware_replacement", ["hardware replacement", "replaced", "swapped out"]),
]
DEVICE_TYPES = [
    ("router", ["router"]),
    ("switch", ["switch"]),
    ("firewall", ["firewall"]),
    ("access_point", ["access point", "wireless AP"]),
]
SITES = ["Harbor Point Annex", "Northfield Depot", "Cedar Ridge Office", "Lakeside Campus",
         "Riverbend Plant", "Westgate Branch", "Oakmont Lab", "Summit Warehouse"]
PREFIX = {"router": "rtr", "switch": "sw", "firewall": "fw", "access_point": "ap"}
SITE_CODE = ["north", "south", "east", "west", "hq", "lab", "dock", "annex"]


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(seq, seed, n, tag):
    return seq[h(seed, n, tag) % len(seq)]


def make_row(seed, n):
    ct, ct_cues = pick(CHANGE_TYPES, seed, n, "ct")
    dt, dt_cues = pick(DEVICE_TYPES, seed, n, "dt")
    dt_cue = pick(dt_cues, seed, n, "dtcue")
    ct_cue = pick(ct_cues, seed, n, "ctcue")
    site = pick(SITES, seed, n, "site")
    code = pick(SITE_CODE, seed, n, "code")
    num = h(seed, n, "num") % 90 + 1
    device_name = f"{PREFIX[dt]}-{code}-{num:02d}"
    o1 = 10 + h(seed, n, "o1") % 180
    ip = f"10.{h(seed, n, 'o2') % 250 + 1}.{h(seed, n, 'o3') % 250 + 1}.{h(seed, n, 'o4') % 250 + 1}"
    vlan = h(seed, n, "vlan") % 4000 + 1
    ports = pick([8, 12, 16, 24, 48], seed, n, "ports")
    users = h(seed, n, "users") % 200
    month = h(seed, n, "mon") % 12 + 1
    day = h(seed, n, "day") % 28 + 1
    year = 2025 + h(seed, n, "yr") % 2
    date = f"{year}-{month:02d}-{day:02d}"
    style = h(seed, n, "style") % 3
    if style == 0:
        text = (f"Ticket: {ct_cue} of {dt_cue} {device_name} at {site}. "
                f"Management IP {ip}, VLAN {vlan}, {ports} ports, {users} users affected. Change date {date}.")
    elif style == 1:
        text = (f"Change record. Site: {site}. Device: {device_name} ({dt_cue}). Action: {ct_cue}.\n"
                f"IP {ip} / VLAN {vlan} / ports {ports} / users affected {users} / date {date}")
    else:
        text = (f"Please document that the {dt_cue} {device_name} was {ct_cue} at {site} on {date}. "
                f"It uses management address {ip} on VLAN {vlan}, has {ports} ports, and affects {users} users.")
    facts = {
        "change_type": ct,
        "device_name": device_name,
        "device_type": dt,
        "site": site,
        "ip_address": ip,
        "vlan_id": vlan,
        "port_count": ports,
        "users_affected": users,
        "change_date": date,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = make_row(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{TASK_SAMPLE}-{n:02d}",
            "sample_no": TASK_SAMPLE,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
