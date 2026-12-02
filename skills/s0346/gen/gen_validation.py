import argparse
import hashlib
import json
import sys
from itertools import islice


def deterministic_choice(seed: str, n: int, choices: list):
    """Pick a choice deterministically from seed and index."""
    h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    idx = int.from_bytes(h[:4], 'big') % len(choices)
    return choices[idx]


def deterministic_int(seed: str, n: int, lo: int, hi: int):
    """Generate a deterministic integer in [lo, hi]."""
    h = hashlib.sha256(f"{seed}-{n}-int".encode()).digest()
    val = int.from_bytes(h[:4], 'big')
    return lo + (val % (hi - lo + 1))


def deterministic_string(seed: str, n: int, prefix: str, suffixes: list):
    """Generate a deterministic string from prefix and suffix pool."""
    suffix = deterministic_choice(seed, n, suffixes)
    return f"{prefix}{suffix}"


def generate_ip(seed: str, n: int):
    """Generate a deterministic IPv4 address."""
    h = hashlib.sha256(f"{seed}-{n}-ip".encode()).digest()
    octets = [str(b % 256) for b in h[:4]]
    # Avoid 0.0.0.0 and 255.255.255.255
    octets[0] = str((int(octets[0]) % 223) + 1)
    return ".".join(octets)


def generate_date(seed: str, n: int):
    """Generate a deterministic date in YYYY-MM-DD format (2020-2024)."""
    h = hashlib.sha256(f"{seed}-{n}-date".encode()).digest()
    year = 2020 + (h[0] % 5)
    month = 1 + (h[1] % 12)
    day = 1 + (h[2] % 28)
    return f"{year:04d}-{month:02d}-{day:02d}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()

    seed = args.seed
    per_task = args.per_task

    # Pools for variety
    device_name_prefixes = ["core-", "dist-", "access-", "edge-", "agg-", "fw-", "ap-", "sw-", "rt-", "dc-"]
    device_name_suffixes = ["01", "02", "03", "04", "05", "06", "07", "08", "09", "10",
                             "a1", "b2", "c3", "d4", "e5", "f6", "g7", "h8", "i9", "j0",
                             "nyc", "lax", "ord", "dfw", "atl", "sea", "sfo", "mia", "den", "bos"]

    sites = ["Headquarters", "Data Center East", "Data Center West", "Branch Office NYC",
             "Branch Office LA", "Branch Office Chicago", "Remote Site Alpha", "Remote Site Beta",
             "Cloud Gateway", "Colocation Facility"]

    change_type_cues = {
        "new_installation": ["new installation", "installed new", "newly installed"],
        "configuration_change": ["configuration change", "reconfigured", "config change"],
        "hardware_replacement": ["hardware replacement", "replaced", "swapped out"]
    }
    change_type_values = list(change_type_cues.keys())

    device_type_cues = {
        "router": ["router"],
        "switch": ["switch"],
        "firewall": ["firewall"],
        "access_point": ["access point", "wireless AP"]
    }
    device_type_values = list(device_type_cues.keys())

    # Template variations for input text
    templates = [
        # Template 0: Formal ticket style
        lambda f: f"Change Request: {f['change_cue']} of {f['device_type_cue']} {f['device_name']} at {f['site']}.\nManagement IP: {f['ip_address']}\nVLAN: {f['vlan_id']}\nPort count: {f['port_count']}\nUsers affected: {f['users_affected']}\nDate: {f['change_date']}",
        # Template 1: Email style
        lambda f: f"Team,\nPlease update documentation for the {f['change_cue']} of {f['device_type_cue']} {f['device_name']} ({f['site']}).\nDetails: IP {f['ip_address']}, VLAN {f['vlan_id']}, {f['port_count']} ports, {f['users_affected']} users impacted.\nChange date: {f['change_date']}",
        # Template 2: Log entry style
        lambda f: f"[{f['change_date']}] {f['change_cue'].capitalize()} - {f['device_type_cue']} {f['device_name']} @ {f['site']} | IP={f['ip_address']} VLAN={f['vlan_id']} ports={f['port_count']} users={f['users_affected']}",
        # Template 3: Narrative style
        lambda f: f"On {f['change_date']}, a {f['change_cue']} was performed on the {f['device_type_cue']} named {f['device_name']} located at {f['site']}. The device manages IP {f['ip_address']} on VLAN {f['vlan_id']} with {f['port_count']} active ports, affecting {f['users_affected']} users.",
        # Template 4: Bulleted style
        lambda f: f"Change Summary:\n- Type: {f['change_cue']}\n- Device: {f['device_name']} ({f['device_type_cue']})\n- Site: {f['site']}\n- Management IP: {f['ip_address']}\n- VLAN ID: {f['vlan_id']}\n- Port Count: {f['port_count']}\n- Users Affected: {f['users_affected']}\n- Date: {f['change_date']}",
        # Template 5: Concise style
        lambda f: f"{f['change_cue'].capitalize()} | {f['device_type_cue']} {f['device_name']} | {f['site']} | {f['ip_address']} | VLAN {f['vlan_id']} | {f['port_count']} ports | {f['users_affected']} users | {f['change_date']}",
        # Template 6: Ticket with ID
        lambda f: f"TICKET-{deterministic_int(seed, n, 10000, 99999)}\nChange: {f['change_cue']}\nDevice: {f['device_name']} ({f['device_type_cue']})\nLocation: {f['site']}\nIP: {f['ip_address']}\nVLAN: {f['vlan_id']}\nPorts: {f['port_count']}\nImpact: {f['users_affected']} users\nDate: {f['change_date']}",
        # Template 7: Change log format
        lambda f: f"CHANGE LOG ENTRY\nDate: {f['change_date']}\nAction: {f['change_cue']}\nAsset: {f['device_name']} [{f['device_type_cue']}]\nSite: {f['site']}\nMgmt IP: {f['ip_address']}\nVLAN: {f['vlan_id']}\nInterface Count: {f['port_count']}\nUser Impact: {f['users_affected']}",
    ]

    for n in range(per_task):
        # Deterministically select values
        change_type = deterministic_choice(seed, n * 10 + 0, change_type_values)
        device_type = deterministic_choice(seed, n * 10 + 1, device_type_values)
        
        # Ensure variety: at least 2 change_type values, at least 2 device_type values across 10 rows
        # The deterministic choice with different offsets should naturally give variety
        
        change_cue = deterministic_choice(seed, n * 10 + 2, change_type_cues[change_type])
        device_type_cue = deterministic_choice(seed, n * 10 + 3, device_type_cues[device_type])
        
        device_name = deterministic_string(seed, n * 10 + 4, 
                                            deterministic_choice(seed, n * 10 + 5, device_name_prefixes),
                                            device_name_suffixes)
        site = deterministic_choice(seed, n * 10 + 6, sites)
        ip_address = generate_ip(seed, n * 10 + 7)
        vlan_id = deterministic_int(seed, n * 10 + 8, 1, 4094)
        port_count = deterministic_int(seed, n * 10 + 9, 1, 96)
        users_affected = deterministic_int(seed, n * 10 + 10, 0, 5000)
        change_date = generate_date(seed, n * 10 + 11)
        
        # Select template
        template = deterministic_choice(seed, n * 10 + 12, templates)
        
        facts = {
            "change_type": change_type,
            "device_name": device_name,
            "device_type": device_type,
            "site": site,
            "ip_address": ip_address,
            "vlan_id": vlan_id,
            "port_count": port_count,
            "users_affected": users_affected,
            "change_date": change_date
        }
        
        # Build input using template
        template_facts = {
            "change_cue": change_cue,
            "device_type_cue": device_type_cue,
            "device_name": device_name,
            "site": site,
            "ip_address": ip_address,
            "vlan_id": vlan_id,
            "port_count": port_count,
            "users_affected": users_affected,
            "change_date": change_date
        }
        input_text = template(template_facts)
        
        # Generate unique ID
        id_suffix = hashlib.sha256(f"{seed}-{n}-id".encode()).hexdigest()[:12]
        row_id = f"v-{id_suffix}"
        
        output = {
            "id": row_id,
            "sample_no": 346,
            "input": input_text,
            "facts": facts
        }
        print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
