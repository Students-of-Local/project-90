import argparse
import hashlib
import json
import sys

def get_hash(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()

def generate_case(seed, n):
    h = get_hash(seed, n)
    idx = int(h[:8], 16)
    
    # Vary range
    if idx % 2 == 0:
        lower, upper = 0, 100
    else:
        lower, upper = -10, 10

    # Generate 4-6 records
    num_records = 4 + (idx % 3)
    records = []
    ids = ["A1", "B2", "C3", "D4", "E5", "F6"]
    
    # Ensure at least one duplicate and one out of range periodically
    for i in range(num_records):
        rid = ids[i % len(ids)]
        if i == 2: rid = ids[0] # Force duplicate
        
        val = lower + (int(get_hash(h, i)[:4], 16) % (upper - lower + 10))
        w = 0.5 + (int(get_hash(h, i + 10)[:2], 16) % 5)
        records.append({"id": rid, "value": float(val), "weight": float(w)})

    input_text = f"The valid range is {lower} to {upper}. Records: " + ", ".join(
        [f"ID: {r['id']}, value: {r['value']}, weight: {r['weight']}" for r in records]
    )

    return {
        "id": f"d-s0-t8957-{seed}-{n}",
        "sample_no": 274,
        "input": input_text,
        "facts": {
            "lower_limit": float(lower),
            "upper_limit": float(upper),
            "records": records
        }
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    for n in range(args.per_task):
        print(json.dumps(generate_case(args.seed, n)))

if __name__ == "__main__":
    main()