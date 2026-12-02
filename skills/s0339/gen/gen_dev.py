import argparse
import hashlib
import json

SITES = [
    "Harbor Supply Co", "Northgate Clinic", "Riverbend Credit Union", "Oakfield Logistics",
    "Summit Dental Group", "Lakeview Library", "Cedar Ridge Foods", "Pinecrest Realty",
]
SEG_NAMES = [
    "Front Office", "Warehouse Floor", "Lab Annex", "Branch Link", "Data Room",
    "Dock Office", "Clinic Wing", "Remote Depot", "Teller Line", "Storage Yard",
]
DEVICES = ["router", "switch", "hub", "controller", "multiplexer"]
DEVICE_CUE = {
    "router": "router", "switch": "switch", "hub": "hub",
    "controller": "controller", "multiplexer": "multiplexer",
}
PURPOSES = ["installation", "testing"]
PURPOSE_CUE = {"installation": "new installation", "testing": "acceptance testing"}
SCOPES = ["LAN", "WAN"]
SCOPE_CUE = {"LAN": "LAN", "WAN": "WAN"}


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(seq, seed, n, k):
    return seq[h(seed, n, k) % len(seq)]


def fmt_num(v, seed, n, k):
    if v >= 1000 and h(seed, n, k) % 2 == 0:
        return f"{v:,}"
    return str(v)


def make_row(seed, n, idx):
    site = pick(SITES, seed, n, 0)
    purpose = PURPOSES[(h(seed, n, 1) + idx) % 2]
    nseg = 2 + (h(seed, n, 2) % 3)
    segments = []
    used_names = set()
    for j in range(nseg):
        name = SEG_NAMES[(h(seed, n, 10 + j) + j) % len(SEG_NAMES)]
        if name in used_names:
            name = f"{name} {j + 1}"
        used_names.add(name)
        dev = DEVICES[(h(seed, n, 20 + j) + j) % len(DEVICES)]
        scope = SCOPES[h(seed, n, 30 + j) % 2]
        hosts = 1 + (h(seed, n, 40 + j) % 200)
        vlan = 2 + (h(seed, n, 50 + j) % 4000)
        segments.append({
            "segment_name": name, "device_type": dev, "link_scope": scope,
            "hosts_required": hosts, "vlan_id": vlan,
        })

    lines = []
    style = h(seed, n, 60) % 2
    if style == 0:
        lines.append(f"Network work order for {site}. Job type: {PURPOSE_CUE[purpose]}.")
    else:
        lines.append(f"{site} - work order. This is a {PURPOSE_CUE[purpose]} job covering the segments below.")
    lines.append("Segment | Equipment | Link | Hosts needed | VLAN")
    for j, s in enumerate(segments):
        hosts_txt = fmt_num(s["hosts_required"], seed, n, 70 + j)
        lines.append(
            f"{s['segment_name']} | {DEVICE_CUE[s['device_type']]} | "
            f"{SCOPE_CUE[s['link_scope']]} | {hosts_txt} hosts | VLAN {s['vlan_id']}"
        )
    if h(seed, n, 80) % 2 == 0:
        lines.append("Techs: please record the parameter sheet for each segment.")
    else:
        lines.append("Return the parameter sheet with subnet and step for every segment.")
    text = "\n".join(lines)

    facts = {"site": site, "purpose": purpose, "segments": segments}
    return {
        "id": f"d-s{seed}-t339-{n:02d}",
        "sample_no": 339,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for i in range(args.per_task):
        row = make_row(args.seed, i, i)
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
