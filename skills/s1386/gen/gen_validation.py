import argparse
import hashlib
import json

SAMPLE_NO = 1386

POOL = [
    "Bore A", "Bore B", "Bore C", "Slot width", "Chamfer",
    "Flange face", "Hub length", "Keyseat depth", "Face width", "Groove width",
    "Pilot nose", "Step length", "Pocket depth", "Center web", "Land width",
    "Neck relief", "Shoulder length", "Rib height", "Pad face", "Window width",
    "Drive tongue", "Rail length", "Ear thickness", "Boss height", "Lip width",
    "Channel depth", "End recess", "Spot face", "Counter bore", "Stem length",
]

STEMS = ["BRK", "FLG", "HSG", "PLT", "SHF", "CVR", "MNT", "LVR", "COL", "HUB", "YOK", "ARM"]

PLANS = [
    [("within", "exact"), ("within", "inside")],
    [("within", "inside"), ("out", "outside")],
    [("out", "outside"), ("missing", "none")],
    [("within", "exact"), ("out", "outside"), ("missing", "none")],
    [("missing", "none"), ("within", "inside")],
    [("out", "outside"), ("out", "outside"), ("within", "exact")],
    [("within", "inside"), ("missing", "none"), ("out", "outside"), ("within", "exact")],
    [("out", "outside"), ("within", "inside"), ("within", "inside")],
    [("missing", "none"), ("missing", "none"), ("out", "outside")],
    [("within", "exact"), ("within", "inside"), ("out", "outside")],
]

CUES = {
    "within": ("within", "in tolerance"),
    "out": ("out", "exceeds"),
    "missing": ("absent", "not programmed"),
}

TAILS = {
    "within": "within the print band",
    "in tolerance": "in tolerance",
    "out": "out on this pass",
    "exceeds": "exceeds the print band",
    "absent": "absent from the source",
    "not programmed": "not programmed",
}

SOURCES = [
    "encoded tape",
    "computer printout",
    "encoded tape",
    "computer printout",
    "encoded tape",
    "computer printout",
    "encoded tape",
    "computer printout",
    "computer printout",
    "encoded tape",
]

INTROS = [
    "PUNCHED-REEL JACKET\nCedar cell, second shift, metric horizontal mill.\nCompare the encoded tape with the original part specifications and the blueprints to verify accuracy of instructions.\nThe reel leader is scratched. Blocks below were reread from the clean copy. A sister casting in the other crib is a different job and is not on this jacket.",
    "FANFOLD-LISTING\nPages torn from the post processor. The first fold is ripped.\nCompare this computer printout with the original part specifications and the blueprints to verify accuracy of instructions.\nAn unsigned bench draft in the tray is not the listing transcribed here.",
    "TRAVELER-ROUTER\nFinish pass, tombstone fixture, flood coolant.\nCompare the encoded tape tied to this traveler with the original part specifications and the blueprints to verify accuracy of instructions.\nA pencil note naming a different fixture was erased and is not a callout.",
    "OFFICE-MEMO\nFrom the program desk to the cell lead. The pages below are the desk copy.\nCompare the attached computer printout with the original part specifications and the blueprints to verify accuracy of instructions.\nThe warm-up sheet in the other folder is a different job.",
    "CRIB-CARD\nFiled behind the print after an older card for a sister job was removed.\nCompare the encoded tape named on this card with the original part specifications and the blueprints to verify accuracy of instructions.\nOnly this copy is to be hung with the reel.",
    "FIRST-ARTICLE FOLDER\nInitials: ______\nThis folder holds computer printouts from the post. The marks above are for initials and are not callouts.\nCompare this computer printout with the original part specifications and the blueprints to verify accuracy of instructions.\nFigures below were taken from the masters, not from memory.",
    "CONFORMANCE-LOG\nTape audit for the night run. A voided row was struck from this sheet and is not copied again.\nCompare the encoded tape transcribed here with the original part specifications and the blueprints to verify accuracy of instructions.\nThe coolant note and the fixture sketch in the margin are not callouts.",
    "BENCH-SHEET\nA coffee stain covers the corner mark and does not cover any figure.\nCompare the computer printout in the source section with the original part specifications and the blueprints to verify accuracy of instructions.\nPlanning stamped the masters. The listing supplied the prepared moves.",
    "ROUTING-PACKET\nThe job drawer holds computer printouts. This is the packet issued with the job.\nCompare the computer printout below with the original part specifications and the blueprints to verify accuracy of instructions.\nWarm-up lines from the other packet are not callouts on this job.",
    "NIGHT-LOG\nCompare encoded tapes on this shift with the original part specifications and the blueprints to verify accuracy of instructions.\nThis entry is the reel that was on the bench. The day shift left the print on the hook. Callouts were read from that print and from the spec sheet, not from memory.",
]

ORDERS = [
    ("source", "spec", "blue"),
    ("blue", "spec", "source"),
    ("spec", "source", "blue"),
    ("source", "blue", "spec"),
    ("blue", "source", "spec"),
    ("spec", "blue", "source"),
    ("source", "blue", "spec"),
    ("blue", "source", "spec"),
    ("spec", "source", "blue"),
    ("source", "spec", "blue"),
]

LABELS = [
    "crib stamp",
    "listing audit",
    "traveler tick",
    "memo line",
    "card tick",
    "article line",
    "log tick",
    "bench note",
    "packet result",
    "night note",
]

ENDINGS = [
    "End of punched reel jacket. Hang the reel only after the stamps are on this sheet.",
    "End of fanfold listing. Refold the pages into the job pouch.",
    "End of traveler. Return the traveler to the cell rack.",
    "End of office memo. File the desk copy with the job folder.",
    "End of crib card. Slide the card into the print pocket.",
    "End of first-article folder. Leave the folder at the machine.",
    "End of conformance log. The struck row stays off this sheet.",
    "End of bench sheet. The stain is dry.",
    "End of routing packet. Warm-up lines from the other packet stay off this packet.",
    "End of night log. The day-shift print goes back on the bench hook.",
]

SPEC_BASIC = [
    "Spec sheet basic size {n} mm",
    "Spec sheet entry, basic size {n} mm",
    "Basic size copied from the spec sheet is {n} mm",
    "The spec sheet shows basic size {n} mm",
    "Basic size {n} mm as written on the spec sheet",
    "From the locked spec sheet, basic size {n} mm",
    "Hand copy of the spec sheet basic size {n} mm",
    "Spec sheet line for basic size {n} mm",
    "Basic size on the spec sheet reads {n} mm",
    "Recorded basic size {n} mm on the spec sheet",
]

SPEC_BAND = [
    "Spec sheet allowance either way {n} mm",
    "Allowance either way on the spec sheet {n} mm",
    "The spec sheet permits either way {n} mm",
    "Either-way allowance on the spec sheet is {n} mm",
    "Spec sheet band either way {n} mm",
    "Either way the spec sheet allows {n} mm",
    "Allowance copied either way from the spec sheet {n} mm",
    "Spec sheet either-way allowance {n} mm",
    "From the spec sheet, allowance either way {n} mm",
    "The locked spec sheet allows either way {n} mm",
]

BLUE_BASIC = [
    "Blueprint basic size {n} mm",
    "Balloon basic size {n} mm",
    "Print basic size {n} mm",
    "The blueprint shows basic size {n} mm",
    "Basic size {n} mm as ballooned on the blueprint",
    "From the released blueprint, basic size {n} mm",
    "Blueprint line for basic size {n} mm",
    "Basic size on the blueprint reads {n} mm",
    "Title block side, basic size {n} mm",
    "Recorded basic size {n} mm on the blueprint",
]

BLUE_BAND = [
    "Blueprint allowance either way {n} mm",
    "Balloon allowance either way {n} mm",
    "The blueprint permits either way {n} mm",
    "Either-way allowance on the blueprint is {n} mm",
    "Blueprint band either way {n} mm",
    "Either way the blueprint allows {n} mm",
    "Allowance copied either way from the blueprint {n} mm",
    "Blueprint either-way allowance {n} mm",
    "From the blueprint, allowance either way {n} mm",
    "The released blueprint allows either way {n} mm",
]

MOVE_PRESENT = [
    "The {source} carries millimeter figure {n} mm",
    "Millimeter figure {n} mm on the {source}",
    "Prepared on the {source} at millimeter figure {n} mm",
    "{source} instruction at millimeter figure {n} mm",
    "Figure taken from the {source} is millimeter figure {n} mm",
    "The {source} lists millimeter figure {n} mm",
    "Millimeter figure {n} mm was prepared on the {source}",
    "Read on the {source} as millimeter figure {n} mm",
    "The {source} move uses millimeter figure {n} mm",
    "On the {source}, millimeter figure {n} mm",
]

MOVE_ABSENT = [
    "Nothing was prepared on the {source}. Commanded millimeter figure {n} mm",
    "The {source} has no move for this callout. Commanded millimeter figure {n} mm",
    "This callout was left off the {source}. Commanded millimeter figure {n} mm",
    "No instruction was placed on the {source}. Commanded millimeter figure {n} mm",
    "The {source} skips this callout. Commanded millimeter figure {n} mm",
    "This callout is not on the {source}. Commanded millimeter figure {n} mm",
    "The {source} never picked up this callout. Commanded millimeter figure {n} mm",
    "Omitted from the {source}. Commanded millimeter figure {n} mm",
    "The {source} shows no prepared move. Commanded millimeter figure {n} mm",
    "No prepared move on the {source}. Commanded millimeter figure {n} mm",
]

SOURCE_HEAD = [
    "ENCODED TAPE BLOCKS",
    "COMPUTER PRINTOUT PAGES",
    "REEL TRANSCRIPTION",
    "POST LISTING",
    "TAPE IMAGE",
    "LISTING DUMP",
    "PUNCHED BLOCKS",
    "FANFOLD PAGES",
    "ISSUED LISTING",
    "BENCH REEL",
]


def mix(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest(), "big")


def pack(hundredths):
    text = "%d.%02d" % (int(hundredths) // 100, int(hundredths) % 100)
    value = json.loads(text)
    return value, str(value)


def allocate(seed, index, j, mode, seen):
    base = index * 1000 + 50 * j + 9
    step = 0
    while step < 400:
        nom_h = 3000 + (mix(seed, base) % 7000) + step * 19
        tol_h = 10 + ((mix(seed, base + 1) + step) % 20)
        if mode == "none":
            prog_h = 0
        elif mode == "exact":
            prog_h = nom_h
        elif mode == "inside":
            mag = 1 + ((mix(seed, base + 2) + step) % (tol_h - 1))
            sign = -1 if ((mix(seed, base + 3) + step) % 2) else 1
            prog_h = nom_h + sign * mag
        else:
            mag = tol_h + 1 + ((mix(seed, base + 2) + step) % 20)
            sign = -1 if ((mix(seed, base + 3) + step) % 2) else 1
            prog_h = nom_h + sign * mag
        if mode == "none":
            ok = nom_h > tol_h
        elif mode in ("exact", "inside"):
            ok = prog_h > 0 and abs(prog_h - nom_h) <= tol_h
        else:
            ok = prog_h > 0 and abs(prog_h - nom_h) > tol_h
        if ok:
            nom_v, nom_s = pack(nom_h)
            tol_v, tol_s = pack(tol_h)
            if prog_h == 0:
                prog_v, prog_s = 0, "0"
            else:
                prog_v, prog_s = pack(prog_h)
            fresh = {nom_s, tol_s}
            if prog_h != 0 and prog_s != nom_s:
                fresh.add(prog_s)
            if fresh.isdisjoint(seen):
                seen.update(fresh)
                return {
                    "nominal": nom_v,
                    "nominal_s": nom_s,
                    "tol": tol_v,
                    "tol_s": tol_s,
                    "programmed": prog_v,
                    "programmed_s": prog_s,
                }
        step += 1
    nom_h = 8000 + index * 300 + j * 70
    tol_h = 18
    if mode == "none":
        prog_h = 0
    elif mode == "exact":
        prog_h = nom_h
    elif mode == "inside":
        prog_h = nom_h - 4
    else:
        prog_h = nom_h + 60
    nom_v, nom_s = pack(nom_h)
    tol_v, tol_s = pack(tol_h)
    if prog_h == 0:
        prog_v, prog_s = 0, "0"
    else:
        prog_v, prog_s = pack(prog_h)
    seen.update({nom_s, tol_s})
    if prog_h != 0:
        seen.add(prog_s)
    return {
        "nominal": nom_v,
        "nominal_s": nom_s,
        "tol": tol_v,
        "tol_s": tol_s,
        "programmed": prog_v,
        "programmed_s": prog_s,
    }


def build_case(seed, index):
    plan = PLANS[index % len(PLANS)]
    stem = STEMS[index % len(STEMS)]
    series = 4000 + index * 500 + (mix(seed, index * 1000 + 1) % 400)
    part = "%s-%d" % (stem, series)
    cursor = mix(seed, index * 1000 + 2) % len(POOL)
    names = []
    shift = 0
    while len(names) < len(plan):
        cand = POOL[(cursor + shift) % len(POOL)]
        shift += 1
        if cand not in names:
            names.append(cand)
    seen = set()
    feats = []
    for j, (status, mode) in enumerate(plan):
        dims = allocate(seed, index, j, mode, seen)
        dims["name"] = names[j]
        dims["status"] = status
        dims["cue"] = CUES[status][(index + j) % 2]
        feats.append(dims)
    return part, feats


def dim_block(title, feats, style, kind):
    basic = SPEC_BASIC if kind == "spec" else BLUE_BASIC
    band = SPEC_BAND if kind == "spec" else BLUE_BAND
    lines = [title]
    for feat in feats:
        pair = [
            basic[style].format(n=feat["nominal_s"]),
            band[style].format(n=feat["tol_s"]),
        ]
        if style % 2:
            pair.reverse()
        lines.append(feat["name"])
        lines.extend(pair)
        lines.append("")
    return "\n".join(lines).rstrip()


def source_block(feats, style, source):
    lines = [SOURCE_HEAD[style], "Source document: %s" % source]
    present = MOVE_PRESENT[style]
    absent = MOVE_ABSENT[style]
    for feat in feats:
        lines.append(feat["name"])
        if feat["status"] == "missing":
            lines.append(absent.format(source=source, n=feat["programmed_s"]))
        else:
            lines.append(present.format(source=source, n=feat["programmed_s"]))
        lines.append("")
    return "\n".join(lines).rstrip()


def part_block(part):
    return "\n".join([
        "Spec sheet part number",
        part,
        "Those characters are the whole part number.",
        "A sheet revision mark, when one is written, stays beside that line and is not joined to that number.",
        "Blueprint title block part number",
        part,
    ])


def slash_sheet(feats):
    lines = [
        "CALL SHEET",
        "Each row is callout, then basic size mm, then allowance either way mm, then prepared figure mm.",
    ]
    for feat in feats:
        lines.append(
            "%s / %s / %s / %s"
            % (feat["name"], feat["nominal_s"], feat["tol_s"], feat["programmed_s"])
        )
    return "\n".join(lines)


def narrative(feats, source):
    lines = ["BENCH NARRATIVE"]
    for feat in feats:
        lines.append(
            "Callout %s was checked on the spec sheet at basic size %s mm and on the blueprint at basic size %s mm. Both masters use an either-way allowance of %s mm."
            % (feat["name"], feat["nominal_s"], feat["nominal_s"], feat["tol_s"])
        )
        if feat["status"] == "missing":
            lines.append(
                "Nothing was prepared on the %s for that callout. Commanded millimeter figure %s mm."
                % (source, feat["programmed_s"])
            )
        else:
            lines.append(
                "The %s carries millimeter figure %s mm for that callout."
                % (source, feat["programmed_s"])
            )
    return "\n".join(lines)


def document(index, part, feats):
    style = index % 10
    source = SOURCES[style]
    blocks = {
        "source": source_block(feats, style, source),
        "spec": dim_block("ORIGINAL PART SPECIFICATIONS", feats, style, "spec"),
        "blue": dim_block("BLUEPRINTS", feats, style, "blue"),
    }
    parts = [INTROS[style], "", part_block(part), ""]
    for key in ORDERS[style]:
        parts.append(blocks[key])
        parts.append("")
    if style == 7:
        parts.append(slash_sheet(feats))
        parts.append("")
    if style == 9:
        parts.append(narrative(feats, source))
        parts.append("")
    parts.append("ACCURACY OF INSTRUCTIONS")
    for feat in feats:
        parts.append(
            "The %s for %s reads: %s."
            % (LABELS[style], feat["name"], TAILS[feat["cue"]])
        )
    parts.append(ENDINGS[style])
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for index in range(args.per_task):
        part, feats = build_case(args.seed, index)
        row = {
            "id": "v-t1386-%02d" % index,
            "sample_no": SAMPLE_NO,
            "input": document(index, part, feats),
            "facts": {
                "part_no": part,
                "features": [
                    {
                        "name": feat["name"],
                        "nominal": feat["nominal"],
                        "tol": feat["tol"],
                        "programmed": feat["programmed"],
                        "status": feat["status"],
                    }
                    for feat in feats
                ],
            },
        }
        print(json.dumps(row, ensure_ascii=True))


if __name__ == "__main__":
    main()
