import argparse
import hashlib
import json
import sys

METALS = {
    "mild_steel": ["mild steel", "carbon steel", "A36"],
    "stainless_304": ["304 stainless", "stainless 304", "SS304"],
    "aluminum_6061": ["6061 aluminum", "aluminium 6061", "6061"],
    "copper": ["copper", "Cu"],
}
METAL_ORDER = ["mild_steel", "stainless_304", "aluminum_6061", "copper"]

PROCESSES = {"mig": ["MIG", "GMAW"], "tig": ["TIG", "GTAW"], "stick": ["stick", "SMAW"]}
PROC_ORDER = ["mig", "tig", "stick"]

JOINTS = {"butt": ["butt joint", "butt"], "fillet": ["fillet", "fillet weld"], "lap": ["lap joint", "lap"]}
JOINT_ORDER = ["butt", "fillet", "lap"]

GASES = ["Argon 75/CO2 25", "Helium/Argon 50/50", "CO2", "Argon",
         "Helium 25/Argon 75", "Argon 50/CO2 50"]

PARTS = ["Bracket Assembly", "Hopper Panel", "Frame Rail", "Duct Elbow",
         "Tank Section", "Guard Bracket", "Chute Liner", "Manifold Block",
         "Support Strut", "Flange Ring", "Bumper Beam", "Skid Plate"]

JOB_PREFIX = ["JB", "WO", "JN", "FAB", "WRK", "TW"]


def digest(seed, n, i):
    return hashlib.sha256(("%s-%d-%d" % (seed, n, i)).encode()).digest()


def pick(d, idx, lst):
    return lst[d[idx] % len(lst)]


def num(d, idx, lo, hi, dec):
    x = int.from_bytes(d[idx:idx + 4], "big")
    v = lo + (x / 4294967295.0) * (hi - lo)
    return round(v, dec)


def fmt(v, dec):
    return ("%.*f" % (dec, v))


def t0(s):
    return (
        "WORK ORDER %s\n"
        "Part name: %s\n\n"
        "Material: %s, plate thickness %s mm.\n\n"
        "Welding set-up\n"
        "  Process ........ %s\n"
        "  Joint .......... %s\n"
        "  Wire dia ....... %s mm\n"
        "  Shielding gas .. %s\n\n"
        "Procedure targets\n"
        "  Heat input target ... %s kJ/mm\n"
        "  Travel speed target . %s mm/min\n"
        "  Gas flow ............ %s L/min\n\n"
        "Released to floor. - supervisor"
    ) % (s["jn"], s["pn"], s["metal"], s["thk"], s["proc"],
         s["joint"], s["wire"], s["gas"], s["hi"], s["ts"], s["gf"])


def t1(s):
    return (
        "JOB TRAVELER  %s\n"
        "Route step 40 - Fit and weld\n"
        "Part: %s\n\n"
        "Base metal ....... %s\n"
        "Thickness ........ %s mm\n"
        "Shielding gas .... %s\n"
        "Electrode/wire ... %s mm\n"
        "Process .......... %s\n"
        "Joint design ..... %s\n\n"
        "Targets from engineering:\n"
        "heat input %s kJ/mm | travel %s mm/min | gas %s L/min\n"
        "Operator initials ____  Date ____"
    ) % (s["jn"], s["pn"], s["metal"], s["thk"], s["gas"],
         s["wire"], s["proc"], s["joint"], s["hi"], s["ts"], s["gf"])


def t2(s):
    return (
        "WELDING PROCEDURE (shop copy) for %s\n"
        "We are running %s in %s at %s mm plate.\n"
        "Use the %s process on a %s with %s mm wire under %s.\n"
        "Hold heat input to %s kJ/mm, keep travel near %s mm/min, and set gas to %s L/min.\n"
        "Approved by welding engineer."
    ) % (s["jn"], s["pn"], s["metal"], s["thk"], s["proc"],
         s["joint"], s["wire"], s["gas"], s["hi"], s["ts"], s["gf"])


def t3(s):
    return (
        "FABRICATION PACKET\n"
        "Job %s - %s\n\n"
        "[Material cert summary]\n"
        "  alloy: %s\n"
        "  gauge: %s mm\n\n"
        "[Weld schedule]\n"
        "  %s / %s / wire %s mm / gas %s\n\n"
        "[Set points]\n"
        "  Q = %s kJ/mm\n"
        "  v = %s mm/min\n"
        "  flow = %s L/min\n\n"
        "Note: verify settings against first-article before the production run."
    ) % (s["jn"], s["pn"], s["metal"], s["thk"], s["proc"],
         s["joint"], s["wire"], s["gas"], s["hi"], s["ts"], s["gf"])


def t4(s):
    return (
        "ROUTE CARD %s\n"
        "Item: %s\n"
        "Material block: %s | thickness %s mm\n"
        "Weld data: process %s; joint %s; wire %s mm; gas %s\n"
        "Engineering targets -> heat %s kJ/mm, travel %s mm/min, gas %s L/min\n"
        "Checked: ______"
    ) % (s["jn"], s["pn"], s["metal"], s["thk"], s["proc"],
         s["joint"], s["wire"], s["gas"], s["hi"], s["ts"], s["gf"])


def t5(s):
    return (
        "FABRICATION TICKET #%s\n"
        "Customer part: %s\n"
        "Stock: %s plate, %s mm.\n"
        "Welding: %s, %s, %s mm electrode, %s shielding.\n"
        "Target heat input %s kJ/mm; target travel speed %s mm/min; gas flow %s L/min.\n"
        "Queue behind current lot."
    ) % (s["jn"], s["pn"], s["metal"], s["thk"], s["proc"],
         s["joint"], s["wire"], s["gas"], s["hi"], s["ts"], s["gf"])


def t6(s):
    return (
        "WELD SET-UP SHEET\n"
        "Job no. %s   Part %s\n"
        "Base: %s  Thick: %s mm\n"
        "Mode: %s   Joint: %s\n"
        "Wire: %s mm   Gas: %s\n"
        "Targets: HI %s kJ/mm | TS %s mm/min | GF %s L/min\n"
        "Set machine, then tack and inspect."
    ) % (s["jn"], s["pn"], s["metal"], s["thk"], s["proc"],
         s["joint"], s["wire"], s["gas"], s["hi"], s["ts"], s["gf"])


def t7(s):
    return (
        "PRODUCTION ORDER %s\n"
        "Description: %s\n"
        "Consumable spec: %s, %s mm section.\n"
        "Operation 20 weld: %s on %s; filler %s mm; shield %s.\n"
        "Record settings: heat input %s kJ/mm, travel %s mm/min, flow %s L/min.\n"
        "Foreman sign-off required."
    ) % (s["jn"], s["pn"], s["metal"], s["thk"], s["proc"],
         s["joint"], s["wire"], s["gas"], s["hi"], s["ts"], s["gf"])


TEMPLATES = [t0, t1, t2, t3, t4, t5, t6, t7]


def build_row(seed, n, i):
    d = digest(seed, n, i)
    moff = int.from_bytes(digest(seed, n, 101)[:2], "big")
    poff = int.from_bytes(digest(seed, n, 102)[:2], "big")
    joff = int.from_bytes(digest(seed, n, 103)[:2], "big")
    toff = int.from_bytes(digest(seed, n, 104)[:2], "big")
    bnum = int.from_bytes(digest(seed, n, 105)[:4], "big")

    jnum = (bnum + i * 7919) % 10000
    jn = "%s-%04d" % (pick(d, 0, JOB_PREFIX), jnum)
    pn = pick(d, 1, PARTS)

    mval = METAL_ORDER[(moff + i) % 4]
    pval = PROC_ORDER[(poff + i) % 3]
    jval = JOINT_ORDER[(joff + i) % 3]

    metal_cue = pick(d, 2, METALS[mval])
    proc_cue = pick(d, 3, PROCESSES[pval])
    joint_cue = pick(d, 5, JOINTS[jval])
    gas = pick(d, 6, GASES)

    thk = num(d, 7, 3.0, 25.0, 1)
    wire = num(d, 11, 0.8, 2.4, 1)
    hi = num(d, 15, 0.3, 2.5, 1)
    ts = num(d, 19, 150, 600, 0)
    gf = num(d, 23, 8, 25, 0)

    s = {
        "jn": jn, "pn": pn,
        "metal": metal_cue, "thk": fmt(thk, 1),
        "proc": proc_cue, "joint": joint_cue,
        "wire": fmt(wire, 1), "gas": gas,
        "hi": fmt(hi, 1), "ts": fmt(ts, 0), "gf": fmt(gf, 0),
    }

    tmpl = TEMPLATES[(toff + i) % len(TEMPLATES)]
    text = tmpl(s)

    facts = {
        "job": {"job_number": jn, "part_name": pn},
        "material": {"base_metal": mval, "thickness_mm": thk},
        "process": {"welding_process": pval, "joint_type": jval,
                    "wire_diameter_mm": wire, "shielding_gas": gas},
        "targets": {"heat_input_kj_per_mm": hi,
                    "travel_speed_mm_per_min_target": ts,
                    "gas_flow_l_per_min": gf},
    }
    return {"id": "v-%d-%02d" % (n, i), "sample_no": n,
            "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()

    sample_nos = [1370]
    out = sys.stdout
    for sn in sample_nos:
        for i in range(args.per_task):
            row = build_row(args.seed, sn, i)
            out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
