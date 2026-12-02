#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def num(x):
    return int(x) if float(x).is_integer() else float(x)


def fmt(x):
    return str(int(x)) if float(x).is_integer() else str(x)


ENERGY = [4, 6, 10, 15, 18]
DOSE = [45, 50.4, 54, 60, 66, 70]
ORGAN = [20, 30, 40, 45, 50]
WIDTH = [5.0, 6.5, 8.0, 10.0, 12.0]
LENGTH = [6.0, 8.0, 10.0, 12.0, 14.0]
SLOPE = [10, 15, 20, 25, 30, 45]
DEPTH = [4.0, 5.5, 7.0, 8.5, 10.0, 12.0]
WEDGE = [15, 30, 45, 60]
SHIELD = [0.5, 1.0, 1.5, 2.0, 2.5]
FX = [20, 25, 28, 30, 33, 35]
DEVICES = ["compensator", "shield", "wedge"]
CUES = {
    "compensator": ["compensator"],
    "shield": ["shield", "shielding"],
    "wedge": ["wedge", "wedge filter"],
}


def T0(v):
    return (
        f"DEPARTMENT OF RADIATION ONCOLOGY\n"
        f"Treatment Planning Worksheet \u2014 External Beam\n"
        f"Plan identifier: {v['pid']}\n"
        f"Diagnosis: left breast, {v['fx']} fractions.\n"
        f"Prescribed dose to PTV: {v['dose']} Gy.\n"
        f"Nominal beam quality: {v['energy']} MV.\n"
        f"Spinal cord tolerance for this plan: {v['organ']} Gy.\n"
        f"Jaw settings at 100 cm SAD \u2014 width {v['w']} cm, length {v['l']} cm.\n"
        f"Skin-to-target depth along the central axis: {v['depth']} cm.\n"
        f"Surface obliquity measured across the entry: {v['slope']} degrees.\n"
        f"Wedge stock set aside by physics: {v['wedge']} degrees.\n"
        f"Block tray shielding stock on hand: {v['shield']} cm.\n"
        f"Requested beam modifier: {v['cue']}."
    )


def T1(v):
    return (
        f"Physics review for plan {v['pid']}. The prescription is {v['dose']} Gy in "
        f"{v['fx']} fractions to a target sitting {v['depth']} cm deep. Beam energy on "
        f"the chart reads {v['energy']} MV. The cord dose must stay under {v['organ']} Gy. "
        f"At the isocenter the open field measures {v['w']} cm across and {v['l']} cm long. "
        f"The setup shows a surface slope of {v['slope']} degrees over that field. From the "
        f"device cabinet, the largest wedge on the shelf is {v['wedge']} degrees and the "
        f"lead shield in stores is {v['shield']} cm. The physician has asked for a {v['cue']}."
    )


def T2(v):
    return (
        f"=== TPS PLAN SUMMARY ===\n"
        f"plan_id ........ {v['pid']}\n"
        f"energy ......... {v['energy']} MV\n"
        f"Rx ............. {v['dose']} Gy / {v['fx']} fx\n"
        f"OAR limit ...... {v['organ']} Gy (parotid)\n"
        f"field W x L .... {v['w']} cm x {v['l']} cm\n"
        f"depth .......... {v['depth']} cm\n"
        f"surface tilt ... {v['slope']} degrees\n"
        f"wedge module ... {v['wedge']} deg\n"
        f"shield blocks .. {v['shield']} cm\n"
        f"modifier ....... {v['cue']}"
    )


def T3(v):
    return (
        f"BEAM-MODIFYING DEVICE REQUISITION\n"
        f"Requisition against plan {v['pid']}.\n"
        f"Treating unit: {v['energy']} MV photon beam.\n"
        f"Target prescribed {v['dose']} Gy; critical organ (lung) capped at {v['organ']} Gy.\n"
        f"Collimated aperture: {v['w']} cm wide by {v['l']} cm long.\n"
        f"Target depth {v['depth']} cm; measured skin slope {v['slope']} degrees.\n"
        f"A {v['wedge']} degree wedge is available on the tray list.\n"
        f"Shielding plate thickness in stores: {v['shield']} cm.\n"
        f"Line requested: {v['cue']}."
    )


def T4(v):
    return (
        f"Chart note \u2014 dosimetry handoff. Plan {v['pid']}. Modality is {v['energy']} MV "
        f"photons, prescribed {v['dose']} Gy over {v['fx']} fractions. The spinal cord "
        f"planning aim is {v['organ']} Gy. Field is {v['w']} cm by {v['l']} cm at isocenter, "
        f"target {v['depth']} cm below the skin. Setup photos show the surface sloping "
        f"{v['slope']} degrees across the entrance. Cabinet stock: wedges up to {v['wedge']} "
        f"degrees, lead shielding {v['shield']} cm thick. Plan of care calls for a {v['cue']}."
    )


def T5(v):
    return (
        f"BEAM MODIFIER REGISTER \u2014 linac 2, week 41\n"
        f"row / plan / E / Rx / OAR / WxL / depth / slope / wedge / shield / request\n"
        f"B-118 | {v['pid']} | {v['energy']} MV | {v['dose']} Gy | {v['organ']} Gy | "
        f"{v['w']} x {v['l']} cm | {v['depth']} cm | {v['slope']} deg | {v['wedge']} deg | "
        f"{v['shield']} cm | {v['cue']}"
    )


TEMPLATES = [T0, T1, T2, T3, T4, T5]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()

    seeddig = hashlib.sha256(a.seed.encode()).digest()
    base = 1000 + seeddig[0] % 8000

    out = []
    for n in range(a.per_task):
        b = digest(a.seed, n)

        energy = ENERGY[b[0] % len(ENERGY)]
        dose = DOSE[b[1] % len(DOSE)]
        organ = ORGAN[b[2] % len(ORGAN)]
        width = WIDTH[b[3] % len(WIDTH)]
        length = LENGTH[b[4] % len(LENGTH)]
        slope = SLOPE[b[5] % len(SLOPE)]
        depth = DEPTH[b[6] % len(DEPTH)]
        wedge = WEDGE[b[7] % len(WEDGE)]
        shield = SHIELD[b[8] % len(SHIELD)]
        fx = FX[b[12] % len(FX)]

        offset = b[11] % 3
        device = DEVICES[(n + offset) % 3]
        cue = CUES[device][b[10] % len(CUES[device])]

        pid = f"RX-{base + n}"

        v = {
            "pid": pid,
            "energy": fmt(energy),
            "dose": fmt(dose),
            "organ": fmt(organ),
            "w": fmt(width),
            "l": fmt(length),
            "slope": fmt(slope),
            "depth": fmt(depth),
            "wedge": fmt(wedge),
            "shield": fmt(shield),
            "fx": fmt(fx),
            "cue": cue,
        }

        inp = TEMPLATES[n % len(TEMPLATES)](v)

        facts = {
            "plan_id": pid,
            "beam_energy_mv": num(energy),
            "target_dose_gy": num(dose),
            "max_organ_dose_gy": num(organ),
            "field_width_cm": num(width),
            "field_length_cm": num(length),
            "surface_slope_deg": num(slope),
            "tissue_depth_cm": num(depth),
            "wedge_available_deg": num(wedge),
            "shield_thickness_cm": num(shield),
            "device_type": device,
        }

        row = {
            "id": f"v-839-{n:02d}",
            "sample_no": 839,
            "input": inp,
            "facts": facts,
        }
        out.append(json.dumps(row))

    sys.stdout.write("\n".join(out) + "\n")


main()
