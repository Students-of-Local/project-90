import argparse
import hashlib
import json
import sys

class ByteStream:
    """Deterministic byte stream from a seed."""
    def __init__(self, seed: str):
        self.seed = seed
        self.counter = 0
        self.buffer = b''
        self.pos = 0
    def _refill(self):
        self.counter += 1
        self.buffer = hashlib.sha256(f"{self.seed}-{self.counter}".encode()).digest()
        self.pos = 0
    def next_byte(self) -> int:
        if self.pos >= len(self.buffer):
            self._refill()
        b = self.buffer[self.pos]
        self.pos += 1
        return b
    def next_int(self, max_val: int) -> int:
        return self.next_byte() % max_val
    def next_float(self) -> float:
        return self.next_byte() / 255.0

def choose(stream: ByteStream, options):
    return options[stream.next_int(len(options))]

def generate_facts(stream: ByteStream):
    """Generate a facts dict matching the schema."""
    # Station
    prefixes = ["BM", "STN", "PT", "CP", "TP", "RP", "MP", "VP"]
    station = choose(stream, prefixes) + str(1 + stream.next_int(999))
    
    # Sight distance: 100 to 5000 m, one decimal
    sight_distance_m = round(100 + stream.next_float() * 4900, 1)
    
    # Temperature: -10 to 40 C, one decimal
    temperature_c = round(-10 + stream.next_float() * 50, 1)
    
    # Pressure: 950 to 1050 hPa, one decimal
    pressure_hpa = round(950 + stream.next_float() * 100, 1)
    
    # Humidity: 0 to 100 percent, integer
    humidity_pct = stream.next_int(101)
    
    # Traverse legs: 2 to 5 legs
    n_legs = 2 + stream.next_int(4)
    traverse_legs = []
    for _ in range(n_legs):
        length_m = round(10 + stream.next_float() * 290, 1)
        bearing_deg = round(stream.next_float() * 360, 1)
        traverse_legs.append({"length_m": length_m, "bearing_deg": bearing_deg})
    
    # Closing bearing: 0 to 360, one decimal
    closing_bearing_deg = round(stream.next_float() * 360, 1)
    
    # Start elevation: 0 to 2000 m, one decimal
    start_elevation_m = round(stream.next_float() * 2000, 1)
    
    # Backsight: 0.5 to 3.0 m, two decimals
    backsight_m = round(0.5 + stream.next_float() * 2.5, 2)
    
    # Foresight: 0.5 to 3.0 m, two decimals
    foresight_m = round(0.5 + stream.next_float() * 2.5, 2)
    
    return {
        "station": station,
        "sight_distance_m": sight_distance_m,
        "temperature_c": temperature_c,
        "pressure_hpa": pressure_hpa,
        "traverse_legs": traverse_legs,
        "closing_bearing_deg": closing_bearing_deg,
        "start_elevation_m": start_elevation_m,
        "backsight_m": backsight_m,
        "foresight_m": foresight_m,
        "humidity_pct": humidity_pct
    }

def format_facts(facts, stream: ByteStream) -> str:
    """Produce a realistic document text from facts."""
    # Choose overall style
    style = stream.next_int(4)
    
    # Build blocks as (label, value_string) where value_string may be multi-line
    blocks = []
    
    # Station
    label = choose(stream, ["Station", "Stn", "Point", "Occupied Station", "Station ID"])
    blocks.append((label, facts["station"]))
    
    # Sight distance
    label = choose(stream, ["Sight Distance", "Distance", "Horizontal Distance", "Sight Dist"])
    units = choose(stream, ["m", "meters", "metres"])
    val = facts["sight_distance_m"]
    val_str = f"{val:,.1f}" if val >= 1000 else f"{val:.1f}"
    blocks.append((label, f"{val_str} {units}"))
    
    # Temperature
    label = choose(stream, ["Temperature", "Temp", "Air Temperature", "Dry Bulb"])
    units = choose(stream, ["°C", "deg C", "degrees C", "Celsius"])
    val = facts["temperature_c"]
    val_str = f"{val:.1f}"
    blocks.append((label, f"{val_str}{units}"))
    
    # Pressure
    label = choose(stream, ["Pressure", "Station Pressure", "Barometric Pressure", "Atm Pressure"])
    units = choose(stream, ["hPa", "millibars", "mb"])
    val = facts["pressure_hpa"]
    val_str = f"{val:.1f}"
    blocks.append((label, f"{val_str} {units}"))
    
    # Humidity
    label = choose(stream, ["Humidity", "Relative Humidity", "RH"])
    val = facts["humidity_pct"]
    fmt = choose(stream, ["percent", "%"])
    val_str = f"{val}%" if fmt == "%" else f"{val} percent"
    blocks.append((label, val_str))
    
    # Traverse legs
    label = choose(stream, ["Traverse Legs", "Legs", "Traverse Details", "Course Legs"])
    legs = facts["traverse_legs"]
    leg_lines = []
    for i, leg in enumerate(legs):
        leg_label = choose(stream, [f"Leg {i+1}", f"Course {i+1}", f"Segment {i+1}"])
        length = leg["length_m"]
        bearing = leg["bearing_deg"]
        length_str = f"{length:.1f}"
        bearing_str = f"{bearing:.1f}"
        len_units = choose(stream, ["m", "meters", "metres"])
        brg_units = choose(stream, ["°", "deg", "degrees"])
        leg_line = f"{leg_label}: Length {length_str} {len_units}, Bearing {bearing_str}{brg_units}"
        leg_lines.append(leg_line)
    block_str = label + "\n" + "\n".join(leg_lines)
    blocks.append((label, block_str))
    
    # Closing bearing
    label = choose(stream, ["Closing Bearing", "Closing Course", "Closure Bearing"])
    val = facts["closing_bearing_deg"]
    val_str = f"{val:.1f}"
    units = choose(stream, ["°", "deg", "degrees"])
    blocks.append((label, f"{val_str}{units}"))
    
    # Start elevation
    label = choose(stream, ["Start Elevation", "Initial Elevation", "Benchmark Elevation", "Starting Elev"])
    val = facts["start_elevation_m"]
    val_str = f"{val:.1f}"
    units = choose(stream, ["m", "meters", "metres"])
    blocks.append((label, f"{val_str} {units}"))
    
    # Backsight
    label = choose(stream, ["Backsight", "BS", "Backsight Reading", "Rod Reading BS"])
    val = facts["backsight_m"]
    val_str = f"{val:.2f}"
    units = choose(stream, ["m", "meters", "metres"])
    blocks.append((label, f"{val_str} {units}"))
    
    # Foresight
    label = choose(stream, ["Foresight", "FS", "Foresight Reading", "Rod Reading FS"])
    val = facts["foresight_m"]
    val_str = f"{val:.2f}"
    units = choose(stream, ["m", "meters", "metres"])
    blocks.append((label, f"{val_str} {units}"))
    
    # Shuffle blocks
    n = len(blocks)
    for i in range(n-1, 0, -1):
        j = stream.next_int(i+1)
        blocks[i], blocks[j] = blocks[j], blocks[i]
    
    # Apply style
    if style == 0:
        # Simple list
        lines = [f"{label}: {val}" for label, val in blocks]
        text = "\n".join(lines)
    elif style == 1:
        # Narrative
        parts = [f"{label} {val}" for label, val in blocks]
        text = ". ".join(parts) + "."
    elif style == 2:
        # Table-like
        lines = [f"{label}\t{val}" for label, val in blocks]
        text = "\n".join(lines)
    else:
        # Form
        lines = []
        for label, val in blocks:
            lines.append(label)
            lines.append(val)
        text = "\n".join(lines)
    
    # Add a title
    title = choose(stream, ["Survey Field Notes", "Field Book Entry", "Traverse Data Sheet", "Level Run Record", "Survey Observations"])
    text = title + "\n" + text
    return text

def generate_case(seed: str, sample_no: int, index: int):
    case_seed = f"{seed}-{sample_no}-{index}"
    stream = ByteStream(case_seed)
    
    facts = generate_facts(stream)
    input_text = format_facts(facts, stream)
    
    # Generate unique id
    id_hash = hashlib.sha256(f"{case_seed}-id".encode()).hexdigest()[:12]
    case_id = f"v-{id_hash}"
    
    return {
        "id": case_id,
        "sample_no": sample_no,
        "input": input_text,
        "facts": facts
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    
    # Family has only sample_no 498
    sample_nos = [498]
    
    for sample_no in sample_nos:
        for i in range(args.per_task):
            case = generate_case(args.seed, sample_no, i)
            # Ensure no extra whitespace in JSON output
            print(json.dumps(case, separators=(',', ':')))

if __name__ == "__main__":
    main()
