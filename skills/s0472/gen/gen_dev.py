import argparse
import hashlib
import json
import sys


def get_hash_int(seed, n, salt=""):
    h = hashlib.sha256(f"{seed}-{n}-{salt}".encode("utf-8")).hexdigest()
    return int(h, 16)


def generate_case(seed, idx):
    # deterministic pseudo-random generator derived from hash
    h_val = get_hash_int(seed, idx, "main")

    # titles and series labels
    titles = [
        "Switchgear Busbar Thermal Loading Assessment",
        "Substation Battery Bank Potential Verification",
        "Auxiliary Power Supply Inrush Current Log",
        "Traction Inverter Shunt Resistance Profile",
        "Generator Exciter Field Current Audit",
        "PLC Input Module Overvoltage Test Run",
        "High-Voltage Bushing Dissipation Analysis",
        "Control Cabinet Ground Loop Impedance Record",
        "Feeder Cable Phase-A Current Survey",
        "Solar Array Combiner Box Power Yield Log",
        "HVDC Valve Hall Stray Resistance Survey",
        "Transformer Tap Changer Voltage Regulation Check"
    ]
    report_title = titles[(h_val + idx) % len(titles)]

    series_labels = [
        "Channel Alpha Bus Readings",
        "Feeder Circuit Node 4",
        "Inverter Bridge Set A",
        "Collector Terminal 102",
        "Auxiliary Line Monitor 7",
        "Test Rack Sensor Bank 3",
        "Primary Winding Probe B",
        "DC Link Voltage Tap 1"
    ]
    series_label = series_labels[(h_val // 7 + idx) % len(series_labels)]

    # units and cues
    unit_choices = [
        ("V", ["volt", "V"]),
        ("A", ["amp", "A"]),
        ("ohm", ["ohm", "ohms"]),
        ("W", ["watt", "W"])
    ]
    unit_tup = unit_choices[(h_val // 13 + idx) % len(unit_choices)]
    unit = unit_tup[0]
    unit_cue = unit_tup[1][(h_val // 17) % len(unit_tup[1])]

    # chart types and cues
    chart_choices = [
        ("bar", ["bar chart", "bar"]),
        ("line", ["line chart", "trend"]),
        ("pie", ["pie chart", "share"])
    ]
    chart_tup = chart_choices[(h_val // 23 + idx) % len(chart_choices)]
    chart_type = chart_tup[0]
    chart_cue = chart_tup[1][(h_val // 29) % len(chart_tup[1])]

    # generate readings
    # vary number of readings between 4 and 8
    num_readings = 4 + (h_val % 5)
    readings = []
    base_val = 10 + (h_val % 40)
    if unit == "V":
        base_val = 110 + (h_val % 130)
    elif unit == "W":
        base_val = 250 + (h_val % 500)
    elif unit == "ohm":
        base_val = 5 + (h_val % 30)
    elif unit == "A":
        base_val = 12 + (h_val % 45)

    for r_i in range(num_readings):
        sub_h = get_hash_int(seed, idx, f"read-{r_i}")
        offset = (sub_h % 31) - 15
        dec_part = (sub_h % 10) / 10.0
        val = round(float(base_val + offset + dec_part), 1)
        # avoid negative or zero for electrical measurements here
        if val <= 0.1:
            val = 1.0
        readings.append(val)

    # Lay out the input in 3 distinct formats across tasks:
    # 0: Structured engineering inspection log / register table
    # 1: Narrative test summary / prose memo
    # 2: Multi-section drafting packet / engineering order
    layout_mode = idx % 3

    thousands_fmt = (idx % 2 == 1)
    def fmt_num(n):
        if n >= 1000 and thousands_fmt:
            return f"{n:,.1f}"
        return str(n)

    formatted_readings = [fmt_num(x) for x in readings]

    # Name positions: title at start in some, mid in others
    if layout_mode == 0:
        # Register / tabular layout
        input_text = f"DOCUMENT: {report_title}\n"
        input_text += f"ELECTRICAL DRAFTING & MEASUREMENT REGISTER\n"
        input_text += f"Target Parameter: {series_label} | Rated Unit: {unit_cue}\n"
        input_text += f"Visual Deliverable Required: {chart_cue}\n"
        input_text += "-" * 45 + "\n"
        input_text += "Seq # | Channel Description | Recorded Value\n"
        input_text += "-" * 45 + "\n"
        for i, val_str in enumerate(formatted_readings, start=1):
            input_text += f"{i:02d}    | Channel Probe #{i:<2}   | {val_str}\n"
        input_text += "-" * 45 + "\n"
        input_text += f"Notes: Log verified by Lead Drafter. Compile technical summary with chart display."

    elif layout_mode == 1:
        # Prose memo layout, title mid-text
        readings_str = ", ".join(formatted_readings)
        input_text = (f"MEMORANDUM\n\n"
                      f"To: Chief Electrical Systems Engineer\n"
                      f"From: CAD Drafting & Documentation Group\n\n"
                      f"In accordance with compliance specifications, the drafting department finalized the packet "
                      f"titled \"{report_title}\". During the monitoring cycle, field instruments captured the series "
                      f"{series_label} across sequential evaluation intervals.\n\n"
                      f"Each measurement was recorded in {unit_cue}, yielding the following sequential data points: "
                      f"{readings_str}. "
                      f"Drafting guidelines mandate that the data distribution be illustrated via a {chart_cue} "
                      f"in the accompanying technical datasheet.")

    else:
        # Multi-section engineering packet layout
        input_text = f"=== ENGINEERING PACKET & DRAFTING SPECIFICATION ===\n"
        input_text += f"SECTION 1 - HEADER\n"
        input_text += f"Project Title: {report_title}\n"
        input_text += f"Series: {series_label}\n\n"
        input_text += f"SECTION 2 - FIELD TELEMETRY DATA\n"
        input_text += f"Nominal Engineering Unit: {unit_cue}\n"
        input_text += "Data points logged:\n"
        for i, val_str in enumerate(formatted_readings, start=1):
            input_text += f"  * Sample point {i}: {val_str}\n"
        input_text += f"\nSECTION 3 - DRAFTING INSTRUCTIONS\n"
        input_text += f"Generate technical draft including a {chart_cue} rendering of the data series."

    facts = {
        "report_title": report_title,
        "series_label": series_label,
        "unit": unit,
        "readings": readings,
        "chart_type": chart_type
    }

    case_id = f"d-s{seed}-t472-{idx:02d}"
    return {
        "id": case_id,
        "sample_no": 472,
        "input": input_text,
        "facts": facts
    }


def main():
    parser = argparse.ArgumentParser(description="Generate dev cases for s0472")
    parser.add_argument("--seed", type=int, required=True, help="Seed (0, 1, 2)")
    parser.add_argument("--per-task", type=int, required=True, help="Cases per task")
    args = parser.parse_args()

    for i in range(args.per_task):
        case = generate_case(args.seed, i)
        print(json.dumps(case, ensure_ascii=False))


if __name__ == "__main__":
    main()
