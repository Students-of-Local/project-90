import argparse
import hashlib
import json
import sys

SAMPLE_NO = 730

PROD_A = ["Harbor", "Cinder", "Meadow", "Quarry", "Lantern", "Copper", "Willow", "Granite", "Amber", "Basalt", "Cobalt", "Delta", "Ember", "Fathom", "Garnet"]
PROD_B = ["Pictures", "Studio", "Works", "Films", "Media", "Collective", "House", "Company", "Partners", "Group"]
SHOT_A = ["Harbor", "Dock", "Pier", "Mill", "Weir", "Rail", "Canyon", "Meadow", "Ridge", "Basin", "Cove", "Bluff", "Marsh", "Slate", "Delta"]
SHOT_M = ["Wide", "Insert", "Cutaway", "Establishing", "Detail", "Reaction", "Aerial", "Tracking", "Close", "Master"]
STOCK = ["KJ", "KL", "KS", "KT", "KR", "KP", "KZ", "KB"]
ROLLS = ["A", "B", "C", "D", "E", "F", "G", "H"]
WORDS = ["alpha", "bravo", "cedar", "drift", "elm", "fjord", "grove", "heath", "iris", "juniper", "kelp", "larch", "moss", "north", "opal", "pine", "quartz", "reed", "sage", "tarn", "umber", "vale", "wren", "yarrow", "zephyr"]


def digest(seed, n, tag):
    return hashlib.sha256(("%s-%s-%s" % (seed, n, tag)).encode()).digest()


def pick(seed, n, tag, seq):
    d = digest(seed, n, tag)
    return seq[d[0] % len(seq)]


def letter_code(seed, n, tag, length):
    d = digest(seed, n, tag)
    out = []
    for i in range(length):
        out.append(chr(ord("a") + d[i] % 26))
    return "".join(out)


def to_tc(frames, fps):
    f = frames % fps
    t = frames // fps
    s = t % 60
    t //= 60
    m = t % 60
    h = t // 60
    return "%02d:%02d:%02d:%02d" % (h, m, s, f)


def to_key(pos, fpf, letters, stock):
    foot = pos // fpf
    frame = pos % fpf
    return "%s %02d %04d+%02d" % (letters, stock, foot, frame)


def gen_clips(seed, n, count, fps, fpf):
    clips = []
    d0 = digest(seed, n, "clips")
    start = ((d0[1] % 24) * 3600 + (d0[2] % 60) * 60 + (d0[3] % 60)) * fps + (d0[4] % fps)
    tc = start
    keypos = d0[5] * 4 + d0[6]
    letters = pick(seed, n, "kl", STOCK)
    stocknum = 20 + d0[7] % 40
    used = set()
    for i in range(count):
        di = digest(seed, n, "clip-%d" % i)
        dur = 1 + di[0] % (fps * 6)
        tc_in = tc
        tc_out = tc_in + dur
        key_in = keypos
        key_out = keypos + dur
        name = "%s %s %d" % (SHOT_A[di[10] % len(SHOT_A)], SHOT_M[di[11] % len(SHOT_M)], 1 + di[12] % 90)
        if name in used:
            name = name + " " + chr(ord("A") + di[13] % 26)
        used.add(name)
        clips.append({
            "clip": name,
            "tc_in": to_tc(tc_in, fps),
            "tc_out": to_tc(tc_out, fps),
            "key_in": to_key(key_in, fpf, letters, stocknum),
            "key_out": to_key(key_out, fpf, letters, stocknum),
        })
        tc = tc_out + di[1] % (fps * 2)
        keypos = key_out + di[2] % (fpf * 2)
    return clips


def render(tidx, facts, meta):
    clips = facts["clips"]
    fps = facts["fps"]
    prod = meta["prod"]
    roll = meta["roll"]
    gcue = meta["gcue"]
    if tidx == 0:
        L = ["CAMERA NEGATIVE CUT LIST",
             "Production: %s" % prod,
             "Gauge: %s" % gcue,
             "Project timecode rate: %d fps" % fps,
             "Roll: %s" % roll, "",
             "CLIP | SRC IN | SRC OUT | KEY IN | KEY OUT"]
        for c in clips:
            L.append("%s | %s | %s | %s | %s" % (c["clip"], c["tc_in"], c["tc_out"], c["key_in"], c["key_out"]))
        return "\n".join(L)
    if tidx == 1:
        L = ["KEYCODE REFERENCE SHEET",
             "Show: %s" % prod,
             "Negative: %s, %d frames per second timecode" % (gcue, fps), ""]
        for c in clips:
            L.append(c["clip"])
            L.append("   in   %s   key %s" % (c["tc_in"], c["key_in"]))
            L.append("   out  %s   key %s" % (c["tc_out"], c["key_out"]))
            L.append("")
        return "\n".join(L)
    if tidx == 2:
        L = ["CONFORM REPORT",
             "Reel %s  |  %s" % (roll, prod),
             "Negative format %s; timecode base %d." % (gcue, fps), ""]
        for c in clips:
            L.append("- %s: source %s to %s, key numbers %s through %s." % (c["clip"], c["tc_in"], c["tc_out"], c["key_in"], c["key_out"]))
        return "\n".join(L)
    if tidx == 3:
        L = ["PULL LIST  %s" % prod,
             "%s / %d fps" % (gcue, fps),
             "KEY IN | KEY OUT | CLIP | TC IN | TC OUT"]
        for c in clips:
            L.append("%s | %s | %s | %s | %s" % (c["key_in"], c["key_out"], c["clip"], c["tc_in"], c["tc_out"]))
        return "\n".join(L)
    L = ["CAMERA REPORT (transcribed)",
         "Show: %s" % prod,
         "Stock %s, %d fps timecode" % (gcue, fps), ""]
    for idx, c in enumerate(clips, 1):
        L.append("%d) %s  %s @ %s  ...  %s @ %s" % (idx, c["clip"], c["key_in"], c["tc_in"], c["key_out"], c["tc_out"]))
    return "\n".join(L)


def build_row(seed, n, attempt):
    gidx = n % 2
    if digest(seed, n, "gflip")[0] & 1:
        gidx ^= 1
    gauge = ["35mm", "16mm"][gidx]
    fps = pick(seed, n, "fps", [24, 25])
    fpf = 16 if gauge == "35mm" else 40
    count = 2 + digest(seed, n, "cnt")[0] % 4
    clips = gen_clips(seed, n, count, fps, fpf)
    if gauge == "35mm":
        gcue = pick(seed, n, "gc", ["35mm", "35 mm", "4-perf"])
    else:
        gcue = pick(seed, n, "gc", ["16mm", "16 mm"])
    prod = "%s %s %s" % (PROD_A[digest(seed, n, "pa")[0] % len(PROD_A)], PROD_B[digest(seed, n, "pb")[0] % len(PROD_B)], letter_code(seed, n, "pc", 4))
    if attempt:
        prod = prod + " " + WORDS[attempt % len(WORDS)]
    roll = ROLLS[digest(seed, n, "roll")[0] % len(ROLLS)]
    tidx = pick(seed, n, "tmpl", [0, 1, 2, 3, 4])
    meta = {"prod": prod, "roll": roll, "gcue": gcue}
    facts = {"gauge": gauge, "fps": fps, "clips": clips}
    inp = render(tidx, facts, meta)
    rid = "v-" + digest(seed, n, "id").hex()[:12]
    return {"id": rid, "sample_no": SAMPLE_NO, "input": inp, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", dest="per_task", type=int, required=True)
    args = ap.parse_args()
    n_rows = args.per_task
    seen = set()
    out = []
    for n in range(n_rows):
        attempt = 0
        while True:
            row = build_row(args.seed, n, attempt)
            norm = " ".join(row["input"].lower().split())
            if norm not in seen:
                seen.add(norm)
                out.append(row)
                break
            attempt += 1
    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
