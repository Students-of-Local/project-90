import argparse
import hashlib
import json
import sys

SCHOOLS = [
    "Cedar Hollow Elementary", "Birchwood Primary", "Sunfield Kindergarten Center",
    "Riverbend Elementary", "Oak Meadow Primary", "Willow Creek Elementary",
    "Fairview Kindergarten", "Meadow Lane Primary", "Stonebridge Elementary",
    "Pinecrest Primary", "Harbor Light Elementary", "Elm Grove Kindergarten",
]
UNITS = [
    "Garden Growers", "Shape Safari", "Weather Watchers", "Color Carnival",
    "Sound Explorers", "Number Nook", "Letter Land", "Feelings Forest",
    "Motion Makers", "Story Builders", "Pattern Path", "Texture Table",
]
GUIDELINES = [
    "Regional Kindergarten Readiness Guide", "State Pre-K Content Standards",
    "County Early Childhood Framework", "State Core Kindergarten Standards",
    "Metro District Learning Targets", "Regional Early Learning Benchmarks",
]
DOMAINS = ["literacy", "math", "communication", "social_emotional", "motor"]
DOMAIN_CUES = {
    "literacy": ["literacy", "reading", "phonics"],
    "math": ["math", "counting", "number sense"],
    "communication": ["communication", "speaking and listening"],
    "social_emotional": ["social emotional", "social-emotional", "feelings"],
    "motor": ["motor", "fine motor", "gross motor"],
}
CODE_POOLS = {
    "literacy": ["K.RF.1", "K.RF.2", "K.RF.3", "K.L.4"],
    "math": ["K.CC.1", "K.CC.2", "K.OA.3", "K.NBT.1"],
    "communication": ["K.SL.1", "K.SL.2", "KC.4", "KC.5a"],
    "social_emotional": ["K.SE.1", "K.SE.2", "K.SSE.3"],
    "motor": ["KM.1", "KM.2", "K.MOT.3"],
}
MEAS_CUES = ["will identify", "will name", "will count", "will match", "will point to", "will trace"]
VAGUE_CUES = ["will understand", "will know", "will appreciate", "will learn about", "will be aware of"]
MATERIALS = ["picture_cards", "manipulatives", "visual_schedule", "no_materials"]
MAT_CUES = {
    "picture_cards": ["picture cards", "photo cards"],
    "manipulatives": ["manipulatives", "counting bears", "linking cubes"],
    "visual_schedule": ["visual schedule", "schedule strip"],
    "no_materials": ["no materials needed"],
}
ACT_NAMES = [
    "Rhyme Time Circle", "Counting Bear Sort", "Feelings Check-In",
    "Bead Threading Station", "Show And Tell Turns", "Story Sequence Cards",
    "Morning Routine Walk", "Letter Sound Hunt", "Pattern Clip Line",
    "Turn Taking Talk", "Sky Watch Chart", "Color Sort Tray",
    "Name Tracing Table", "Balance Beam Path", "Puppet Chat Corner",
    "Number Line Hop", "Photo Match Wall", "Stretch And Reach Break",
    "Chant And Clap", "Shape Hunt Rug", "Emotion Face Mirror",
    "Listen And Draw", "Thread The Lace", "Count The Steps",
]
REQ_MINUTES = [60, 75, 90, 100, 120, 150]


def dig(seed, n, tag):
    return hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()


def pick(seed, n, tag, opts):
    return opts[int(dig(seed, n, tag), 16) % len(opts)]


def rint(seed, n, tag, lo, hi):
    return lo + int(dig(seed, n, tag), 16) % (hi - lo + 1)


def build_facts(seed, n, base):
    school = SCHOOLS[(n + base) % len(SCHOOLS)]
    unit = UNITS[(n + base // 5) % len(UNITS)]
    guideline = GUIDELINES[(n + base // 11) % len(GUIDELINES)]
    req = pick(seed, n, "req", REQ_MINUTES)

    ns = 3 + int(dig(seed, n, "ns"), 16) % 2
    standards = []
    dom_cues = []
    used_codes = set()
    for i in range(ns):
        dom = DOMAINS[(n + i) % len(DOMAINS)]
        cue = pick(seed, n, f"dc{i}", DOMAIN_CUES[dom])
        code = pick(seed, n, f"sc{i}", CODE_POOLS[dom])
        attempt = 0
        while code in used_codes:
            attempt += 1
            code = pick(seed, n, f"sc{i}x{attempt}", CODE_POOLS[dom])
        used_codes.add(code)
        week = rint(seed, n, f"wk{i}", 1, 6)
        standards.append({"code": code, "domain": dom, "week": week})
        dom_cues.append(cue)

    na = 3 + int(dig(seed, n, "na"), 16) % 3
    activities = []
    act_render = []
    all_codes = [s["code"] for s in standards]
    distractors = [c for pool in CODE_POOLS.values() for c in pool if c not in all_codes]
    for i in range(na):
        name = ACT_NAMES[(n * 7 + i * 3) % len(ACT_NAMES)]
        if i == 0:
            ow = "measurable" if n % 2 == 0 else "needs_rewrite"
        else:
            ow = pick(seed, n, f"ow{i}", ["measurable", "needs_rewrite"])
        obj_cue = pick(seed, n, f"oc{i}", MEAS_CUES if ow == "measurable" else VAGUE_CUES)
        if i == 0:
            mat = MATERIALS[n % len(MATERIALS)]
        else:
            mat = pick(seed, n, f"mt{i}", MATERIALS)
        mat_cue = pick(seed, n, f"mc{i}", MAT_CUES[mat])
        minutes = rint(seed, n, f"min{i}", 10, 45)
        if distractors and pick(seed, n, f"mtch{i}", [True, False]):
            sc = standards[i % ns]["code"]
        elif distractors:
            sc = pick(seed, n, f"dis{i}", distractors)
        else:
            sc = standards[i % ns]["code"]
        activities.append({
            "name": name,
            "standard_code": sc,
            "minutes": minutes,
            "objective_wording": ow,
            "materials": mat,
        })
        act_render.append({"obj_cue": obj_cue, "mat_cue": mat_cue})

    facts = {
        "school_name": school,
        "unit_title": unit,
        "guideline_name": guideline,
        "required_minutes": req,
        "standards": standards,
        "activities": activities,
    }
    return facts, dom_cues, act_render


def t0(f, dc, ar):
    L = [f["school_name"], "Kindergarten Unit Planning Packet",
         f"Curriculum basis: {f['guideline_name']}", "",
         f"Unit plan draft: {f['unit_title']}", "",
         f"Standards pacing excerpt from {f['guideline_name']}",
         "Code         Domain                  Week"]
    for s, c in zip(f["standards"], dc):
        L.append(f"{s['code']:<12} {c:<22} {s['week']}")
    L.append("")
    L.append(f"Planning rule: at least {f['required_minutes']} minutes per week of activity time must be aligned to the standards above.")
    L.append("")
    L.append("Teacher draft activities (not yet reconciled with the pacing guide):")
    for i, (a, r) in enumerate(zip(f["activities"], ar), 1):
        L.append(f"{i}. {a['name']}")
        L.append(f"   Objective: Students {r['obj_cue']} the target during the lesson.")
        L.append(f"   Time {a['minutes']} min/week; materials: {r['mat_cue']}; coded to {a['standard_code']}")
    return "\n".join(L)


def t1(f, dc, ar):
    L = [f"From the curriculum office to {f['school_name']}",
         f"Re: draft unit for {f['unit_title']}", "",
         f"Please align the following draft to {f['guideline_name']}.", "",
         f"{f['guideline_name']} - pacing table",
         "Week   Code          Domain"]
    for s, c in zip(f["standards"], dc):
        L.append(f"{s['week']:<6} {s['code']:<13} {c}")
    L.append("")
    L.append(f"Reminder: {f['required_minutes']} minutes per week minimum must be spent on standard-aligned activities.")
    L.append("")
    L.append("Attached is the teacher's working draft:")
    for a, r in zip(f["activities"], ar):
        L.append(f"- {a['name']} ({a['minutes']} min/week). Students {r['obj_cue']} the target. Materials on hand: {r['mat_cue']}. Teacher wrote the code {a['standard_code']} beside it.")
    return "\n".join(L)


def t2(f, dc, ar):
    L = [f"{f['school_name']} - weekly planning worksheet",
         f"Unit plan draft: {f['unit_title']}",
         f"Governing document: {f['guideline_name']}", "",
         "Standards to cover (code / what it targets / pacing week):"]
    for s, c in zip(f["standards"], dc):
        L.append(f"  {s['code']} - {c} - week {s['week']}")
    L.append("")
    L.append(f"Target: no fewer than {f['required_minutes']} minutes weekly on these standards.")
    L.append("")
    L.append("Draft blocks:")
    for a, r in zip(f["activities"], ar):
        L.append(f"  * {a['name']}: {a['minutes']} minutes. Objective - students {r['obj_cue']} the target. Supply: {r['mat_cue']}. Standard noted: {a['standard_code']}")
    return "\n".join(L)


def t3(f, dc, ar):
    L = [f"Subject: {f['unit_title']} draft - {f['school_name']}", "",
         f"I pulled the pacing rows out of {f['guideline_name']} for you:",
         "  code | domain | week"]
    for s, c in zip(f["standards"], dc):
        L.append(f"  {s['code']} | {c} | {s['week']}")
    L.append("")
    L.append(f"You know the rule - {f['required_minutes']} minutes a week at minimum has to line up with those rows.")
    L.append("")
    L.append("Here's what I have drafted so far:")
    for a, r in zip(f["activities"], ar):
        L.append(f"  {a['name']} - students {r['obj_cue']} the target, {a['minutes']} min, using {r['mat_cue']}, tagged {a['standard_code']}")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    N = args.per_task
    base = int(hashlib.sha256(seed.encode()).hexdigest(), 16)
    templates = [t0, t1, t2, t3]
    out = sys.stdout
    for n in range(N):
        facts, dc, ar = build_facts(seed, n, base)
        tpl = templates[(n + base) % len(templates)]
        inp = tpl(facts, dc, ar)
        row = {"id": f"v-702-{n:02d}", "sample_no": 702, "input": inp, "facts": facts}
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
