import argparse
import hashlib
import json

FAMILY = "s0730"
SAMPLE_NO = 730
TASK_TAG = "t730"

ROLL_NAMES = ["Roll A014", "Roll B007", "Roll C112", "Reel D03", "Roll E220 Harbor Supply Co", "Roll F005"]
PREFIXES = ["KJ23", "RT05", "MX17", "QP88", "LN40", "ZB09"]
CLIP_STEMS = ["A014", "B007", "C112", "D03", "E220", "F005"]


def h(seed, n, k=0):
    d = hashlib.sha256(f"{seed}-{n}-{k}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def pick(seq, seed, n, k=0):
    return seq[h(seed, n, k) % len(seq)]


def fmt_key(prefix, foot, frame):
    return f"{prefix} {foot:04d}+{frame:02d}"


def fmt_tc(fr, h_, m, s, f):
    return f"{h_:02d}:{m:02d}:{s:02d}:{f:02d}"


def build(seed, n):
    fps = 24 if h(seed, n, 1) % 2 == 0 else 25
    roll = pick(ROLL_NAMES, seed, n, 2)
    prefix = pick(PREFIXES, seed, n, 3)
    stem = pick(CLIP_STEMS, seed, n, 4)
    n_clips = 2 + (h(seed, n, 5) % 3)
    clips = []
    foot = 300 + (h(seed, n, 6) % 500)
    tc_h = 1 + (h(seed, n, 7) % 9)
    tc_m = h(seed, n, 8) % 50
    for i in range(n_clips):
        k = 10 + i * 4
        f_in = h(seed, n, k) % 16
        length = 1 + (h(seed, n, k + 1) % 240)
        total_in = foot * 16 + f_in
        total_out = total_in + length
        fo, ff_out = divmod(total_out, 16)
        key_in = fmt_key(prefix, foot, f_in)
        key_out = fmt_key(prefix, fo, ff_out)
        tc_s = h(seed, n, k + 2) % 50
        tc_f_in = h(seed, n, k + 3) % fps
        tc_total_in = tc_s * fps + tc_f_in
        tc_total_out = tc_total_in + (length // 16) * fps + (length % fps)
        sec_out, fr_out = divmod(tc_total_out, fps)
        s_out, sec_out = divmod(sec_out, 60)
        m_out, s_out2 = divmod(s_out + (sec_out // 60) * 0, 60)
        clip_name = f"{stem}_C{i + 1:03d}"
        tc_in = fmt_tc(0, tc_h, tc_m, tc_s, tc_f_in)
        tc_out_str = fmt_tc(0, tc_h, tc_m + sec_out // 60, sec_out % 60, fr_out)
        clips.append({
            "clip": clip_name,
            "key_in": key_in,
            "key_out": key_out,
            "tc_in": tc_in,
            "tc_out": tc_out_str,
        })
        foot = fo + 1 + (h(seed, n, k + 4) % 20)
    facts = {"roll": roll, "roll_prefix": prefix, "fps": fps, "clips": clips}
    return facts


def render(facts, n):
    lines = []
    lines.append(f"{facts['roll']} - edge prefix {facts['roll_prefix']} - {facts['fps']} fps non-drop")
    lines.append("clip | key in | key out | tc in | tc out")
    for c in facts["clips"]:
        lines.append(f"{c['clip']} | {c['key_in']} | {c['key_out']} | {c['tc_in']} | {c['tc_out']}")
    if n % 3 == 0:
        lines.insert(0, "Lab log, 35mm 4-perf")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        facts = build(args.seed, n)
        text = render(facts, n)
        row = {
            "id": f"d-s{args.seed}-{TASK_TAG}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
