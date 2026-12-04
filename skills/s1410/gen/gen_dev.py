import argparse
import hashlib
import json
import sys

FAMILY = "s1410"
TASK_SN = 1410

PRODUCTS = [
    "Harbor Supply Co wafer run A",
    "Northgate Analog lot B",
    "Summit Power die set C",
    "Cedar Logic rev D",
    "Ridgeway Sensor batch E",
    "Bluewater Memory run F",
]

OPS = [
    ("Oxide growth", "Furnace F3", "C"),
    ("Resist coat", "Track T2", "rpm"),
    ("Etch", "Etcher E1", "mTorr"),
    ("Implant", "Implanter I2", "keV"),
    ("Anneal", "Furnace F5", "C"),
    ("Strip", "Asher A1", "W"),
    ("Deposition", "Chamber C4", "C"),
    ("Polish", "CMP P1", "rpm"),
]

YES_CUES = ["before metrology", "followed by inspection", "precedes check"]
NO_CUES = ["no inspection", "no check follows"]

TEMPLATES = [
    "WORK ORDER {wo} | Lot {lot} | Product {prod}\nTarget film thickness {th} nm; target resistivity {rs} ohm-cm.\nProcessing chart:\n{steps}",
    "Packet contents follow. Header: {wo} for lot {lot}, product {prod}. Spec: thickness {th} nm, resistivity {rs} ohm-cm.\n{steps}",
    "{steps}\n(Chart for {prod}, lot {lot}, order {wo}; film {th} nm, {rs} ohm-cm target.)",
]


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def build(seed, n):
    k = h(f"{seed}-{n}")
    wo = f"WO-{4000 + k % 900}"
    lot = f"LT-{10000 + (k >> 8) % 89999}"
    prod = PRODUCTS[(k >> 16) % len(PRODUCTS)]
    th = 50 + (k >> 24) % 300
    rs = round(0.005 + ((k >> 32) % 90) / 1000.0, 3)
    nops = 2 + (k >> 40) % 4
    ops = []
    for i in range(nops):
        name, tool, unit = OPS[((k >> (44 + i * 3)) + i) % len(OPS)]
        sp = 10 + ((k >> (50 + i)) % 2000)
        dur = 1 + ((k >> (56 + i)) % 60)
        chk = "yes" if ((k >> (i + 3)) & 1) else "no"
        ops.append({"step_no": i + 1, "operation": name, "tool": tool,
                    "setpoint": sp, "unit": unit, "duration_min": dur,
                    "precedes_check": chk})
    lines = []
    for o in ops:
        cue = (YES_CUES if o["precedes_check"] == "yes" else NO_CUES)[(o["step_no"] + k) % 2]
        lines.append(f"Step {o['step_no']}: {o['operation']} on {o['tool']} at {o['setpoint']} {o['unit']} for {o['duration_min']} min ({cue})")
    steps = "\n".join(lines)
    tpl = TEMPLATES[k % len(TEMPLATES)]
    text = tpl.format(wo=wo, lot=lot, prod=prod, th=th, rs=rs, steps=steps)
    facts = {"work_order": {"wo_number": wo, "lot_id": lot, "product": prod,
                             "target_thickness_nm": th, "target_resistivity_ohm_cm": rs},
             "operations": ops}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t{TASK_SN}-{n:02d}", "sample_no": TASK_SN,
               "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
