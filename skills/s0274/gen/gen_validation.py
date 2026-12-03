import argparse
import hashlib
import json
import sys
from typing import Dict, List, Any, Tuple


def sha256_hash(seed: str, n: int) -> int:
    """Deterministic hash for seed-n pair."""
    h = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()
    return int(h, 16)

def choice(seed: str, n: int, options: List[Any]) -> Any:
    """Pick one option deterministically."""
    return options[sha256_hash(seed, n) % len(options)]

def sample_without_replacement(seed: str, n: int, options: List[Any], k: int) -> List[Any]:
    """Sample k unique options deterministically."""
    # Use hash to create a permutation
    hashed = [(sha256_hash(seed, n + i), opt) for i, opt in enumerate(options)]
    hashed.sort()
    return [opt for _, opt in hashed[:k]]

def rand_int(seed: str, n: int, lo: int, hi: int) -> int:
    """Random integer in [lo, hi]."""
    return lo + (sha256_hash(seed, n) % (hi - lo + 1))

def rand_float(seed: str, n: int, lo: float, hi: float, decimals: int = 1) -> float:
    """Random float in [lo, hi] with given decimals."""
    scale = 10 ** decimals
    return round(lo + (sha256_hash(seed, n) % int((hi - lo) * scale)) / scale, decimals)


REGIONS = ["north", "south", "east"]
REGION_LABELS = {
    "north": ["North", "NORTH", "North Region", "Northern"]
}
# x-cues from schema: north->["North"], south->["South"], east->["East"]
# We must use exactly these cues for enum facts
REGION_CUES = {
    "north": "North",
    "south": "South",
    "east": "East"
}

CODEBOOK_TEMPLATES = [
    # Template 0: Formal codebook table
    """CODEBOOK - Survey Data Dictionary
Variable: MEASURED_VALUE
Description: Primary outcome measurement
Valid Range: {valid_min} - {valid_max} (inclusive)
Missing Value Code: {missing_code}
Adjustment Factor: {adjustment_factor} (multiply all valid values)
Population Frame:
  North: {pop_north}
  South: {pop_south}
  East: {pop_east}
""",
    # Template 1: Prose style
    """Data Dictionary for Project {project_id}

The measured variable accepts values from {valid_min} to {valid_max} inclusive.
Any entry coded as {missing_code} indicates the value was not recorded.
All valid raw values must be multiplied by the adjustment factor {adjustment_factor}.

Reference population counts by region:
- North region: {pop_north}
- South region: {pop_south}
- East region: {pop_east}
""",
    # Template 2: Minimal key-value
    """CODEBOOK
valid_min={valid_min}
valid_max={valid_max}
missing_code={missing_code}
adjustment_factor={adjustment_factor}
pop_north={pop_north}
pop_south={pop_south}
pop_east={pop_east}
""",
    # Template 3: Sectioned with headers
    """=== CODEBOOK SPECIFICATION ===
[VALID_RANGE]
Min = {valid_min}
Max = {valid_max}

[MISSING_CODE]
Value = {missing_code}

[ADJUSTMENT]
Factor = {adjustment_factor}

[POPULATIONS]
North = {pop_north}
South = {pop_south}
East = {pop_east}
=== END CODEBOOK ===
""",
]

DATA_FILE_TEMPLATES = [
    # Template 0: CSV with header
    """RAW DATA FILE - {file_id}
record_id,group,value
{rows}
""",
    # Template 1: Space-separated, no header
    """DATA DUMP {file_id}
{rows}
""",
    # Template 2: Fixed-width style
    """RAW RECORDS [{file_id}]
ID       REGION   VALUE
{rows}
""",
    # Template 3: Tab-separated with comments
    """# Raw data export {file_id}
# Fields: record_id\tgroup\tvalue
{rows}
""",
]

DOCUMENT_STRUCTURES = [
    # Structure 0: Codebook first, then data
    lambda codebook, data: f"{codebook}\n---\n{data}",
    # Structure 1: Data first, then codebook
    lambda codebook, data: f"{data}\n---\n{codebook}",
    # Structure 2: Side-by-side in sections
    lambda codebook, data: f"SECTION A: CODEBOOK\n{codebook}\n\nSECTION B: RAW DATA\n{data}",
    # Structure 3: Interleaved (codebook as header comment in data file)
    lambda codebook, data: f"{codebook}\n{data}",
]


def generate_case(seed: str, case_idx: int) -> Tuple[Dict[str, Any], str]:
    """Generate one validation case. Returns (facts, input_text)."""
    # Use different sub-seeds for different aspects
    base_n = case_idx * 100
    
    # Choose template variations
    codebook_tmpl_idx = choice(seed, base_n + 0, list(range(len(CODEBOOK_TEMPLATES))))
    data_tmpl_idx = choice(seed, base_n + 1, list(range(len(DATA_FILE_TEMPLATES))))
    struct_idx = choice(seed, base_n + 2, list(range(len(DOCUMENT_STRUCTURES))))
    
    # Generate parameters
    # valid_min < valid_max, both reasonable
    valid_min = rand_int(seed, base_n + 3, -50, 50)
    valid_max = rand_int(seed, base_n + 4, valid_min + 1, valid_min + 200)
    
    # missing_code outside valid range typically
    missing_code_options = [
        valid_min - rand_int(seed, base_n + 5, 1, 10),
        valid_max + rand_int(seed, base_n + 6, 1, 10),
        -999, -99, 999, 99
    ]
    missing_code = choice(seed, base_n + 7, missing_code_options)
    
    # adjustment_factor: typical values 0.1 to 10.0
    adjustment_factor = rand_float(seed, base_n + 8, 0.1, 5.0, 2)
    
    # Populations: 1000 to 100000
    pop_north = rand_int(seed, base_n + 9, 1000, 100000)
    pop_south = rand_int(seed, base_n + 10, 1000, 100000)
    pop_east = rand_int(seed, base_n + 11, 1000, 100000)
    
    # Generate records: 10-30 records
    n_records = rand_int(seed, base_n + 12, 10, 30)
    
    # Ensure we use at least 2 regions, and vary which regions appear
    # For this case, pick which regions to include (at least 2)
    regions_to_use = sample_without_replacement(seed, base_n + 13, REGIONS, 
                                                  rand_int(seed, base_n + 14, 2, 3))
    
    records = []
    record_ids_used = set()
    
    for i in range(n_records):
        # Generate unique record_id
        while True:
            rid_suffix = rand_int(seed, base_n + 15 + i * 10, 1000, 99999)
            rid_prefix = choice(seed, base_n + 16 + i * 10, ["REC", "ROW", "ID", "OBS", "DAT"])
            record_id = f"{rid_prefix}-{rid_suffix}"
            if record_id not in record_ids_used:
                record_ids_used.add(record_id)
                break
        
        # Pick region
        group = choice(seed, base_n + 17 + i * 10, regions_to_use)
        
        # Generate value: mostly valid, some missing_code, some out of range
        value_type = choice(seed, base_n + 18 + i * 10, ["valid", "valid", "valid", "missing", "outrange"])
        
        if value_type == "valid":
            value = rand_int(seed, base_n + 19 + i * 10, valid_min, valid_max)
        elif value_type == "missing":
            value = missing_code
        else:  # out of range
            # Pick outside valid range
            if choice(seed, base_n + 20 + i * 10, [True, False]):
                value = valid_min - rand_int(seed, base_n + 21 + i * 10, 1, 50)
            else:
                value = valid_max + rand_int(seed, base_n + 22 + i * 10, 1, 50)
        
        records.append({
            "record_id": record_id,
            "group": group,
            "value": value
        })
    
    # Build facts dict
    facts = {
        "valid_min": valid_min,
        "valid_max": valid_max,
        "missing_code": missing_code,
        "adjustment_factor": adjustment_factor,
        "populations": {
            "north": pop_north,
            "south": pop_south,
            "east": pop_east
        },
        "records": records
    }
    
    # Build input text
    project_id = f"PRJ-{rand_int(seed, base_n + 23, 1000, 9999)}"
    file_id = f"DAT-{rand_int(seed, base_n + 24, 1000, 9999)}"
    
    # Format codebook
    codebook = CODEBOOK_TEMPLATES[codebook_tmpl_idx].format(
        valid_min=valid_min,
        valid_max=valid_max,
        missing_code=missing_code,
        adjustment_factor=adjustment_factor,
        pop_north=pop_north,
        pop_south=pop_south,
        pop_east=pop_east,
        project_id=project_id
    )
    
    # Format data rows
    if data_tmpl_idx == 0:  # CSV
        rows = "\n".join([f"{r['record_id']},{REGION_CUES[r['group']]},{r['value']}" for r in records])
    elif data_tmpl_idx == 1:  # Space-separated
        rows = "\n".join([f"{r['record_id']} {REGION_CUES[r['group']]} {r['value']}" for r in records])
    elif data_tmpl_idx == 2:  # Fixed-width
        rows = "\n".join([f"{r['record_id']:<10} {REGION_CUES[r['group']]:<8} {r['value']}" for r in records])
    else:  # Tab-separated
        rows = "\n".join([f"{r['record_id']}\t{REGION_CUES[r['group']]}\t{r['value']}" for r in records])
    
    data = DATA_FILE_TEMPLATES[data_tmpl_idx].format(file_id=file_id, rows=rows)
    
    # Combine
    input_text = DOCUMENT_STRUCTURES[struct_idx](codebook, data)
    
    return facts, input_text


def normalize_input(text: str) -> str:
    """Normalize for uniqueness check: lowercase, fold whitespace."""
    return ' '.join(text.lower().split())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    
    seed = args.seed
    per_task = args.per_task
    
    # Only one sample_no: 274
    sample_no = 274
    
    seen_inputs = set()
    case_idx = 0
    
    while case_idx < per_task:
        facts, input_text = generate_case(seed, case_idx)
        
        # Check uniqueness
        norm = normalize_input(input_text)
        if norm in seen_inputs:
            # Try next index
            case_idx += 1
            continue
        seen_inputs.add(norm)
        
        # Generate ID
        # v- + 1-40 chars (letters, digits, hyphens)
        hash_suffix = hashlib.sha256(f"{seed}-{case_idx}".encode()).hexdigest()[:8]
        case_id = f"v-{sample_no}-{hash_suffix}"
        
        # Output JSON line
        row = {
            "id": case_id,
            "sample_no": sample_no,
            "input": input_text,
            "facts": facts
        }
        print(json.dumps(row, ensure_ascii=False))
        
        case_idx += 1

if __name__ == "__main__":
    main()
