import argparse
import hashlib
import json
import sys
from typing import Any, Dict, List

def derive_bytes(seed: str, n: int, length: int = 32) -> bytes:
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()[:length]

def derive_int(seed: str, n: int, lo: int, hi: int) -> int:
    b = derive_bytes(seed, n, 8)
    val = int.from_bytes(b, 'big')
    return lo + (val % (hi - lo + 1))

def derive_float(seed: str, n: int, lo: float, hi: float) -> float:
    b = derive_bytes(seed, n, 8)
    val = int.from_bytes(b, 'big') / (2**64 - 1)
    return lo + val * (hi - lo)

def derive_choice(seed: str, n: int, choices: List[Any]) -> Any:
    b = derive_bytes(seed, n, 4)
    val = int.from_bytes(b, 'big')
    return choices[val % len(choices)]

def derive_bool(seed: str, n: int) -> bool:
    return derive_int(seed, n, 0, 1) == 1

def format_number(n: float) -> str:
    if n == int(n):
        return str(int(n))
    return f"{n:.2f}".rstrip('0').rstrip('.')

def format_weight(w: float) -> str:
    return format_number(w)

def generate_case(seed: str, case_idx: int) -> Dict[str, Any]:
    n_records = derive_int(seed, case_idx * 10, 3, 8)
    
    lower = derive_float(seed, case_idx * 10 + 1, -100.0, 50.0)
    upper = derive_float(seed, case_idx * 10 + 2, lower + 1.0, lower + 200.0)
    
    records = []
    for i in range(n_records):
        rec_seed = case_idx * 100 + i + 3
        
        id_choices = [
            f"R{derive_int(seed, rec_seed, 100, 999)}",
            f"rec-{derive_int(seed, rec_seed + 1, 1, 50)}",
            f"ID{derive_int(seed, rec_seed + 2, 10, 99)}",
            f"sample_{derive_int(seed, rec_seed + 3, 1, 30)}",
            f"obs{derive_int(seed, rec_seed + 4, 1000, 9999)}",
        ]
        rec_id = derive_choice(seed, rec_seed, id_choices)
        
        value = derive_float(seed, rec_seed + 5, lower - 50.0, upper + 50.0)
        weight = derive_float(seed, rec_seed + 6, 0.1, 10.0)
        
        records.append({
            "id": rec_id,
            "value": round(value, 2),
            "weight": round(weight, 2)
        })
    
    layout = derive_int(seed, case_idx * 10 + 7, 0, 5)
    
    if layout == 0:
        input_text = f"Dataset validation bounds: minimum {format_number(lower)}, maximum {format_number(upper)}. Records:\n"
        for r in records:
            input_text += f"  {r['id']}: value={format_number(r['value'])}, weight={format_weight(r['weight'])}\n"
    elif layout == 1:
        input_text = f"Lower limit is {format_number(lower)}. Upper limit is {format_number(upper)}.\n"
        input_text += "Raw data entries:\n"
        for r in records:
            input_text += f"  Identifier {r['id']} measured {format_number(r['value'])} with survey weight {format_weight(r['weight'])}\n"
    elif layout == 2:
        input_text = f"Valid range: [{format_number(lower)}, {format_number(upper)}].\n"
        input_text += "Observations:\n"
        for r in records:
            input_text += f"  {r['id']} -> val={format_number(r['value'])}, w={format_weight(r['weight'])}\n"
    elif layout == 3:
        input_text = f"Data preparation task. Acceptable values from {format_number(lower)} to {format_number(upper)} inclusive.\n"
        input_text += "Record list:\n"
        for r in records:
            input_text += f"  id={r['id']}, raw_value={format_number(r['value'])}, weight={format_weight(r['weight'])}\n"
    elif layout == 4:
        input_text = f"Check each record against bounds: low={format_number(lower)}, high={format_number(upper)}.\n"
        input_text += "Entries:\n"
        for r in records:
            input_text += f"  [{r['id']}] {format_number(r['value'])} (weight {format_weight(r['weight'])})\n"
    else:
        input_text = f"Processing parameters: minimum allowed {format_number(lower)}, maximum allowed {format_number(upper)}.\n"
        input_text += "Raw records in order:\n"
        for r in records:
            input_text += f"  {r['id']} | {format_number(r['value'])} | {format_weight(r['weight'])}\n"
    
    facts = {
        "lower_limit": round(lower, 2),
        "upper_limit": round(upper, 2),
        "records": [
            {"id": r["id"], "value": round(r["value"], 2), "weight": round(r["weight"], 2)}
            for r in records
        ]
    }
    
    id_suffix = f"{case_idx:02d}"
    case_id = f"v-t274-{id_suffix}"
    
    return {
        "id": case_id,
        "sample_no": 274,
        "input": input_text.rstrip(),
        "facts": facts
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    
    if args.per_task != 10:
        print(f"Error: per-task must be 10, got {args.per_task}", file=sys.stderr)
        sys.exit(1)
    
    for i in range(10):
        case = generate_case(args.seed, i)
        print(json.dumps(case, separators=(',', ':')))

if __name__ == '__main__':
    main()
