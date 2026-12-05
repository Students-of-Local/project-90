import argparse
import hashlib
import json
import sys

TASK_ID = "4056"

GAUGES = [
    ("35mm", ["35mm", "35 mm", "4-perf"], "KJ"),
    ("16mm", ["16mm", "16 mm"], "KS"),
]

CLIP_NAMES = [
    "Harbor Wide", "Dock Insert", "Pier Cutaway", "Rail Yard", "Mill Pond",
    "Weir Gate", "Quarry Pan", "Ferry Slip", "Bridge Low", "Orchard Tilt",
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seed, n, salt, options):
    return options[h(seed, n, salt) % len(options)]


def fmt_tc(f, fps):
    ff = f % fps
    s = f // fps
    return f"{(s // 3600) % 24:02d}:{(s // 60) % 60:02d}:{s % 60:02d}:{ff:02d}"


def fmt_key(prefix, feet, frames, fpf):
    # feet and frames derived from absolute frame count
    f = feet * fpf + frames
    ft = f // fpf
    fr = f % fpf
    return f"{prefix} 23 {ft:04d}+{fr:02d}"


def build(seed, n):
    gauge_name, cues, prefix = pick(seed, n, "g", GAUGES)
    fpf = 16 if gauge_name == "35mm" else 40
    fps = pick(seed, n, "fps", [24, 25])
    count = 2 + (h(seed, n, "cnt") % 3)
    clips = []
    base_feet = 100 + (h(seed, n, "base") % 400)
    for i in range(count):
        name = pick(seed, n, f"name{i}", CLIP_NAMES) + f" {i + 1:02d}"
        tc_start = 3600 * (1 + (h(seed, n, f"tch{i}") % 9)) * fps + (h(seed, n, f"tcf{i}") % (fps * 60))
        length = 1 + (h(seed, n, f"len{i}") % (fps * 8))
        key_start = (base_feet + i * 30) * fpf + (h(seed, n, f"kf{i}") % fpf)
        key_len = length
        if h(seed, n, f"bad{i}") % 4 == 0:
            key_len = length + 1 + (h(seed, n, f"bd{i}") % 3)
        tc_in = fmt_tc(tc_start, fps)
        tc_out = fmt_tc(tc_start + length, fps)
        key_in = fmt_key(prefix, key_start // fpf, key_start % fpf, fpf)
        key_out = fmt_key(prefix, (key_start + key_len) // fpf, (key_start + key_len) % fpf, fpf)
        clips.append({
            "clip": name, "tc_in": tc_in, "tc_out": tc_out,
            "key_in": key_in, "key_out": key_out,
        })
    cue = pick(seed, n, "cue", cues)
    lines = [f"Conform cut list. Gauge: {cue}. Timecode: {fps} fps."]
    for c in clips:
        lines.append(f"{c['clip']} | TC {c['tc_in']} to {c['tc_out']} | KN {c['key_in']} to {c['key_out']}")
    text = "\n".join(lines)
    facts = {"gauge": gauge_name, "fps": fps, "clips": clips}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{TASK_ID}-{n:02d}",
            "sample_no": 730,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
