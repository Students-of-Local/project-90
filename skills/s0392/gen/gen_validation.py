import argparse
import hashlib
import json
import sys

PROJECTS = [
    "Harbor Pump Station",
    "Cedar Ridge Lab Annex",
    "Willow Creek Footbridge",
    "Northgate Transit Canopy",
    "Maple Yard Office",
    "Stonebridge Culvert",
    "Pine Hollow Reservoir",
    "Eastport Loading Dock",
    "Fairview Pump House",
    "Larkspur Signal Box",
    "Granite Pass Overpass",
    "Brookside Weir",
    "Elm Street Substation",
    "Cobalt Bay Terminal",
    "Redwood Flume",
    "Slate Run Bridge",
    "Juniper Hill Tank",
    "Marsh Landing Pier",
    "Quarry Road Retaining Wall",
    "Silver Fork Siphon",
]

D1 = [
    [18, 18, 16],
    [12, 12],
    [20, 20, 20],
    [14, 14, 14],
    [22, 18],
    [16, 16, 16, 16],
    [10, 10, 10],
    [24, 24],
    [15, 15, 15],
    [19, 19],
]

D2 = [
    [15, 15],
    [20, 20, 20],
    [12, 12],
    [18, 18],
    [16, 16, 16],
    [14, 14],
    [22, 22],
    [10, 10, 10],
    [24, 20],
    [17, 17],
]

THICK = [6, 8, 10, 12]
NOTES = [3000, 4000, 3500, 5000]
SPEC = [4000, 3500, 5000, 3000]
WASTE = [5, 10, 7.5, 12]
SPACING = [12, 14, 16, 18, 20]
BARS = ["#3", "#4", "#5", "#6"]

CUE = {
    "#3": ["#3 bars", "No. 3 bars"],
    "#4": ["#4 bars", "No. 4 bars"],
    "#5": ["#5 bars", "No. 5 bars"],
    "#6": ["#6 bars", "No. 6 bars"],
}


def fmt_bays(xs):
    return ", ".join(f"{x}'-0\"" for x in xs)


def render(t, f):
    p = f["project_name"]
    d1 = fmt_bays(f["direction_1_bays_ft"])
    d2 = fmt_bays(f["direction_2_bays_ft"])
    th = f["thickness_in"]
    ns = f"{f['notes_strength_psi']:,}"
    ss = f"{f['spec_strength_psi']:,}"
    w = f["waste_pct"]
    ws = f"{w}%" if t % 2 == 0 else f"{w} percent"
    cue = CUE[f["bar_size"]][t % 2]
    sp = f["bar_spacing_in"]

    if t == 0:
        return f"""{p}
CIVIL / STRUCTURAL — SLAB PLAN
TITLE BLOCK
Project: {p}
Sheet: S-101 | Rev: C | Date: 2024-11-08
PLAN NOTES
1. Slab thickness {th} in.
2. Concrete strength (notes) {ns} psi.
3. Waste allowance {ws}.
4. Slab mat {cue} at {sp} in o.c. each way.
GRID DIMENSIONS
Dir 1: {d1}
Dir 2: {d2}
SPECIFICATION 03 30 00
Concrete shall reach {ss} psi at 28 days."""

    if t == 1:
        return f"""PROJECT: {p}
SPEC SECTION 03 30 00 — CAST-IN-PLACE CONCRETE
2.1 Concrete strength: {ss} psi minimum at 28 days.
2.2 Slab thickness: {th} in.
2.3 Waste: {ws}.
2.4 Reinforcement: {cue}, {sp} in o.c. each way.
GENERAL NOTES
Design strength per notes: {ns} psi.
Title block: {p}, Sheet S-102, Rev B, 2025-02-14.
Plan grid: first direction {d1}; second direction {d2}."""

    if t == 2:
        return f"""STRUCTURAL SHEET — {p}
+------------------------------+
| Project: {p}                 |
| Sheet: S-201  Rev: A         |
+------------------------------+
SCHEDULE
Thickness ........ {th} in
Notes strength ... {ns} psi
Spec strength .... {ss} psi
Waste ............ {ws}
Bar size ......... {cue}
Bar spacing ...... {sp} in
GRID
Direction 1: {d1}
Direction 2: {d2}"""

    if t == 3:
        return f"""{p} — FOUNDATION SLAB
General Notes (GN-1):
GN-1.1 Slab is {th} in thick.
GN-1.2 Design strength per notes: {ns} psi.
GN-1.3 Add {ws} for waste.
GN-1.4 Mat reinforcement: {cue} spaced {sp} in o.c.
Structural Specification 03 30 00, para 2.4: {ss} psi minimum.
Plan: Direction 1 bays {d1}. Direction 2 bays {d2}.
Title block project name: {p}."""

    if t == 4:
        return f"""CIVIL WORKS — {p}
Sheet S-301, Rev 0
PLAN NOTES (PN):
PN-1 Slab: {th} in.
PN-2 f'c notes: {ns} psi.
PN-3 Waste: {ws}.
PN-4 Reinf: {cue} @ {sp} in o.c.
SPEC 03 30 00: f'c spec {ss} psi.
GRID: D1 {d1} | D2 {d2}
PROJECT TITLE: {p}"""

    if t == 5:
        return f"""{p}
STRUCTURAL SPECIFICATION EXCERPT
Section 03 30 00
3.1 Design compressive strength: {ss} psi.
3.2 Slab thickness: {th} in.
3.3 Waste factor: {ws}.
3.4 Mat bars: {cue} at {sp} in o.c.
DRAWING NOTES
Strength in general notes: {ns} psi.
Title block project: {p}.
Grid lines: direction 1 {d1}; direction 2 {d2}."""

    if t == 6:
        return f"""DRAWING TITLE: {p}
SHEET S-401 / REV 2
MATERIAL REQUIREMENTS
- Concrete: {ns} psi per notes; {ss} psi per spec.
- Slab: {th} in.
- Waste: {ws}.
- Reinforcement: {cue}, {sp} in o.c. each way.
DIMENSIONS
Direction 1: {d1}
Direction 2: {d2}
PROJECT NAME IN TITLE BLOCK: {p}"""

    if t == 7:
        return f"""{p} / S-501
SPECIFICATION 03 30 00
4.1 {ss} psi minimum.
4.2 Thickness {th} in.
4.3 Waste {ws}.
4.4 {cue} at {sp} in o.c.
PLAN NOTES
Notes strength {ns} psi.
Title block: {p}.
Bays direction 1: {d1}.
Bays direction 2: {d2}."""

    if t == 8:
        return f"""PROJECT {p}
CIVIL STRUCTURAL
SHEET S-601
GENERAL NOTES
G1 Thickness: {th} in
G2 Notes strength: {ns} psi
G3 Spec strength: {ss} psi
G4 Waste: {ws}
G5 Bars: {cue} at {sp} in o.c.
GRID
1: {d1}
2: {d2}
TITLE BLOCK PROJECT: {p}"""

    return f"""{p}
SLAB PLAN — SHEET S-701
TITLE BLOCK
Project name: {p}
Rev: D
PLAN
Thickness {th} in.
Notes strength {ns} psi.
Spec strength {ss} psi.
Waste {ws}.
Mat {cue} at {sp} in o.c.
Direction 1 bays: {d1}
Direction 2 bays: {d2}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()

    seed = args.seed
    n_rows = args.per_task
    seed_digest = hashlib.sha256(seed.encode()).digest()
    rot = int.from_bytes(seed_digest[:4], "big")

    for n in range(n_rows):
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        project = PROJECTS[(rot + n) % len(PROJECTS)]
        d1 = D1[int.from_bytes(digest[0:2], "big") % len(D1)]
        d2 = D2[int.from_bytes(digest[2:4], "big") % len(D2)]
        th = THICK[int.from_bytes(digest[4:6], "big") % len(THICK)]
        ns = NOTES[int.from_bytes(digest[6:8], "big") % len(NOTES)]
        ss = SPEC[int.from_bytes(digest[8:10], "big") % len(SPEC)]
        w = WASTE[int.from_bytes(digest[10:12], "big") % len(WASTE)]
        sp = SPACING[int.from_bytes(digest[12:14], "big") % len(SPACING)]
        bar = BARS[(rot + n) % len(BARS)]

        facts = {
            "project_name": project,
            "direction_1_bays_ft": d1,
            "direction_2_bays_ft": d2,
            "thickness_in": th,
            "notes_strength_psi": ns,
            "spec_strength_psi": ss,
            "waste_pct": w,
            "bar_size": bar,
            "bar_spacing_in": sp,
        }
        text = render((rot + n) % 10, facts)
        row = {
            "id": f"v-392-{n:02d}",
            "sample_no": 392,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
