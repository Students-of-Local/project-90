import argparse
import hashlib
import json
import sys

FORMATS = ("35mm", "16mm")
RATES = ("24", "25", "30")
FPF = {"35mm": 16, "16mm": 40}
FMT_CUES = {
    "35mm": ("35mm", "35 mm 4-perf", "4-perf"),
    "16mm": ("16mm", "16 mm"),
}
RATE_CUES = {
    "24": ("24 fps", "24 fps non-drop"),
    "25": ("25 fps", "25 fps PAL"),
    "30": ("30 fps", "30 fps non-drop"),
}
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ"
PLACES = (
    "Merrick Yard", "Sable Court", "Calder Lock", "Plover Bend", "Yarrow Cut",
    "Briar Steps", "Keel House", "Lumen Walk", "Dory Slip", "Wick Tower",
    "Bram Field", "Holt Span", "Nacre Bay", "Farrow Green", "Quay Office",
    "Linden Path", "Tessel Row", "Vesper Lane", "Harrow Mill", "Ostler Gate",
)
SHOTS = (
    "Establishing", "Profile", "Handheld", "Slider", "Crane", "Static",
    "Macro", "Board", "Two", "Reverse",
)
NOTES = (
    "slate in picture", "tail soft", "hair in the gate", "end sticks",
    "mos take", "sync clap", "flare at the end", "clean gate",
    "short leader", "reprint the head",
)
SHOWS = (
    "Lantern Street", "Glass Orchard", "Low Tide Office", "Paper Window",
    "Salt Market", "Night Classroom", "Blue Stair", "Copper Wren",
    "Winter Kettle", "Field Note",
)
LABS = (
    "Ilex Film Services", "Red Lantern Transfer", "Marlow Bench",
    "Silt and Silver", "Heddle Post", "Copper Kettle Telecine",
)
OPS = ("N. Quill", "A. Bramble", "S. Heddle", "C. Voss", "P. Adel", "L. Greer")
MONTHS = (
    "January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December",
)
MARKS = (
    "amber", "birch", "cedar", "daisy", "elm",
    "flint", "grove", "hazel", "iris", "juniper",
)
SPECS = (
    (("clean", "ok", "boundary"), ("clean", "ok", "long"), ("clean", "ok", "short")),
    (("count_plus", "ok", "normal"), ("clean", "ok", "short"), ("clean", "ok", "long"), ("clean", "ok", "normal")),
    (("clean", "ok", "normal"), ("count_foot", "ok", "normal"), ("clean", "ok", "short")),
    (("prefix_roll", "ok", "normal"), ("clean", "ok", "long"), ("clean", "ok", "boundary"), ("clean", "ok", "short"), ("clean", "ok", "normal")),
    (("prefix_letter", "ok", "normal"), ("clean", "mismatch", "long")),
    (("bad_mat", "ok", "normal"), ("clean", "ok", "short"), ("clean", "ok", "boundary")),
    (("bad_both", "inv_ff", "normal"),),
    (("clean", "inv_hh", "normal"), ("clean", "inv_mm", "short"), ("clean", "ok", "boundary"), ("clean", "inv_ss", "long")),
    (("clean", "before", "normal"), ("clean", "equal", "short"), ("count_minus", "ok", "long")),
    (("clean", "mismatch1", "normal"), ("prefix_letter", "inv_ff", "short"), ("clean", "ok", "long"), ("bad_log", "ok", "boundary"), ("clean", "mismatch", "normal")),
)


class Bag:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n

    def u(self, mod):
        digest = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        self.n += 1
        if mod <= 1:
            return 0
        return int.from_bytes(digest[:8], "big") % mod

    def pick(self, seq):
        return seq[self.u(len(seq))]


def stated(text, phrase, ignore_case=False):
    if not phrase or not phrase.strip():
        return False
    hay, needle = (text.lower(), phrase.lower()) if ignore_case else (text, phrase)
    start = 0
    while True:
        at = hay.find(needle, start)
        if at < 0:
            return False
        before = hay[at - 1] if at else ""
        after_at = at + len(needle)
        after = hay[after_at] if after_at < len(hay) else ""
        if (not before or not before.isalnum()) and (not after or not after.isalnum()):
            return True
        start = at + 1


def key_of(prefix, feet, frame):
    return f"{prefix} {feet:04d}+{frame:02d}"


def tc_of(h, mi, se, fr):
    return f"{h:02d}:{mi:02d}:{se:02d}:{fr:02d}"


def split_frames(total, fps):
    if total < 0:
        total = 0
    fr = total % fps
    sec = total // fps
    se = sec % 60
    mins = sec // 60
    mi = mins % 60
    h = mins // 60
    return h, mi, se, fr


def show_num(n, commas):
    if commas and n >= 1000:
        return f"{n:,}"
    return str(n)


def clip_name(bag, used):
    for _ in range(40):
        name = f"{bag.pick(PLACES)} {bag.pick(SHOTS)} {1 + bag.u(80)}{bag.pick('ABCD')}"
        if name not in used:
            used.add(name)
            return name
    name = f"Spare Slate {len(used) + 1}{bag.pick('ABCD')}"
    used.add(name)
    return name


def reel_label(bag, index):
    n = 1 + bag.u(89)
    letter = ALPHABET[bag.u(len(ALPHABET))]
    nn = f"{n:02d}"
    forms = (
        f"Neg Can {letter}-{nn}",
        f"Picture Roll {letter}{nn}",
        f"Bench Roll {nn}{letter}",
        f"Vault Tin {letter}-{nn}",
        f"Daily Mag {nn}",
        f"Print Roll {letter}{nn}",
        f"Scan Can {nn}-{letter}",
        f"Leader Roll {letter}{nn}",
        f"Workprint {letter}-{nn}",
        f"Ink Roll {nn}{letter}",
    )
    return forms[index % 10]


def build_clip(bag, spec, state, fpf, fps, commas, used):
    kind, tc_kind, size = spec
    prefix = state["prefix"]
    feet = state["feet"]
    frame = bag.u(fpf)
    if size == "boundary":
        frame = fpf - 1
    if size == "short":
        dur = 1 + bag.u(6)
    elif size == "long":
        dur = 1100 + bag.u(1800)
    else:
        dur = 24 + bag.u(70)
    log_prefix, log_feet, log_fr = prefix, feet, frame
    mat_prefix, mat_feet, mat_fr = prefix, feet, frame
    if kind == "count_plus":
        mat_feet, mat_fr = divmod(feet * fpf + frame + 3, fpf)
    elif kind == "count_minus":
        mat_feet, mat_fr = divmod(feet * fpf + frame - 5, fpf)
    elif kind == "count_foot":
        mat_feet = feet - 1
    elif kind == "prefix_roll":
        mat_prefix = f"{prefix[:3]}{(int(prefix[3:5]) + 1) % 100:02d}"
    elif kind == "prefix_letter":
        bumped = ALPHABET[(ALPHABET.index(prefix[1]) + 3) % len(ALPHABET)]
        mat_prefix = f"{prefix[0]}{bumped} {prefix[3:5]}"
    elif kind == "bad_mat":
        mat_fr = fpf + bag.u(8)
    elif kind == "bad_log":
        log_fr = fpf + 2
    elif kind == "bad_both":
        log_fr = fpf
        mat_fr = fpf
    state["feet"] = feet + 8 + bag.u(12)
    inn = state["cursor"]
    if inn + dur >= 18 * 3600 * fps:
        inn = 45 * fps
    h, mi, se, fr = split_frames(inn, fps)
    oh, om, os, ofr = split_frames(inn + dur, fps)
    logged = dur
    if tc_kind == "mismatch":
        logged = dur + 8 + bag.u(20)
    elif tc_kind == "mismatch1":
        logged = dur + 1
    elif tc_kind == "inv_ff":
        ofr = fps + 4
    elif tc_kind == "inv_hh":
        oh = 24
    elif tc_kind == "inv_mm":
        om = 60 + bag.u(15)
    elif tc_kind == "inv_ss":
        os = 60 + bag.u(20)
    elif tc_kind == "before":
        back = inn - (1 + bag.u(min(dur, 30)))
        if back >= inn:
            back = inn - 1
        oh, om, os, ofr = split_frames(back, fps)
    elif tc_kind == "equal":
        oh, om, os, ofr = h, mi, se, fr
    state["cursor"] = inn + dur + 25 * fps
    return {
        "clip": clip_name(bag, used),
        "key_log": key_of(log_prefix, log_feet, log_fr),
        "key_mat": key_of(mat_prefix, mat_feet, mat_fr),
        "tc_in": tc_of(h, mi, se, fr),
        "tc_out": tc_of(oh, om, os, ofr),
        "logged_frames": logged,
        "shown": show_num(logged, commas),
        "note": bag.pick(NOTES),
    }


def _rows(items, order):
    return [" | ".join(it[name] for name in order) for it in items]


def render_bench(ctx, items):
    lines = [
        "ILEX BENCH CARD",
        f"House {ctx['lab']}",
        f"Title {ctx['show']}",
        f"When {ctx['date']}",
        f"Reader {ctx['op']}",
        f"Job {ctx['job']}",
        f"Desk slip: {ctx['mark']}",
        f"Can: {ctx['reel']}",
        f"Stock: {ctx['gauge']}",
        f"Clock: {ctx['rate']}",
        "The reader confirms the key numbers on the film and the time codes in the window.",
        "Clip | Log head | Negative head | Timecode in | Timecode out | Length | Note",
    ]
    lines.extend(_rows(items, ("clip", "key_log", "key_mat", "tc_in", "tc_out", "shown", "note")))
    lines.append("Card stays with the can until the bench is done.")
    return "\n".join(lines)


def render_shift(ctx, items):
    lines = [
        "TELECINE SHIFT LOG",
        f"{ctx['lab']} night book",
        f"{ctx['date']}  operator {ctx['op']}",
        f"Program {ctx['show']}  reference {ctx['job']}",
        f"Desk slip: {ctx['mark']}",
        f"Roll under the gate: {ctx['reel']}",
        f"Picture stock is {ctx['gauge']}.",
        f"Layback deck locked to {ctx['rate']}.",
        "Shift note: compare key numbers and time codes before the roll is boxed.",
        "",
    ]
    for it in items:
        lines.append(
            f"{it['clip']} ({it['note']}). Window in {it['tc_in']}, window out {it['tc_out']}, "
            f"listed length {it['shown']}. Report edge {it['key_log']}. Film edge {it['key_mat']}."
        )
    lines.append("End of shift entry.")
    return "\n".join(lines)


def render_vault(ctx, items):
    lines = [
        "VAULT PULL AND TIMING SHEET",
        f"Repository {ctx['lab']}",
        f"Pulled {ctx['date']} by {ctx['op']}",
        f"Title {ctx['show']}",
        f"Pull ticket {ctx['job']}",
        f"Desk slip: {ctx['mark']}",
        f"Object name: {ctx['reel']}",
        f"Gauge on the leader: {ctx['gauge']}",
        f"Playback clock: {ctx['rate']}",
        "Two lists from the same pull. Key numbers are on the first list. Time codes are on the second.",
        "",
        "Camera report",
    ]
    for it in items:
        lines.append(f"{it['clip']}; report edge {it['key_log']}; listed length {it['shown']}; {it['note']}")
    lines.append("")
    lines.append("Bench reader and window")
    for it in items:
        lines.append(f"{it['clip']}; film edge {it['key_mat']}; window in {it['tc_in']}; window out {it['tc_out']}")
    lines.append("Return the can to the vault slot after the check.")
    return "\n".join(lines)


def render_bin(ctx, items):
    lines = [
        "BIN EXPORT FOR THE ASSISTANT",
        f"{ctx['lab']} / {ctx['show']} / {ctx['date']}",
        f"Assistant {ctx['op']}",
        f"Bin reference {ctx['job']}",
        f"Desk slip: {ctx['mark']}",
        f"Transfer clock {ctx['rate']}",
        f"Negative gauge {ctx['gauge']}",
        f"Roll name {ctx['reel']}",
        "Field order below is length, window end, window start, film edge, report edge, slate.",
        "Use it to check key numbers and time codes, not as a cut list.",
    ]
    for it in items:
        lines.append(
            f"Length {it['shown']}, window out {it['tc_out']}, window in {it['tc_in']}, "
            f"film edge {it['key_mat']}, report edge {it['key_log']}, slate {it['clip']}, note {it['note']}"
        )
    lines.append("Export ends.")
    return "\n".join(lines)


def render_cutter(ctx, items):
    lines = [
        "NEGATIVE CUTTER SPLICE TICKET",
        ctx["lab"],
        f"Ticket {ctx['job']}",
        ctx["date"],
        f"Cutter {ctx['op']}",
        f"Production {ctx['show']}",
        f"Desk slip: {ctx['mark']}",
        f"This ticket covers {ctx['reel']}.",
        f"The negative is {ctx['gauge']}.",
        f"Sync the window at {ctx['rate']}.",
        "Each cut lists the key numbers and the time codes the cutter has to match.",
    ]
    for n, it in enumerate(items, 1):
        lines.append(f"Cut {n}")
        lines.append(f"Slate: {it['clip']}")
        lines.append(f"Report edge: {it['key_log']}")
        lines.append(f"Film edge: {it['key_mat']}")
        lines.append(f"Window in: {it['tc_in']}")
        lines.append(f"Window out: {it['tc_out']}")
        lines.append(f"Camera length: {it['shown']}")
        lines.append(f"Margin: {it['note']}")
    lines.append("Ticket closed by the cutter after the splice check.")
    return "\n".join(lines)


def render_archive(ctx, items):
    lines = [
        "ARCHIVE INGEST WORKSHEET",
        f"Repository: {ctx['lab']}",
        f"Ingested {ctx['date']} by {ctx['op']}",
        f"Title: {ctx['show']}",
        f"Accession {ctx['job']}",
        f"Desk slip: {ctx['mark']}",
        "Object",
        f"  name {ctx['reel']}",
        f"  gauge {ctx['gauge']}",
        f"  playback {ctx['rate']}",
        "Shot blocks follow. Ink and window are copied as read so key numbers and time codes can be checked.",
    ]
    for it in items:
        lines.append(it["clip"])
        lines.append(f"  note {it['note']}")
        lines.append(f"  window out {it['tc_out']}")
        lines.append(f"  window in {it['tc_in']}")
        lines.append(f"  camera length {it['shown']}")
        lines.append(f"  ink on the film {it['key_mat']}")
        lines.append(f"  ink in the report {it['key_log']}")
    lines.append("Worksheet filed with the accession jacket.")
    return "\n".join(lines)


def render_memo(ctx, items):
    lines = [
        "DAILIES RECONCILIATION MEMO",
        "To the picture editor",
        f"From {ctx['op']}, {ctx['lab']}",
        ctx["date"],
        f"Show {ctx['show']}",
        f"Reference {ctx['job']}",
        f"Desk slip: {ctx['mark']}",
        f"Roll in this memo: {ctx['reel']}",
        f"Leader gauge {ctx['gauge']}",
        f"Tape speed {ctx['rate']}",
        "Please reconcile key numbers and time codes on these dailies before picture lock.",
    ]
    for it in items:
        lines.append(
            f"* slate {it['clip']} // report edge {it['key_log']} // film edge {it['key_mat']} "
            f"// window in {it['tc_in']} // window out {it['tc_out']} // length {it['shown']} // {it['note']}"
        )
    lines.append("Memo only. The can is still in the bay.")
    return "\n".join(lines)


def render_carton(ctx, items):
    lines = [
        "TAPE CARTON TRANSCRIPTION",
        f"Written out by {ctx['op']}",
        f"{ctx['lab']}, {ctx['date']}",
        f"Program {ctx['show']}",
        f"Carton job {ctx['job']}",
        f"Desk slip: {ctx['mark']}",
        "CARTON LINE",
        ctx["reel"],
        "GAUGE LINE",
        ctx["gauge"],
        "SPEED LINE",
        ctx["rate"],
        "The carton copy is what we check the key numbers and time codes against.",
    ]
    for n, it in enumerate(items, 1):
        lines.append(f"SHOT {n}")
        lines.append(f"NAME {it['clip']}")
        lines.append(f"REPORT-EDGE {it['key_log']}")
        lines.append(f"FILM-EDGE {it['key_mat']}")
        lines.append(f"IN-WINDOW {it['tc_in']}")
        lines.append(f"OUT-WINDOW {it['tc_out']}")
        lines.append(f"REPORT-LENGTH {it['shown']}")
        lines.append(f"SCRATCH {it['note']}")
    lines.append("Transcription ends at the bottom flap.")
    return "\n".join(lines)


def render_layback(ctx, items):
    lines = [
        "COLOR SUITE LAYBACK",
        f"Session {ctx['job']} at {ctx['lab']}",
        f"Colorist {ctx['op']}",
        ctx["date"],
        f"Title {ctx['show']}",
        f"Desk slip: {ctx['mark']}",
        f"We laid back {ctx['reel']} this session.",
        f"Leader says {ctx['gauge']}.",
        f"Monitor timecode follows {ctx['rate']}.",
        "Layback notes carry the key numbers and the time codes as the deck showed them.",
    ]
    for it in items:
        lines.append(
            f"{it['clip']} . {it['note']} . film edge {it['key_mat']} . report edge {it['key_log']} . "
            f"length {it['shown']} . from {it['tc_in']} . until {it['tc_out']}"
        )
    lines.append("Suite log closed.")
    return "\n".join(lines)


def render_office(ctx, items):
    lines = [
        "DISTRIBUTION OFFICE COPY",
        ctx["show"],
        "Office copy for the editor, separate from the lab book.",
        f"Prepared {ctx['date']} by {ctx['op']}",
        ctx["lab"],
        f"File {ctx['job']}",
        f"Desk slip: {ctx['mark']}",
        f"Playback reference: {ctx['rate']}",
        "The office copy lists every key number and every time code the editor has to verify.",
    ]
    for n, it in enumerate(items, 1):
        lines.append(f"{n}. {it['clip']}")
        lines.append(f"    report edge {it['key_log']}")
        lines.append(f"    film edge {it['key_mat']}")
        lines.append(f"    window in {it['tc_in']}")
        lines.append(f"    window out {it['tc_out']}")
        lines.append(f"    camera length {it['shown']}")
        lines.append(f"    {it['note']}")
    lines.append("STAMP")
    lines.append(f"Gauge {ctx['gauge']}")
    lines.append(f"Can {ctx['reel']}")
    lines.append("End of office copy.")
    return "\n".join(lines)


RENDERERS = (
    render_bench, render_shift, render_vault, render_bin, render_cutter,
    render_archive, render_memo, render_carton, render_layback, render_office,
)


def cue_for(table, value, index):
    choices = table[value]
    return choices[index % len(choices)]


def build_row(seed, index, fmt_off, rate_off, lay_off, fmt_seen, rate_seen):
    bag = Bag(seed, 10 + index * 500)
    fmt = FORMATS[(index + fmt_off) % 2]
    rate = RATES[(index + rate_off) % 3]
    fps = int(rate)
    fpf = FPF[fmt]
    gauge = cue_for(FMT_CUES, fmt, fmt_seen[fmt])
    clock = cue_for(RATE_CUES, rate, rate_seen[rate])
    fmt_seen[fmt] += 1
    rate_seen[rate] += 1
    commas = index % 2 == 0
    state = {
        "prefix": f"{bag.pick(ALPHABET)}{bag.pick(ALPHABET)} {bag.u(100):02d}",
        "feet": 200 + bag.u(4000),
        "cursor": 3600 * fps + bag.u(20 * fps),
    }
    used = set()
    spec = SPECS[index % len(SPECS)]
    items = [build_clip(bag, one, state, fpf, fps, commas, used) for one in spec]
    ctx = {
        "reel": reel_label(bag, index + lay_off),
        "gauge": gauge,
        "rate": clock,
        "show": bag.pick(SHOWS),
        "lab": bag.pick(LABS),
        "op": bag.pick(OPS),
        "date": f"{1 + bag.u(27)} {bag.pick(MONTHS)} {2025 + bag.u(2)}",
        "job": f"WO-{4000 + bag.u(5000)}",
        "mark": MARKS[index % len(MARKS)],
    }
    text = RENDERERS[(index + lay_off) % len(RENDERERS)](ctx, items)
    tag = hashlib.sha256(f"{seed}-{3}".encode()).hexdigest()[:6]
    facts = {
        "reel": ctx["reel"],
        "film_format": fmt,
        "frame_rate": rate,
        "items": [
            {
                "clip": it["clip"],
                "key_log": it["key_log"],
                "key_mat": it["key_mat"],
                "tc_in": it["tc_in"],
                "tc_out": it["tc_out"],
                "logged_frames": it["logged_frames"],
            }
            for it in items
        ],
    }
    return {
        "id": f"v-{tag}-{index:02d}",
        "sample_no": 730,
        "input": text,
        "facts": facts,
    }


def templ(text):
    out = []
    i = 0
    while i < len(text):
        if text[i].isdigit():
            while i < len(text) and text[i].isdigit():
                i += 1
            out.append("0")
        elif text[i].isspace():
            while i < len(text) and text[i].isspace():
                i += 1
            out.append(" ")
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def fold(text):
    return " ".join(text.lower().split())


def has_number(text, value):
    want = str(abs(int(value)))
    i = 0
    n = len(text)
    while i < n:
        prev = text[i - 1] if i else ""
        if text[i].isdigit() and prev not in "0123456789.":
            j = i
            digits = []
            while j < n and text[j].isdigit():
                digits.append(text[j])
                j += 1
            while (
                j + 3 < n
                and text[j] == ","
                and text[j + 1:j + 4].isdigit()
                and (j + 4 == n or not text[j + 4].isdigit())
            ):
                digits.extend(text[j + 1:j + 4])
                j += 4
            if "".join(digits) == want and (j == n or not text[j].isdigit()):
                return True
            i = j if j > i else i + 1
        else:
            i += 1
    return False


def is_key(value):
    parts = value.split(" ")
    if len(parts) != 3 or len(parts[0]) != 2 or not parts[0].isalpha() or not parts[0].isupper():
        return False
    if len(parts[1]) != 2 or not parts[1].isdigit() or parts[2].count("+") != 1:
        return False
    foot, fr = parts[2].split("+")
    return len(foot) == 4 and foot.isdigit() and len(fr) == 2 and fr.isdigit()


def is_tc(value):
    parts = value.split(":")
    return len(parts) == 4 and all(len(part) == 2 and part.isdigit() for part in parts)


def audit(rows):
    seen_id = set()
    seen_fold = set()
    shares = {}
    formats = set()
    rates = set()
    allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-")
    for row in rows:
        if set(row) != {"id", "sample_no", "input", "facts"}:
            return "keys"
        body = row["id"][2:] if row["id"].startswith("v-") else ""
        if not body or len(body) > 40 or any(ch not in allowed for ch in body):
            return "id"
        if row["id"] in seen_id or fold(row["input"]) in seen_fold:
            return "dup"
        seen_id.add(row["id"])
        seen_fold.add(fold(row["input"]))
        shares[templ(row["input"])] = shares.get(templ(row["input"]), 0) + 1
        facts = row["facts"]
        text = row["input"]
        if set(facts) != {"reel", "film_format", "frame_rate", "items"}:
            return "facts"
        formats.add(facts["film_format"])
        rates.add(facts["frame_rate"])
        if not stated(text, facts["reel"]):
            return "reel"
        if not any(stated(text, cue, True) for cue in FMT_CUES[facts["film_format"]]):
            return "gauge"
        if any(
            stated(text, cue, True)
            for other, cues in FMT_CUES.items()
            if other != facts["film_format"]
            for cue in cues
        ):
            return "gauge mix"
        if not any(stated(text, cue, True) for cue in RATE_CUES[facts["frame_rate"]]):
            return "rate"
        if any(
            stated(text, cue, True)
            for other, cues in RATE_CUES.items()
            if other != facts["frame_rate"]
            for cue in cues
        ):
            return "rate mix"
        if "out of" in text.lower() or "divided by" in text.lower():
            return "formula"
        for it in facts["items"]:
            if set(it) != {"clip", "key_log", "key_mat", "tc_in", "tc_out", "logged_frames"}:
                return "item"
            for key in ("clip", "key_log", "key_mat", "tc_in", "tc_out"):
                if not isinstance(it[key], str) or not it[key].strip() or not stated(text, it[key]):
                    return key
            if not is_key(it["key_log"]) or not is_key(it["key_mat"]) or not is_tc(it["tc_in"]) or not is_tc(it["tc_out"]):
                return "shape"
            if isinstance(it["logged_frames"], bool) or not isinstance(it["logged_frames"], int):
                return "int"
            if not has_number(text, it["logged_frames"]):
                return "number"
    if len(rows) >= 2 and len(formats) < 2:
        return "formats"
    if len(rows) >= 3 and len(rates) < 2:
        return "rates"
    if rows and max(shares.values()) > len(rows) // 2:
        return "template"
    return ""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    fmt_off = hashlib.sha256(f"{args.seed}-{0}".encode()).digest()[0] % 2
    rate_off = hashlib.sha256(f"{args.seed}-{1}".encode()).digest()[0] % 3
    lay_off = hashlib.sha256(f"{args.seed}-{2}".encode()).digest()[0] % 10
    fmt_seen = {"35mm": 0, "16mm": 0}
    rate_seen = {"24": 0, "25": 0, "30": 0}
    rows = [
        build_row(args.seed, i, fmt_off, rate_off, lay_off, fmt_seen, rate_seen)
        for i in range(args.per_task)
    ]
    problem = audit(rows)
    if problem:
        sys.stderr.write(problem + "\n")
        sys.exit(1)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
