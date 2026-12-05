#!/usr/bin/env python3
"""Development case generator for family s0730.

Produces reel check sheets: lab-log key numbers and time codes versus
read-back values from the materials. Facts are stated in document form.
"""
import argparse
import hashlib
import json
import sys

FAMILY_ID = "s0730"
TASK_SAMPLE_NO = 730

REEL_NAMES = [
    "Reel 2 Night Harbor",
    "Reel 7 Harbor Supply Co Promo",
    "Reel 4 Mountain Pass",
    "Reel 9 Quiet Meridian",
    "Reel 1 Tidewater Run",
    "Reel 5 Glass Corridor",
]
CLIP_PREFIXES = ["SC12", "SC14", "A04", "B07", "C11", "D03", "SC22", "E19"]
EDGE_LETTERS = [("KJ", "23"), ("EN", "41"), ("QM", "08"), ("RT", "65")]
FRAME_RATES = [24, 25, 30]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def tc(frames_total, fps):
    ff = frames_total % fps
    s_total = frames_total // fps
    ss = s_total % 60
    mm = (s_total // 60) % 60
    hh = (s_total // 3600) % 24
    return f"{hh:02d}:{mm:02d}:{ss:02d}:{ff:02d}"


def key_number(seed, n, idx, salt):
    edge, code = pick(EDGE_LETTERS, seed, n, f"edge{idx}{salt}")
    a = 1000 + h(seed, n, f"ka{idx}{salt}") % 8999
    b = 1000 + h(seed, n, f"kb{idx}{salt}") % 8999
    off = h(seed, n, f"off{idx}{salt}") % 16
    return f"{edge} {code} {a:04d} {b:04d}+{off:02d}"


def perturb_key(key, seed, n, idx):
    # change last digit group of the 4-digit block
    parts = key.split(" ")
    last = parts[-1]
    head, off = last.split("+")
    d = int(head[-1])
    newd = (d + 1 + h(seed, n, f"pk{idx}") % 8) % 10
    head = head[:-1] + str(newd)
    parts[-1] = head + "+" + off
    return " ".join(parts)


def build_clips(seed, n, fps):
    count = 2 + h(seed, n, "count") % 4
    clips = []
    base_frames = (1 * 3600 + 2 * 60 + 10) * fps + h(seed, n, "base") % 500
    cursor = base_frames
    for i in range(count):
        prefix = pick(CLIP_PREFIXES, seed, n, f"pre{i}")
        clip_id = f"{prefix}-TK{1 + h(seed, n, f'tk{i}') % 6}"
        log_key = key_number(seed, n, i, "log")
        dur = fps // 2 + h(seed, n, f"dur{i}") % (fps * 8)
        tc_in_f = cursor
        tc_out_f = cursor + dur
        cursor = tc_out_f + fps
        log_in = tc(tc_in_f, fps)
        log_out = tc(tc_out_f, fps)

        mode = h(seed, n, f"mode{i}") % 6
        mat_key = log_key
        mat_in = log_in
        mat_out = log_out
        if mode == 1:
            mat_key = perturb_key(log_key, seed, n, i)
        elif mode == 2:
            mat_out = tc(tc_out_f + 1 + h(seed, n, f"ext{i}") % 3, fps)
        elif mode == 3:
            mat_key = perturb_key(log_key, seed, n, i)
            mat_out = tc(tc_out_f - 2, fps)
        elif mode == 4:
            mat_in = log_in[:-1] + str((int(log_in[-1]) + 3) % 10)
        elif mode == 5:
            mat_out = "00:0" + str(h(seed, n, f"bad{i}") % 9) + ":9:" + f"{fps + 3:02d}"
        clips.append({
            "clip_id": clip_id,
            "log_key_number": log_key,
            "material_key_number": mat_key,
            "log_tc_in": log_in,
            "log_tc_out": log_out,
            "material_tc_in": mat_in,
            "material_tc_out": mat_out,
        })
    return clips


def render_input(reel, fps, clips, seed, n):
    layout = h(seed, n, "layout") % 3
    lines = []
    if layout == 0:
        lines.append(f"CHECK SHEET -- {reel} -- {fps} fps")
        lines.append("clip | lab log key no. | log TC in | log TC out | read-back key | read-back TC in | read-back TC out")
        for c in clips:
            lines.append(
                f"{c['clip_id']} | {c['log_key_number']} | {c['log_tc_in']} | {c['log_tc_out']} | "
                f"{c['material_key_number']} | {c['material_tc_in']} | {c['material_tc_out']}"
            )
    elif layout == 1:
        lines.append(f"Check sheet for {reel}, running at {fps} frames per second.")
        for c in clips:
            lines.append(
                f"Clip {c['clip_id']}: the lab log lists key number {c['log_key_number']} with "
                f"in {c['log_tc_in']} and out {c['log_tc_out']}; the workprint read back key {c['material_key_number']}, "
                f"in {c['material_tc_in']} and out {c['material_tc_out']}."
            )
    else:
        lines.append(f"Packet: lab log plus read-back sheet, {reel}")
        lines.append(f"Project frame rate {fps}.")
        lines.append("-- Lab log --")
        for c in clips:
            lines.append(f"{c['clip_id']} KN {c['log_key_number']} TCI {c['log_tc_in']} TCO {c['log_tc_out']}")
        lines.append("-- Read back from materials --")
        for c in clips:
            lines.append(f"{c['clip_id']} KN {c['material_key_number']} TCI {c['material_tc_in']} TCO {c['material_tc_out']}")
    return "\n".join(lines)


def make_row(seed, n):
    reel = pick(REEL_NAMES, seed, n, "reel")
    fps = pick(FRAME_RATES, seed, n, "fps")
    clips = build_clips(seed, n, fps)
    text = render_input(reel, fps, clips, seed, n)
    facts = {"reel": reel, "frame_rate": fps, "clips": clips}
    return {
        "id": f"d-s{seed}-t{TASK_SAMPLE_NO}-{n:02d}",
        "sample_no": TASK_SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = make_row(args.seed, n)
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
