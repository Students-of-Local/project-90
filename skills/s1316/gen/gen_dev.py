import argparse, hashlib, json

JOBS = [
 ("Coolant leak at the engine, temperature rising on grades", [
  ("Water pump assembly", "WP", 60, 140), ("Gasket kit", "GK", 9, 30), ("Upper radiator hose", "RH", 18, 55),
  ("Thermostat housing", "TH", 22, 70), ("Hose clamp set", "HC", 6, 20), ("Coolant concentrate", "CC", 14, 40)],
  ["Drain coolant", "Remove drive belt", "Replace water pump", "Install new gasket and hoses", "Refill and bleed system", "Pressure test for leaks"]),
 ("Furnace will not ignite on cold mornings", [
  ("Igniter electrode", "IE", 28, 75), ("Control board", "CB", 95, 240), ("Gas valve solenoid", "GV", 70, 190),
  ("Blower motor", "BM", 80, 210), ("Thermostat wire harness", "TW", 12, 38), ("Flue cap", "FC", 10, 33)],
  ["Shut off propane at the tank", "Remove furnace access panel", "Swap igniter and control board", "Reconnect wiring harness", "Restore propane and test ignition cycle"]),
 ("Slide-out room binds and stops halfway", [
  ("Slide-out motor", "SM", 780, 1450), ("Gear rack rail", "GR", 120, 380), ("Seal wiper strip", "SW", 25, 90),
  ("Limit switch", "LS", 15, 52), ("Relay module", "RM", 30, 85), ("Lubricant cartridge", "LC", 7, 21)],
  ["Disconnect the house battery", "Retract room with manual override", "Remove old motor and rail", "Install new motor and limit switch", "Lubricate rails and cycle room three times", "Adjust seal and check for leaks"]),
 ("Rooftop air conditioner blows warm air", [
  ("Run capacitor", "RC", 16, 48), ("Fan motor", "FM", 85, 230), ("Compressor unit", "CU", 600, 1250),
  ("Roof gasket", "RG", 20, 65), ("Shroud cover", "SC", 35, 110), ("Thermistor sensor", "TS", 9, 34)],
  ["Disconnect shore power", "Remove shroud and check capacitor", "Replace failed capacitor and fan motor", "Reseal roof gasket", "Reconnect power and measure vent temperature"]),
 ("Awning arm will not retract and fabric is torn", [
  ("Awning fabric roll", "AF", 210, 520), ("Arm spring assembly", "AS", 45, 130), ("End cap pair", "EC", 14, 44),
  ("Roller tube pin", "RP", 5, 19), ("Mounting bracket", "MB", 22, 72), ("Stainless screw pack", "SP", 6, 18)],
  ["Support the awning arms with stands", "Unroll and remove torn fabric", "Replace spring assembly and end caps", "Install new fabric", "Tension and test retraction"]),
 ("Trailer brakes pulling to one side", [
  ("Brake shoe set", "BS", 38, 96), ("Brake drum", "BD", 55, 150), ("Wheel bearing kit", "WB", 24, 68),
  ("Grease seal", "GS", 8, 26), ("Magnet assembly", "MA", 32, 90), ("Adjuster spring", "AJ", 6, 20)],
  ["Jack and support the axle", "Remove wheel and drum", "Replace shoes, magnet and springs", "Repack bearings and fit new seal", "Adjust brakes and road test"]),
 ("Water heater leaks from the pressure relief valve", [
  ("Relief valve", "RV", 12, 40), ("Anode rod", "AR", 11, 33), ("Heating element", "HE", 30, 88),
  ("Tank drain plug", "DP", 4, 14), ("Bypass kit", "BK", 25, 78), ("Thread seal tape", "TT", 3, 9)],
  ["Turn off water heater and let tank cool", "Drain the tank", "Replace relief valve and anode rod", "Refill tank and purge air", "Check for leaks under pressure"]),
 ("Rear leveling jack drifts down overnight", [
  ("Hydraulic jack cylinder", "HJ", 140, 360), ("Pump motor", "PM", 150, 420), ("Fluid reservoir cap", "FR", 8, 25),
  ("Jack foot pad", "JP", 15, 49), ("Solenoid valve", "SV", 40, 115), ("Hydraulic fluid quart", "HF", 9, 27)],
  ["Raise unit onto blocking", "Relieve hydraulic pressure", "Replace cylinder and solenoid valve", "Top off hydraulic fluid", "Cycle jacks and confirm they hold"]),
]
BR = ["Harbor", "Timber", "Prairie", "Summit", "Cedar", "Lakeside", "Mesa", "Coastal", "Juniper", "Granite"]
MD = ["Vista", "Ridge", "Trail", "Cruiser", "Voyager", "Lodge", "Drifter", "Meadow"]
TAX = [5, 5.5, 6, 6.25, 7, 7.5, 8, 8.25, 6.5, 4.75, 9]
CUES = {"in_stock": ["in stock", "on hand"], "order_required": ["special order", "backordered", "not stocked"]}
CENTS = [0, 25, 75, 95, 49, 99, 15, 35]


def gen(seed, n):
    def r(k, m):
        return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16) % m
    complaint, pool, steps = JOBS[r("job", len(JOBS))]
    order = sorted(range(len(pool)), key=lambda i: r(f"o{i}", 1000))
    k = 2 + r("k", 4)
    idx = order[:k]
    veh = f"{BR[r('b', len(BR))]} {MD[r('m', len(MD))]} {20 + r('l', 17)}{'FBKRQ'[r('s', 5)]}"
    unit = f"U-{1000 + r('u', 9000)}"
    wo = 20000 + r("wo", 79999)
    tax = TAX[r("tax", len(TAX))]
    taxs = f"{tax}%" if r("tf", 2) else f"{tax} percent"
    comma = r("cm", 2) == 0
    dollar = r("dl", 2) == 0
    abbr = r("ab", 2) == 0
    parts, rows = [], []
    for j, i in enumerate(idx):
        nm, pre, lo, hi = pool[i]
        d = lo + r(f"p{i}", hi - lo + 1)
        c = CENTS[r(f"c{i}", len(CENTS))]
        val = d if c == 0 else round(d + c / 100, 2)
        ds = f"{d:,}" if comma else str(d)
        ps = ("$" if dollar else "") + (ds if c == 0 else f"{ds}.{c:02d}")
        pn = f"{pre}-{10 + r(f'n{i}', 9000)}" + (f"-{'ABCDEF'[r(f'x{i}', 6)]}" if r(f"y{i}", 2) else "")
        q = 1 + r(f"q{i}", 2 if d > 300 else 4)
        st = "in_stock" if r(f"s{i}", 5) < 2 else "order_required"
        if j == 0 and n % 3 == 0:
            st = "in_stock"
        if j == 1 and n % 3 == 1:
            st = "order_required"
        cue = CUES[st][r(f"cu{i}", len(CUES[st]))]
        parts.append({"part_name": nm, "part_number": pn, "unit_price": val, "quantity": q, "status": st})
        rows.append((nm, pn, ps, q, cue, f"B{1 + r(f'bin{i}', 40)}"))
    sts = steps[:3 + r("sk", len(steps) - 2)]
    lay = (n + r("lay", 1)) % 3
    first = r("first", 2) == 0
    if lay == 0:
        intro = (f"{veh} service work order #{wo}, unit {unit}. Complaint: {complaint}." if first
                 else f"Work order #{wo} - complaint: {complaint}. Unit {unit} is a {veh}.")
        lab = [("Part No.", "P/N"), ("Description", "Part"), ("Qty", "Quantity"), ("Unit price", "Each"), ("Availability", "Stock status")]
        lab = [x[r(f"lb{t}", 2)] if t != 2 or not abbr else "Qty" for t, x in enumerate(lab)]
        if r("ord", 2):
            cols = [1, 0, 3, 2, 4]
            hdr = [lab[0], lab[1], lab[3], lab[2], lab[4]]
        else:
            cols = [0, 1, 2, 3, 4]
            hdr = lab
        # row tuple: name, pn, price, qty, cue ; lab order: pn,name,qty,price,status
        cell = lambda row, t: [row[1], row[0], row[3], row[2], row[4]][t]
        h = " | ".join(hdr + ["Bin"])
        body = "\n".join(" | ".join([str(cell(x, t)) for t in cols] + [x[5]]) for x in rows)
        proc = "Procedure notes:\n" + "\n".join(f"{i + 1}. {s}" for i, s in enumerate(sts))
        return intro + f"\nSales tax on parts: {taxs}\n{h}\n{body}\n{proc}", veh, parts, tax, sts
    if lay == 1:
        head = (f"{veh} came in on work order #{wo} (unit {unit}) with this problem: {complaint}." if first
                else f"The customer's rig, unit {unit}, a {veh}, came in on work order #{wo} with this problem: {complaint}.")
        sent = []
        for nm, pn, ps, q, cue, b in rows:
            qw = "qty" if abbr else "quantity"
            sent.append(f"We need {nm}, part number {pn}, {qw} {q} at {ps} each; the counter shows it as {cue}.")
        proc = "Tech notes, in the order the work should go:\n" + "\n".join(f"- {s}" for s in sts)
        return head + " " + " ".join(sent) + f" Parts are taxed at {taxs}.\n" + proc, veh, parts, tax, sts
    ttl = f"=== WORK ORDER #{wo} ===\n" + (f"Model: {veh}\nUnit: {unit}\n" if first else f"Unit: {unit}\nModel: {veh}\n") + f"Concern: {complaint}\n"
    po = "PO" if abbr else "purchase order"
    q1 = f"=== PARTS COUNTER QUOTE ({po} pending) ===\n" + "\n".join(
        f"{pn} / {nm} / {'qty' if abbr else 'count'} {q} / {ps} ea / {cue}" for nm, pn, ps, q, cue, b in rows) + f"\nTax rate: {taxs}\n"
    pr = "=== TECH NOTES ===\n" + "\n".join(f"{i + 1}) {s}" for i, s in enumerate(sts))
    return ttl + q1 + pr, veh, parts, tax, sts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        t = 0
        while True:
            text, veh, parts, tax, sts = gen(a.seed * 1000 + t, n)
            key = " ".join(text.lower().split())
            if key not in seen:
                seen.add(key)
                break
            t += 1
        facts = {"vehicle": veh, "parts": parts, "tax_rate_percent": tax, "steps": sts}
        print(json.dumps({"id": f"d-s{a.seed}-t1316-{n:02d}", "sample_no": 1316, "input": text, "facts": facts}))


main()
