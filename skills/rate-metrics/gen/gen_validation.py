import argparse
import hashlib
import json
import sys
from typing import Dict, List, Tuple, Any


def derive_bytes(seed: str, n: int, length: int = 32) -> bytes:
    """Derive deterministic bytes from seed and index."""
    h = hashlib.sha256(f"{seed}-{n}".encode())
    return h.digest()[:length]


def derive_int(seed: str, n: int, max_val: int) -> int:
    """Derive deterministic int in [0, max_val)."""
    b = derive_bytes(seed, n, 8)
    val = int.from_bytes(b, 'big')
    return val % max_val


def derive_float(seed: str, n: int) -> float:
    """Derive deterministic float in [0, 1)."""
    b = derive_bytes(seed, n, 8)
    val = int.from_bytes(b, 'big')
    return val / (2**64)


def pick_from_list(seed: str, n: int, items: List[Any]) -> Any:
    """Pick an item from list deterministically."""
    idx = derive_int(seed, n, len(items))
    return items[idx]


def normalize_for_uniqueness(text: str) -> str:
    """Normalize text for uniqueness check: lowercase, fold whitespace, digits->0."""
    import re
    text = text.lower()
    text = re.sub(r'\d+', '0', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def format_number(n: int, style: int) -> str:
    """Format number with varying styles."""
    styles = [
        lambda x: str(x),
        lambda x: f"{x:,}",
        lambda x: f"${x:,}",
        lambda x: f"{x:,} units",
        lambda x: f"{x} units",
    ]
    return styles[style % len(styles)](n)


def generate_metric_id(seed: str, n: int) -> str:
    """Generate a unique metric ID."""
    prefixes = ["MTR", "KPI", "MET", "RPT", "IDX", "MSR", "VAL", "CTR"]
    prefix = pick_from_list(seed, n * 100, prefixes)
    num = derive_int(seed, n * 100 + 1, 9000) + 1000
    return f"{prefix}-{num}"


def generate_numerator_denominator(metric_type: str, seed: str, n: int) -> Tuple[int, int]:
    """Generate appropriate numerator/denominator for metric type."""
    # Base ranges for each metric type
    ranges = {
        "on_time_delivery_rate": (100, 5000, 200, 6000),
        "order_fulfillment_rate": (50, 3000, 100, 4000),
        "inventory_turns": (1000, 500000, 50, 5000),
        "defect_percentage": (5, 500, 100, 10000),
        "average_defects_per_unit": (10, 2000, 50, 5000),
    }
    num_min, num_max, den_min, den_max = ranges[metric_type]
    
    # For rates/percentages, numerator <= denominator typically
    # For inventory turns, numerator (COGS) > denominator (avg inventory) typically
    # For average defects, numerator (total defects) can be > or < denominator (units)
    
    num = derive_int(seed, n * 1000, num_max - num_min) + num_min
    den = derive_int(seed, n * 1000 + 1, den_max - den_min) + den_min
    
    if metric_type in ["on_time_delivery_rate", "order_fulfillment_rate", "defect_percentage"]:
        if num > den:
            num, den = den, num
    
    return num, den


def build_input_text(metric_id: str, metric_type: str, numerator: int, denominator: int,
                     template_idx: int, cue_idx: int, seed: str, n: int) -> str:
    """Build varied input text stating all facts."""
    cues = {
        "on_time_delivery_rate": ["on-time delivery rate", "on time delivery", "OTD rate"],
        "order_fulfillment_rate": ["order fulfillment rate", "fill rate", "order fill rate"],
        "inventory_turns": ["inventory turns", "inventory turnover", "turnover ratio"],
        "defect_percentage": ["defect percentage", "defect rate percent", "percent defective"],
        "average_defects_per_unit": ["average defects per unit", "average defect count", "mean defects per unit"],
    }
    cue = cues[metric_type][cue_idx % len(cues[metric_type])]
    
    num_str = format_number(numerator, template_idx)
    den_str = format_number(denominator, template_idx + 1)
    
    templates = [
        # Template 0: Narrative sentence
        lambda: f"Metric {metric_id}: The {cue} is calculated using {num_str} as numerator and {den_str} as denominator.",
        # Template 1: Reverse order
        lambda: f"For {metric_id}, denominator {den_str} and numerator {num_str} give the {cue}.",
        # Template 2: Bullet style
        lambda: f"{metric_id}\n  Metric: {cue}\n  Numerator: {num_str}\n  Denominator: {den_str}",
        # Template 3: Colon separated
        lambda: f"{metric_id} | {cue} | Numerator: {num_str} | Denominator: {den_str}",
        # Template 4: Formula style
        lambda: f"Compute {cue} for {metric_id}: ({num_str}) / ({den_str})",
        # Template 5: Report style
        lambda: f"Report {metric_id} - {cue}: Numerator={num_str}, Denominator={den_str}",
        # Template 6: Casual
        lambda: f"We need the {cue} for {metric_id}. Top number is {num_str}, bottom is {den_str}.",
        # Template 7: Table-like
        lambda: f"ID: {metric_id}\nType: {cue}\nNum: {num_str}\nDen: {den_str}",
        # Template 8: With extra words
        lambda: f"Please calculate the {cue} (metric {metric_id}) using numerator {num_str} and denominator {den_str}.",
        # Template 9: Compact
        lambda: f"{metric_id}: {cue} = {num_str}/{den_str}",
    ]
    
    return templates[template_idx % len(templates)]()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    
    seed = args.seed
    per_task = args.per_task
    
    tasks = [
        {
            "sample_no": 159,
            "task_id": "15902",
            "metric_types": ["on_time_delivery_rate", "order_fulfillment_rate", "inventory_turns"]
        },
        {
            "sample_no": 1435,
            "task_id": "20303",
            "metric_types": ["defect_percentage", "average_defects_per_unit"]
        }
    ]
    
    all_rows = []
    seen_normalized = set()
    row_counter = 0
    
    for task in tasks:
        sample_no = task["sample_no"]
        allowed_types = task["metric_types"]
        
        # Distribute metric types across rows to ensure variety
        # At least 2 different types used, max half rows per type
        type_counts = {t: 0 for t in allowed_types}
        type_assignment = []
        
        for i in range(per_task):
            # Pick type with lowest count so far, but deterministically from seed
            available = [t for t in allowed_types if type_counts[t] < (per_task + 1) // 2]
            if not available:
                available = allowed_types
            # Use hash to pick among available
            type_idx = derive_int(seed, row_counter * 10000 + 100, len(available))
            chosen_type = available[type_idx]
            type_counts[chosen_type] += 1
            type_assignment.append(chosen_type)
        
        for i, metric_type in enumerate(type_assignment):
            n = row_counter
            
            # Generate unique metric_id
            metric_id = generate_metric_id(seed, n)
            
            # Generate numerator/denominator
            numerator, denominator = generate_numerator_denominator(metric_type, seed, n)
            
            # Pick template and cue indices for variety
            template_idx = derive_int(seed, n * 10000 + 200, 10)
            cue_idx = derive_int(seed, n * 10000 + 300, 3)
            
            # Build input text
            input_text = build_input_text(metric_id, metric_type, numerator, denominator,
                                          template_idx, cue_idx, seed, n)
            
            # Check uniqueness
            normalized = normalize_for_uniqueness(input_text)
            attempts = 0
            while normalized in seen_normalized and attempts < 100:
                # Vary by adjusting template_idx
                template_idx = (template_idx + 1) % 10
                input_text = build_input_text(metric_id, metric_type, numerator, denominator,
                                              template_idx, cue_idx, seed, n)
                normalized = normalize_for_uniqueness(input_text)
                attempts += 1
            
            if normalized in seen_normalized:
                # Last resort: append a unique suffix to metric_id in the text (but facts must match)
                # Actually, we should vary the metric_id itself by using a different derivation
                metric_id = f"{metric_id}-{n}"
                input_text = build_input_text(metric_id, metric_type, numerator, denominator,
                                              template_idx, cue_idx, seed, n)
                normalized = normalize_for_uniqueness(input_text)
            
            seen_normalized.add(normalized)
            
            # Build facts
            facts = {
                "metric_id": metric_id,
                "metric_type": metric_type,
                "numerator": numerator,
                "denominator": denominator
            }
            
            row_id = f"v-{task['task_id']}-{i:02d}"
            
            row = {
                "id": row_id,
                "sample_no": sample_no,
                "input": input_text,
                "facts": facts
            }
            
            all_rows.append(row)
            row_counter += 1
    
    # Output JSON lines
    for row in all_rows:
        print(json.dumps(row, separators=(',', ':')))

if __name__ == "__main__":
    main()
