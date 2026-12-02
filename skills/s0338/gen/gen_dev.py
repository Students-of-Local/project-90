import argparse
import hashlib
import json
import sys


def h(seed, n, salt=""):
    return hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()


def pick(seq, digest, idx):
    return seq[digest[idx % len(digest)] % len(seq)]


NAMES = [
    "WAN Backbone Upgrade 2026",
    "Data Center Spine-Leaf Refresh",
    "Campus Wi-Fi Expansion Phase 2",
    "Edge Router Consolidation",
    "Branch Office SD-WAN Rollout",
    "Core Firewall Migration",
    "Fiber Metro Ring Restoration",
    "Load Balancer Modernization",
    "VPN Gateway Replacement",
    "Network Segmentation Project",
]


def build(seed, n):
    d = h(seed, n)
    name = NAMES[(d[0] + n) % len(NAMES)]
    bac = 50000 + (d[1] * 997) % 200000
    bac = (bac // 1000) * 1000
    # choose EV, PV, AC variants to cover statuses
    mode = n % 4
    pv = (bac * (30 + d[2] % 50)) // 100
    if mode == 0:
        ev = pv + (bac * (1 + d[3] % 10)) // 100
        ac = (ev * (70 + d[4] % 20)) // 100
    elif mode == 1:
        ev = pv - (bac * (1 + d[3] % 10)) // 100
        ac = (ev * (105 + d[4] % 25)) // 100
    elif mode == 2:
        ev = pv
        ac = ev
    else:
        ev = pv + (bac * (1 + d[3] % 5)) // 100
        ac = (ev * (100 + d[4] % 30)) // 100
    ev = max(ev, 1000)
    ac = max(ac, 1000)
    pv = max(pv, 1000)
    return name, pv, ev, ac, bac


def fmt(x):
    return f"{x:,}"


def make_input(seed, n, name, pv, ev, ac, bac):
    d = h(seed, n, "fmt")
    style = d[0] % 3
    if style == 0:
        return (f"Project: {name}. Planned value ${fmt(pv)}, earned value ${fmt(ev)}, "
                f"actual cost ${fmt(ac)}, budget at completion ${fmt(bac)}. "
                f"Prepare the cost and schedule control summary.")
    if style == 1:
        return (f"Status report for the network project {name}: PV {pv}, EV {ev}, AC {ac}, "
                f"BAC {bac}. Monitor cost and schedule variance.")
    return (f"Please review {name}. The baseline budget (BAC) is {fmt(bac)} and to date the "
            f"planned value is {fmt(pv)}, earned value {fmt(ev)} and actual cost {fmt(ac)}.")


def rows(seed, per_task):
    out = []
    for n in range(per_task):
        name, pv, ev, ac, bac = build(seed, n)
        text = make_input(seed, n, name, pv, ev, ac, bac)
        facts = {
            "project_name": name,
            "planned_value": float(pv),
            "earned_value": float(ev),
            "actual_cost": float(ac),
            "budget_at_completion": float(bac),
        }
        out.append({
            "id": f"d-s{seed}-t338-{n:02d}",
            "sample_no": 338,
            "input": text,
            "facts": facts,
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for row in rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
