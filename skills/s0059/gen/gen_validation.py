import argparse
import hashlib
import json
import sys
from itertools import cycle

def deterministic_choice(options, key):
    """Return a deterministic choice from *options* based on *key*.
    *key* is any string; the choice is the SHA256 hash of the key interpreted
    as an integer modulo the length of *options*.
    """
    h = hashlib.sha256(key.encode()).hexdigest()
    idx = int(h, 16) % len(options)
    return options[idx]

def format_number(num):
    """Format *num* as a string suitable for the input text.
    Thousands are separated by commas, a negative sign is placed directly
    before the digits, and a trailing decimal part (if any) is kept.
    """
    # Keep one decimal place if the number is not an integer
    if isinstance(num, float) and not num.is_integer():
        s = f"{abs(num):,.1f}"  # use comma as thousands separator
    else:
        s = f"{abs(int(num)):,}"   # integer with commas
    if num < 0:
        return f"-{s}"
    return s

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True, help='Random seed (string)')
    parser.add_argument('--per-task', type=int, default=10, help='Rows per task')
    args = parser.parse_args()

    # Family data (hard‑coded as the specification provides only one task)
    tasks = [
        {
            "sample_no": 59,
            "onet_soc": "11-9121.02",
            "task_id": "15626",
            "statement": "Monitor water use, demand, or quality in a particular geographic area."
        }
    ]

    # Pools of neutral values
    area_names = [
        "Lakeview", "Greenfield", "North Basin", "Sector 7", "Zone A",
        "Riverdale", "Clearwater", "Hillside", "East Port", "Silver Creek"
    ]
    metric_values = ["use", "demand", "quality"]
    metric_cues = {
        "use": ["water use", "usage"],
        "demand": ["demand"],
        "quality": ["quality", "turbidity", "contaminant"]
    }
    unit_values = ["mgd", "mg/L", "NTU"]
    unit_cues = {
        "mgd": ["mgd", "million gallons"],
        "mg/L": ["mg/L"],
        "NTU": ["NTU"]
    }

    # Produce rows
    for task in tasks:
        sample_no = task["sample_no"]
        for i in range(args.per_task):
            # Deterministic keys for this row
            base_key = f"{args.seed}-{sample_no}-{i}"

            # Choose values
            area = deterministic_choice(area_names, base_key + "-area")
            metric = metric_values[i % len(metric_values)]  # ensure at least 2 values appear
            metric_phrase = deterministic_choice(metric_cues[metric], base_key + "-metric")
            unit = unit_values[(i + 1) % len(unit_values)]   # rotate units
            unit_phrase = deterministic_choice(unit_cues[unit], base_key + "-unit")

            # Generate numbers (reading and limit). Use hash to obtain a pseudo‑random int.
            h_num = int(hashlib.sha256((base_key + "-num").encode()).hexdigest(), 16)
            reading_raw = (h_num % 2000) - 1000  # range -1000 .. 999
            # Force a negative reading for the first row
            if i == 0:
                reading_raw = -abs(reading_raw)
            # Possibly make it a float for some rows
            if i % 3 == 0:
                reading = float(f"{reading_raw / 10:.1f}")
            else:
                reading = int(reading_raw)

            # Limit should differ from reading; generate another number
            h_lim = int(hashlib.sha256((base_key + "-lim").encode()).hexdigest(), 16)
            limit_raw = ((h_lim // 3) % 2000) - 1000
            # Ensure different from reading
            if limit_raw == reading_raw:
                limit_raw += 7
            if i % 4 == 0:
                limit = float(f"{limit_raw / 10:.1f}")
            else:
                limit = int(limit_raw)

            # Build input text – two alternate templates for variety
            if i % 2 == 0:
                # Template A
                input_text = (
                    f"In {area}, the {metric_phrase} measured {format_number(reading)} {unit_phrase}, "
                    f"and the limit is {format_number(limit)} {unit_phrase}."
                )
            else:
                # Template B – different order and punctuation
                input_text = (
                    f"The limit for {metric_phrase} in {area} is {format_number(limit)} {unit_phrase}; "
                    f"observed reading: {format_number(reading)} {unit_phrase}."
                )

            # Assemble facts object – numbers stay as numbers (int or float)
            facts = {
                "area": area,
                "metric": metric,
                "reading": reading,
                "unit": unit,
                "limit": limit
            }

            # Create a unique id – start with 'v-' followed by up to 20 hex chars
            id_hash = hashlib.sha256(base_key.encode()).hexdigest()[:20]
            row_id = f"v-{id_hash}"

            # Output JSON line
            row = {
                "id": row_id,
                "sample_no": sample_no,
                "input": input_text,
                "facts": facts
            }
            json.dump(row, sys.stdout)
            sys.stdout.write('\n')

if __name__ == "__main__":
    main()
