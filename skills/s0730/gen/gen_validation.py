import argparse
import hashlib
import json

def digest(seed, n, salt=""):
    return hashlib.sha256(f"{seed}-{n}-{salt}".encode("utf-8")).hexdigest()

def pick(seq, seed, n, salt):
    return seq[int(digest(seed, n, salt), 16) % len(seq)]

ADJ = ["Harbor", "Market", "Rooftop", "Dock", "Cedar", "Union", "North", "Silver", "Maple", "Granite", "Willow", "Beacon"]
NOUN = ["Pier", "Street", "Dusk", "Crane", "Bridge", "Avenue", "Ridge", "Bay", "Lane", "Quarry", "Grove", "Light"]
SUFFIX = ["Wide", "Close", "Pan", "Tilt", "Track", "Static", "Push", "Pull", "Aerial", "Detail"]
PREFIX = ["KJ", "KN", "KR", "KV"]
CUES = {
    "24": ["24 fps", "24fps", "24 fps NDF"],
    "25": ["25 fps", "25fps", "25 fps NDF"],
    "30": ["30 fps", "30fps", "30 fps NDF"]
}
STYLES = [
    {"doc":"Cut list and negative report","rate":"Rate","cut":"Cut list","lab":"Lab report","ccols":["clip","key_cut","tc_in","tc_out","tc_duration"],"lcols":["clip","key_lab"],"note":"Reel A; conform notes attached."},
    {"doc":"EDL packet","rate":"Timebase","cut":"Edit decision list","lab":"Negative log","ccols":["tc_in","clip","tc_out","key_cut","tc_duration"],"lcols":["key_lab","clip"],"note":"Source: camera originals."},
    {"doc":"Delivery log","rate":"Frame rate","cut":"Delivery schedule","lab":"Lab key log","ccols":["clip","tc_in","key_cut","tc_duration","tc_out"],"lcols":["clip","key_lab"],"note":"Prepared by post supervisor."},
    {"doc":"Work order packet","rate":"Project rate","cut":"Work order cut sheet","lab":"Vendor key report","ccols":["key_cut","clip","tc_out","tc_in","tc_duration"],"lcols":["key_lab","clip"],"note":"Vendor: Northlight Lab."},
    {"doc":"Conform report","rate":"Sequence rate","cut":"Conform list","lab":"Key number report","ccols":["clip","key_cut","tc_out","tc_in","tc_duration"],"lcols":["clip","key_lab"],"note":"Comments: check offsets."},
    {"doc":"Negative cutting packet","rate":"Rate","cut":"Cutting list","lab":"Negative report","ccols":["tc_in","tc_out","clip","key_cut","tc_duration"],"lcols":["key_lab","clip"],"note":"Reel 2; handle with care."},
    {"doc":"Post production log","rate":"Timebase","cut":"Post log","lab":"Lab verification","ccols":["clip","tc_duration","key_cut","tc_in","tc_out"],"lcols":["clip","key_lab"],"note":"Logged by assistant editor."},
    {"doc":"Master shot list","rate":"Frame rate","cut":"Master list","lab":"Key printout","ccols":["key_cut","tc_in","clip","tc_out","tc_duration"],"lcols":["key_lab","clip"],"note":"Archive copy."},
    {"doc":"Transfer sheet","rate":"Rate","cut":"Transfer list","lab":"Negative key list","ccols":["clip","tc_out","key_cut","tc_in","tc_duration"],"lcols":["clip","key_lab"],"note":"Transfer date: 2024-05-11."},
    {"doc":"Assembly packet","rate":"Project rate","cut":"Assembly cut list","lab":"Lab key sheet","ccols":["tc_in","clip","key_cut","tc_out","tc_duration"],"lcols":["key_lab","clip"],"note":"Assembly v3; notes attached."}
]

def make_key(seed, n, ci, salt):
    p = pick(PREFIX, seed, n, f"{salt}-p{ci}")
    a = int(digest(seed, n, f"{salt}-a{ci}")[:4], 16) % 90 + 10
    b = int(digest(seed, n, f"{salt}-b{ci}")[:6], 16) % 10000
    c = int(digest(seed, n, f"{salt}-c{ci}")[:6], 16) % 10000
    o = int(digest(seed, n, f"{salt}-o{ci}")[:3], 16) % 30
    return f"{p} {a:02d} {b:04d} {c:04d}+{o:02d}"

def mutate_key(key, seed, n, ci, salt):
    chars = list(key)
    idx = [i for i,ch in enumerate(chars) if ch.isdigit()]
    if not idx:
        return key + "X"
    i = idx[int(digest(seed,n,f"{salt}-m{ci}")[:4],16) % len(idx)]
    chars[i] = str((int(chars[i]) + 1) % 10)
    return "".join(chars)

def malformed_key(key, seed, n, ci, salt):
    mode = int(digest(seed,n,f"{salt}-bad{ci}")[:2],16) % 3
    if mode == 0:
        return key.replace("+", "")
    if mode == 1:
        return key + "X"
    return key.replace(" ", "", 1)

def make_tc(seed, n, ci, salt, rate, invalid=None):
    hh = int(digest(seed,n,f"{salt}-h{ci}")[:2],16) % 24
    mm = int(digest(seed,n,f"{salt}-m{ci}")[:2],16) % 60
    ss = int(digest(seed,n,f"{salt}-s{ci}")[:2],16) % 60
    ff = int(digest(seed,n,f"{salt}-f{ci}")[:2],16) % rate
    if invalid == "ff":
        ff = rate + int(digest(seed,n,f"{salt}-if{ci}")[:2],16) % 5
    elif invalid == "ss":
        ss = 60 + int(digest(seed,n,f"{salt}-is{ci}")[:2],16) % 5
    elif invalid == "mm":
        mm = 60 + int(digest(seed,n,f"{salt}-im{ci}")[:2],16) % 5
    return f"{hh:02d}:{mm:02d}:{ss:02d}:{ff:02d}"

def frames(tc, rate):
    hh, mm, ss, ff = [int(x) for x in tc.split(":")]
    return ((hh * 3600 + mm * 60 + ss) * rate + ff)

def add_frames(tc, delta, rate):
    total = frames(tc, rate) + delta
    total %= 24 * 3600 * rate
    hh = total // (3600 * rate)
    rem = total % (3600 * rate)
    mm = rem // (60 * rate)
    rem %= 60 * rate
    ss = rem // rate
    ff = rem % rate
    return f"{hh:02d}:{mm:02d}:{ss:02d}:{ff:02d}"

def make_duration(tc_in, tc_out, rate):
    diff = frames(tc_out, rate) - frames(tc_in, rate)
    if diff < 0:
        diff += 24 * 3600 * rate
    hh = diff // (3600 * rate)
    rem = diff % (3600 * rate)
    mm = rem // (60 * rate)
    rem %= 60 * rate
    ss = rem // rate
    ff = rem % rate
    return f"{hh:02d}:{mm:02d}:{ss:02d}:{ff:02d}"

def invalid_duration(dur, rate):
    hh, mm, ss, ff = dur.split(":")
    return f"{hh}:{mm}:{ss}:{rate + 1:02d}"

def build_row(seed, n, N):
    rate = ["24", "25", "30"][n % 3]
    rate_i = int(rate)
    cue = pick(CUES[rate], seed, n, "cue")
    style = STYLES[n % len(STYLES)]
    count = 2 + int(digest(seed, n, "count")[:2], 16) % 3
    clips = []
    for ci in range(count):
        adj = pick(ADJ, seed, n, f"adj{ci}")
        noun = pick(NOUN, seed, n, f"noun{ci}")
        suf = pick(SUFFIX, seed, n, f"suf{ci}")
        name = f"{adj} {noun} {suf} {n + 1}{ci + 1}"
        key_cut = make_key(seed, n, ci, "cut")
        key_lab = key_cut
        tc_in = make_tc(seed, n, ci, "in", rate_i)
        tc_out = make_tc(seed, n, ci, "out", rate_i)
        if frames(tc_out, rate_i) <= frames(tc_in, rate_i):
            tc_out = add_frames(tc_in, 10 + int(digest(seed,n,f"fix{ci}")[:2],16) % (5 * rate_i), rate_i)
        dur = make_duration(tc_in, tc_out, rate_i)
        issue = (n + ci) % 10
        if issue == 1:
            key_lab = mutate_key(key_cut, seed, n, ci, "lab")
        elif issue == 2:
            key_cut = malformed_key(key_cut, seed, n, ci, "cut")
        elif issue == 3:
            tc_in = make_tc(seed, n, ci, "in", rate_i, "ff")
        elif issue == 4:
            dur = add_frames(dur, 1, rate_i)
        elif issue == 5:
            key_lab = mutate_key(key_cut, seed, n, ci, "lab")
            tc_out = make_tc(seed, n, ci, "out", rate_i, "ff")
        elif issue == 6:
            pass
        elif issue == 7:
            key_lab = malformed_key(key_lab, seed, n, ci, "lab")
        elif issue == 8:
            dur = invalid_duration(dur, rate_i)
        elif issue == 9:
            key_cut = malformed_key(key_cut, seed, n, ci, "cut")
            tc_in = make_tc(seed, n, ci, "in", rate_i, "ss")
            dur = add_frames(dur, 2, rate_i)
        clips.append({
            "clip_name": name,
            "key_number_cut": key_cut,
            "key_number_lab": key_lab,
            "tc_in": tc_in,
            "tc_out": tc_out,
            "tc_duration": dur
        })
    facts = {"frame_rate": rate, "clips": clips}
    prod = f"{pick(ADJ, seed, n, 'prod')} {pick(NOUN, seed, n, 'prod2')} Productions"
    cut_rows = []
    lab_rows = []
    for c in clips:
        vals = {
            "clip": c["clip_name"],
            "key_cut": c["key_number_cut"],
            "key_lab": c["key_number_lab"],
            "tc_in": c["tc_in"],
            "tc_out": c["tc_out"],
            "tc_duration": c["tc_duration"]
        }
        cut_rows.append({k: vals[k] for k in style["ccols"]})
        lab_rows.append({k: vals[k] for k in style["lcols"]})
    if n % 2 == 1:
        lab_rows = list(reversed(lab_rows))
    input_obj = {
        "document": style["doc"],
        "production": prod,
        style["rate"]: cue,
        style["cut"]: cut_rows,
        style["lab"]: lab_rows,
        "notes": style["note"]
    }
    ident = f"v-t730-{n:02d}-{digest(seed, n, 'id')[:8]}"
    return {"id": ident, "sample_no": 730, "input": input_obj, "facts": facts}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = build_row(args.seed, n, args.per_task)
        print(json.dumps(row, ensure_ascii=False, separators=(",", ":")))

if __name__ == "__main__":
    main()
