import argparse
import hashlib
import json

TASK_STATEMENT = "Record maintenance information, including test results, material usage, and repairs made."

UNIT_PREFIXES = ["CV", "VL", "CT", "FV"]
TEST_NAMES = ["Seat leakage", "Body pressure hold", "Stroke timing", "Actuator response", "Packing torque", "Signal calibration"]
MATERIALS = ["Gasket set", "Packing ring", "Diaphragm kit", "Spring assembly", "O-ring pack", "Seat insert", "Lubricant tube"]
REPAIRS = ["Replaced actuator diaphragm", "Resealed bonnet flange", "Replaced positioner filter", "Rebuilt stem packing", "Replaced limit switch", "Cleaned seat assembly"]
COMPLETED_CUES = {"yes": ["completed", "done", "finished"], "no": ["not completed", "pending", "deferred"]}


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def make_row(seed, sample_no, idx):
    key = f"{seed}-{sample_no}-{idx}"
    rnd = lambda salt, mod: h(seed, idx + 1000 * sample_no, salt) % mod
    unit_prefix = pick(UNIT_PREFIXES, seed, idx, "u")
    unit_id = f"{unit_prefix}-{1000 + rnd('uid', 8999)}"
    n_tests = 1 + rnd("nt", 3)
    n_mats = 1 + rnd("nm", 3)
    n_reps = 1 + rnd("nr", 2)

    tests = []
    for t in range(n_tests):
        name = pick(TEST_NAMES, seed, idx * 10 + t, "tn")
        limit = 5 + rnd(f"lim{t}", 40)
        # alternate pass/fail boundaries, including exact equality
        mode = rnd(f"mode{t}", 3)
        if mode == 0:
            reading = limit
        elif mode == 1:
            reading = max(0, limit - 1 - rnd(f"rd{t}", 5))
        else:
            reading = limit + 1 + rnd(f"rd2{t}", 6)
        tests.append({"test_name": name, "reading": reading, "limit": limit})

    mats = []
    for m in range(n_mats):
        mat = pick(MATERIALS, seed, idx * 10 + m, "mt")
        qty = 1 + rnd(f"q{m}", 1500 if m == 0 else 12)
        mats.append({"material": mat, "quantity": qty})

    reps = []
    for r in range(n_reps):
        rep = pick(REPAIRS, seed, idx * 10 + r, "rp")
        comp = "yes" if rnd(f"c{r}", 2) == 0 else "no"
        reps.append({"repair": rep, "completed": comp})

    facts = {"unit_id": unit_id, "tests": tests, "materials": mats, "repairs": reps}

    # Build input as a realistic work record with varied layout.
    layout = rnd("layout", 3)
    lines = []
    fmt_num = lambda v, salt: f"{v:,}" if (v >= 1000 and h(seed, idx, salt) % 2 == 0) else str(v)
    if layout == 0:
        lines.append(f"Maintenance work record, unit {unit_id}")
        lines.append("Test log:")
        for t in tests:
            lines.append(f"  {t['test_name']} | reading {t['reading']} | acceptance limit {t['limit']} (pass if at or under limit)")
        lines.append("Materials drawn from stores:")
        for m in mats:
            lines.append(f"  {m['material']} qty {fmt_num(m['quantity'], 'mq')}")
        lines.append("Repair status:")
        for r in reps:
            cue = pick(COMPLETED_CUES[r["completed"]], seed, idx, "cue" + r["completed"])
            lines.append(f"  {r['repair']} - {cue}")
    elif layout == 1:
        parts = [f"Work record for {unit_id}."]
        tparts = [f"{t['test_name']} read {t['reading']} against a limit of {t['limit']}" for t in tests]
        parts.append("Tests: " + "; ".join(tparts) + ".")
        mparts = [f"{fmt_num(m['quantity'], 'mq2')} of {m['material']}" for m in mats]
        parts.append("Materials used: " + ", ".join(mparts) + ".")
        rparts = []
        for r in reps:
            cue = pick(COMPLETED_CUES[r["completed"]], seed, idx, "cue2" + r["completed"])
            rparts.append(f"{r['repair']} ({cue})")
        parts.append("Repairs: " + "; ".join(rparts) + ".")
        lines.append(" ".join(parts))
    else:
        lines.append("Packet of short documents:")
        lines.append(f"Doc A - valve unit ID {unit_id}")
        for t in tests:
            lines.append(f"Doc B - {t['test_name']}: measured {t['reading']}, max allowed {t['limit']}")
        for m in mats:
            lines.append(f"Doc C - issued {fmt_num(m['quantity'], 'mq3')} units of {m['material']}")
        for r in reps:
            cue = pick(COMPLETED_CUES[r["completed"]], seed, idx, "cue3" + r["completed"])
            lines.append(f"Doc D - {r['repair']}: {cue}")

    text = "\n".join(lines)
    return {
        "id": f"d-s{seed}-t1329-{idx:02d}",
        "sample_no": sample_no,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    sample_no = 1329
    for i in range(args.per_task):
        row = make_row(args.seed, sample_no, i)
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
