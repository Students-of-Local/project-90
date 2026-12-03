import argparse
import hashlib
import json

CONTROLLERS = [
    "Line Four Controller",
    "Cell Two Robot Unit",
    "Paint Shop Controller",
    "Assembly Bay Six Controller",
    "Palletizer Unit B",
]

PROG_NAMES = [
    "weld_seq_a.job", "pick_route_b.prog", "palletize_c.job", "deburr_path.prog",
    "home_return.job", "spot_weld_d.prog", "transfer_e.job", "inspect_cycle.prog",
]
PARAM_NAMES = [
    "servo_gain.cfg", "tool_offset.param", "speed_limits.config", "axis_calib.param",
    "joint_limits.cfg", "io_map.config", "payload_set.param", "zone_limits.cfg",
]

KIND_CUES = {
    "program": ["program", "prog", "job"],
    "parameter": ["parameter", "param", "config"],
}
CHECK_CUES = {
    "yes": ["checksum ok", "checksum match"],
    "no": ["checksum fail", "checksum mismatch"],
}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_size(v, n, seed):
    # v is a float kb value; sometimes write with thousands comma
    whole = int(v)
    if whole >= 1000 and h(seed, n, "comma") % 2 == 0:
        frac = f"{v:.2f}"
        ip, fp = frac.split(".")
        return f"{int(ip):,}.{fp}"
    return f"{v:.2f}".rstrip("0").rstrip(".") if v != int(v) else str(int(v))


def make_row(seed, n):
    ctrl = pick(CONTROLLERS, seed, n, "ctrl")
    count = 2 + h(seed, n, "count") % 4
    items = []
    used = set()
    for i in range(count):
        kind = "program" if (h(seed, n, f"kind{i}") % 3) != 0 else "parameter"
        pool = PROG_NAMES if kind == "program" else PARAM_NAMES
        name = pick(pool, seed, n, f"name{i}")
        if name in used:
            name = name.replace(".", f"_{i}.")
        used.add(name)
        size = round(0.5 + (h(seed, n, f"size{i}") % 60000) / 100.0, 2)
        rev = 1 + h(seed, n, f"rev{i}") % 9
        ok = "no" if h(seed, n, f"ok{i}") % 4 == 0 else "yes"
        items.append({"name": name, "kind": kind, "size_kb": size,
                      "revision": rev, "checksum_ok": ok})

    # build input text
    style = h(seed, n, "style") % 2
    lines = []
    if style == 0:
        lines.append(f"Controller inventory: {ctrl}")
    else:
        lines.append(f"Backup audit for {ctrl} (listing follows)")
    for i, it in enumerate(items):
        kcue = pick(KIND_CUES[it["kind"]], seed, n, f"kc{i}")
        ccue = pick(CHECK_CUES[it["checksum_ok"]], seed, n, f"cc{i}")
        size_txt = fmt_size(it["size_kb"], n + i, seed)
        abbrev = "rev" if h(seed, n, f"ab{i}") % 2 == 0 else "revision"
        lines.append(
            f"- {it['name']}: {kcue} file, {size_txt} KB, {abbrev} {it['revision']}, {ccue}"
        )
    text = "\n".join(lines)

    facts = {"controller": ctrl, "items": items}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    for n in range(args.per_task):
        text, facts = make_row(seed, n)
        row = {
            "id": f"d-s{seed}-t427-{n:02d}",
            "sample_no": 427,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
